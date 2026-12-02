#!/usr/bin/env python3
"""
SIGNAL — Tech Intelligence Digest
==================================
A personal tech intelligence dashboard. Paste URLs, articles, Instagram posts,
or notes — SIGNAL fetches, analyzes, and produces structured reports.

Run: streamlit run app.py
"""

import json
import re
import time
import urllib.parse
from datetime import datetime

import streamlit as st
import os

from signald.config import (
    PROJECT_DIR,
    CAT_COLORS,
    CAT_LABELS,
)
from signald.db import get_db, load_entries, save_entry, delete_entry, enqueue_job, get_jobs_feed, retry_job, truncate
from signald.pipeline import run_pipeline, PipelineError
import html as _html

def _safe(s) -> str:
    """Escape model text for card HTML; encode $ so markdown does not render LaTeX."""
    return _html.escape(str(s or "")).replace("$", "&#36;")
from signald.auth import is_password_set, verify_password, set_password
from signald.scrapers import (
    fetch_reel_cards_with_vision,
    is_instagram_carousel,
    detect_input_type,
    fetch_url_content,
    fetch_instagram_content,
    enrich_with_repos,
)
from signald.analyzer import analyze_content, run_enrichment, set_notification_callback


# ─── Wire notifications ──────────────────────────────────────────────────────
set_notification_callback(lambda msg, icon: st.toast(msg, icon=icon))


# ─── PAGE SETUP ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="SIGNAL — Tech Intelligence",
    page_icon="/home/dp/projects/signal/static/favicon.svg",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&display=swap');

:root {
  /* Graphite dark ramp */
  --bg-deep:      #0f0f10;
  --bg-page:      #141415;
  --bg-card:      #19191b;
  --bg-raised:    #232325;
  --hairline:     rgba(237,237,237,0.08);
  --text-primary: #ededed;
  --text-secondary: #a1a1a6;
  --text-muted:   #85858b;
  /* Accent - green from the world (terminal, code) */
  --accent:       #00cc66;
  --accent-dim:   rgba(0,204,102,0.15);
  --accent-strong: #00aa55;
  /* Category accents (from CAT_COLORS) */
  --cat-viable:     #00ff88;
  --cat-work:       #4488ff;
  --cat-vaporware:  #ff4466;
  --cat-redundant:  #ffaa00;
  --cat-watch:      #aa66ff;
  --cat-mixed:      #88ddff;
}

/* Base */
html, body, [class*="css"] {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 14px;
  line-height: 1.5;
  color: var(--text-primary);
  background: var(--bg-page);
  -webkit-font-smoothing: antialiased;
}

/* Header / Wordmark */
.signal-wordmark {
  font-size: 16px;
  font-weight: 500;
  letter-spacing: 0.02em;
  color: var(--text-primary);
  margin: 0;
}
.signal-wordmark .accent-dot {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
  margin-right: 8px;
  vertical-align: middle;
}

/* Sidebar density */
.stSidebar .stMarkdown, .stSidebar .stText, .stSidebar .stCaption {
  font-size: 13px;
  line-height: 1.5;
}
.stSidebar [data-testid="stVerticalBlock"] > div {
  gap: 4px;
}
.stSidebar .stButton > button {
  height: 32px;
  padding: 0 12px;
  font-size: 12px;
  font-weight: 500;
}
.stSidebar .stSelectbox, .stSidebar .stTextArea, .stSidebar .stMultiSelect {
  font-size: 13px;
}

/* Card */
.card {
  background: var(--bg-card);
  border: 1px solid var(--hairline);
  border-radius: 14px;
  padding: 20px 24px;
  margin-bottom: 16px;
  border-left: 3px solid var(--accent);
  transition: border-color 120ms ease, background-color 120ms ease;
}
.card:hover {
  border-color: rgba(237,237,237,0.15);
  background: var(--bg-raised);
}

.card-title {
  font-size: 15px;
  font-weight: 500;
  line-height: 1.3;
  color: var(--text-primary);
  margin: 0 0 12px 0;
  letter-spacing: 0;
}

/* Tags - quiet, no uppercase, no emoji */
.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 12px;
}
.tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 400;
  line-height: 1;
  letter-spacing: 0;
  text-transform: none;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-secondary);
  white-space: nowrap;
}
.tag.cat { color: var(--text-primary); border-color: var(--hairline); }
.tag.src { color: var(--text-muted); border-color: var(--hairline); }
.tag.repo { color: var(--accent); border-color: var(--accent-dim); background: var(--accent-dim); }
.tag.topic { color: var(--text-muted); border-color: var(--hairline); }
.tag.laya {
  font-variant-numeric: tabular-nums;
}
.tag.confidence {
  font-variant-numeric: tabular-nums;
  color: var(--text-muted);
  border-color: var(--hairline);
}

/* Section blocks */
.section-block {
  background: var(--bg-deep);
  border: 1px solid var(--hairline);
  border-radius: 10px;
  padding: 12px 14px;
  margin-bottom: 10px;
}
.section-block.dual { width: 100%; }

.section-label {
  font-size: 10px;
  font-weight: 500;
  letter-spacing: 0.02em;
  text-transform: none;
  color: var(--text-muted);
  margin: 0 0 6px 0;
}
.section-text {
  font-size: 13px;
  line-height: 1.55;
  color: var(--text-secondary);
  margin: 0;
}
.verdict-text {
  font-size: 13px;
  line-height: 1.55;
  color: var(--text-primary);
  font-style: normal;
  font-weight: 400;
}

/* Confidence bar - signature detail */
.confidence-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 4px;
}
.confidence-bar-bg {
  flex: 1;
  height: 4px;
  background: var(--bg-deep);
  border-radius: 2px;
  overflow: hidden;
}
.confidence-bar-fill {
  height: 100%;
  background: var(--accent);
  border-radius: 2px;
  transition: width 300ms ease-out;
}

/* Copy button */
.sl-copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 10px;
  border: 1px solid var(--hairline);
  border-radius: 6px;
  background: transparent;
  color: var(--text-secondary);
  font-size: 11px;
  font-weight: 500;
  font-family: inherit;
  cursor: pointer;
  transition: border-color 120ms ease, color 120ms ease, background-color 120ms ease;
}
.sl-copy-btn:hover {
  border-color: var(--accent);
  color: var(--accent);
}
.sl-copy-btn:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.sl-copy-btn.copied {
  border-color: var(--accent);
  color: var(--accent);
}

/* Source link */
.source-link {
  color: var(--text-muted);
  text-decoration: none;
  font-size: 11px;
  transition: color 120ms ease;
}
.source-link:hover { color: var(--accent); }

/* Model badge */
.model-badge {
  font-size: 10px;
  color: var(--text-muted);
  letter-spacing: 0.02em;
  margin-top: 8px;
}

/* Enrichment panel */
.enrichment-panel {
  background: var(--bg-deep);
  border: 1px solid var(--hairline);
  border-radius: 10px;
  padding: 14px 16px;
  margin-top: 12px;
}
.enrich-header {
  font-size: 11px;
  font-weight: 500;
  color: var(--accent);
  margin-bottom: 10px;
  letter-spacing: 0.02em;
}
.enrich-repo {
  display: flex;
  align-items: baseline;
  gap: 8px;
  font-size: 12px;
  margin: 6px 0;
}
.enrich-repo-name { color: var(--text-primary); text-decoration: none; }
.enrich-repo-name:hover { color: var(--accent); }
.enrich-repo-meta { color: var(--text-muted); font-size: 11px; }
.enrich-repo-desc { color: var(--text-secondary); font-size: 11px; margin-top: 2px; }
.enrich-finding { color: var(--text-secondary); font-size: 11px; margin: 3px 0; padding-left: 14px; position: relative; }
.enrich-finding::before { content: "▸"; position: absolute; left: 0; color: var(--text-muted); }
.enrich-resource { color: var(--text-secondary); font-size: 11px; margin: 3px 0; }
.enrich-resource a { color: var(--text-primary); text-decoration: none; }
.enrich-resource a:hover { color: var(--accent); }
.enrich-time { font-size: 10px; color: var(--text-muted); margin-top: 8px; }

/* Instagram meta line */
.instagram-meta {
  font-size: 11px;
  color: var(--text-muted);
  margin-bottom: 10px;
}
.instagram-meta .tag { font-size: 10px; }

/* Metrics row */
.metric-row {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;
}
.metric-box {
  flex: 1;
  background: var(--bg-card);
  border: 1px solid var(--hairline);
  border-radius: 12px;
  padding: 16px 20px;
  text-align: center;
}
.metric-value {
  font-size: 28px;
  font-weight: 500;
  line-height: 1;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
}
.metric-label {
  font-size: 11px;
  font-weight: 500;
  color: var(--text-muted);
  letter-spacing: 0.02em;
  margin-top: 6px;
  text-transform: none;
}

/* Feed header */
.feed-header {
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 16px;
}

/* Auth gate */
.auth-header { text-align: center; margin-top: 48px; margin-bottom: 8px; }
.auth-sub { text-align: center; color: var(--text-muted); font-size: 13px; margin-bottom: 40px; }
.auth-box { max-width: 360px; margin: 0 auto; }

/* Jobs panel */
.job-item { font-size: 12px; color: var(--text-secondary); margin: 4px 0; }
.job-error { color: var(--cat-break); }
.job-retry-btn { font-size: 11px; padding: 2px 8px; }

/* Scrollbar */
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: var(--bg-page); }
::-webkit-scrollbar-thumb { background: var(--bg-raised); border-radius: 4px; border: 2px solid var(--bg-page); }
::-webkit-scrollbar-thumb:hover { background: var(--text-muted); }

</style>""", unsafe_allow_html=True)

# ── Inject clipboard handler for copy buttons ────────────────────────────────
st.components.v1.html(
    """
<script>
parent.document.addEventListener('click', function(e) {
    var btn = e.target.closest('.sl-copy-btn');
    if (!btn) return;
    var data = btn.getAttribute('data-clipboard');
    if (!data) return;
    var ta = parent.document.createElement('textarea');
    ta.value = decodeURIComponent(data);
    ta.style.position = 'fixed'; ta.style.opacity = '0';
    parent.document.body.appendChild(ta);
    ta.focus(); ta.select();
    try {
        var ok = parent.document.execCommand('copy');
        ta.remove();
        if (!ok) throw new Error('execCommand failed');
        btn.classList.add('copied');
        btn.textContent = 'Copied';
        setTimeout(function() { btn.classList.remove('copied'); btn.textContent = 'Copy'; }, 1500);
    } catch(e) {
        ta.remove();
        parent.navigator.clipboard.writeText(decodeURIComponent(data)).then(function() {
            btn.classList.add('copied');
            btn.textContent = 'Copied';
            setTimeout(function() { btn.classList.remove('copied'); btn.textContent = 'Copy'; }, 1500);
        }).catch(function() {
            btn.textContent = 'Clipboard blocked';
            setTimeout(function() { btn.textContent = 'Copy'; }, 2000);
        });
    }
});
</script>
""",
    height=0,
)


# ─── CARD RENDERER ────────────────────────────────────────────────────────────
def render_card(entry, color, label, conf, tags, date, model_used=''):
    # Category tag
    cat_tag = f'<span class="tag cat">{label}</span>'

    # Source type tag
    src_type = entry.get("source_type", "?")
    src_tag = f'<span class="tag src">{src_type}</span>'

    # Repo tags
    repo_tags = ""
    for r in entry.get("repos") or []:
        name = r.get("full_name") or ""
        url = r.get("url") or ""
        if name:
            href = f' href="{url}" target="_blank"' if url else ""
            repo_tags += f'<a{href}><span class="tag repo">{name}</span></a>'

    # Topic tags
    topic_tags = "".join(f'<span class="tag topic">{t}</span>' for t in tags)

    # Laya verdict badge
    laya_badge_html = ""
    laya_decision = entry.get("laya_decision")
    laya_conf = entry.get("laya_confidence")
    if laya_decision and laya_conf is not None:
        conf_pct = round(laya_conf * 100)
        laya_badge_html = f'<span class="tag laya">LAYA · {laya_decision} · {conf_pct}%</span>'

    # Next steps
    next_steps_raw = entry.get("next_steps") or []
    if next_steps_raw:
        next_steps_html = "".join(f'<div class="enrich-finding">{_safe(s)}</div>' for s in next_steps_raw)
    else:
        next_steps_html = '<div class="section-text" style="color:var(--text-muted)">none</div>'

    opencode_fit = entry.get("opencode_fit", "not analyzed")
    verdict = entry.get("verdict") or ""
    summary = entry.get("summary") or ""
    impl = entry.get("implementability") or ""
    work_rel = entry.get("work_relevance") or ""
    title = entry.get("title", "Untitled")
    raw_url = entry.get("raw_url")

    # AI copy prompt
    ai_prompt = (
        f"{title}\n\n"
        f"Summary: {summary}\n\n"
        f"Verdict: {verdict}\n\n"
        f"Category: {label}\n"
        f"Tags: {', '.join(tags)}\n"
        f"Implementability: {impl}\n"
        f"Work Relevance: {work_rel}\n"
        f"Next Steps: {', '.join(next_steps_raw) if next_steps_raw else 'none'}\n"
        f"Source: {raw_url or src_type}"
    )
    encoded_prompt = urllib.parse.quote(ai_prompt)
    copy_btn = f'<button class="sl-copy-btn" data-clipboard="{encoded_prompt}">Copy</button>'

    # Enrichment panel
    enrichment_html = ""
    enrichment_data = entry.get("enrichment") or {}
    if enrichment_data and enrichment_data.get("github_results"):
        gh = enrichment_data["github_results"]
        findings = enrichment_data.get("key_findings") or []
        resources = enrichment_data.get("resources") or []
        enrich_time = enrichment_data.get("enrichment_time", 0)

        lines = ['<div class="enrichment-panel">',
                 '<div class="enrich-header">Enrichment</div>']

        # GitHub repos
        repo_items = []
        for r in gh[:4]:
            if "name" not in r:
                continue
            stars = r.get("stars", 0)
            desc = (r.get("description") or "")[:120]
            lang = r.get("language") or ""
            lang_tag = f'<span class="enrich-repo-meta">{lang}</span>' if lang else ""
            star_str = f'{stars} stars' if stars else ""
            repo_items.append(
                f'<div class="enrich-repo">'
                f'<a class="enrich-repo-name" href="{r["url"]}" target="_blank">{r["name"]}</a>'
                f'<span class="enrich-repo-meta">{star_str}{lang_tag}</span>'
                f'<div class="enrich-repo-desc">{desc}</div>'
                f'</div>'
            )
        if repo_items:
            lines.append('<div class="enrich-repo" style="margin-top:8px"><span class="enrich-header">GitHub Repos</span></div>')
            lines.extend(repo_items)

        # Key findings
        if findings:
            lines.append('<div class="enrich-header" style="margin-top:8px">Findings</div>')
            for f in findings[:3]:
                lines.append(f'<div class="enrich-finding">{_safe(f)}</div>')

        # Resources
        if resources:
            lines.append('<div class="enrich-header" style="margin-top:8px">Resources</div>')
            for r in resources[:3]:
                name = r.get("name") or r.get("url") or ""
                url = r.get("url") or ""
                desc = (r.get("description") or "")[:100]
                lines.append(
                    f'<div class="enrich-resource">'
                    f'<a href="{url}" target="_blank">{name}</a>'
                    f'<span> — {desc}</span></div>'
                )

        lines.append(f'<div class="enrich-time">enriched in {enrich_time}s</div>')
        lines.append('</div>')
        enrichment_html = "".join(lines)

    # Instagram meta
    instagram_html = ""
    meta = entry.get("instagram_meta")
    if meta:
        author = meta.get("author") or ""
        likes = meta.get("likes", 0)
        caption = (meta.get("caption") or "")[:80]
        is_video = meta.get("is_video", False)
        has_transcript = bool(meta.get("transcript")) and not meta["transcript"].startswith("[transcription error")
        bits = []
        if author:
            bits.append(f"@{author}")
        if is_video:
            bits.append('<span class="tag" style="color:var(--accent);border-color:var(--accent-dim);background:var(--accent-dim)">Reel</span>')
        if likes:
            bits.append(f"likes: {likes}")
        if caption:
            bits.append(f'<span style="color:var(--text-muted)">"{caption}{"..." if len((meta.get("caption") or "")) > 80 else ""}"</span>')
        if has_transcript:
            bits.append('<span class="tag" style="color:var(--cat-watch);border-color:rgba(170,102,255,0.2);background:rgba(170,102,255,0.1)">Transcript</span>')
        if bits:
            instagram_html = f'<div class="instagram-meta">{" · ".join(bits)}</div>'

    # Source link
    if raw_url:
        source_html = f'<a class="source-link" href="{raw_url}" target="_blank">View source</a>'
    else:
        source_html = f'<span style="color:var(--text-muted);font-size:11px">via {src_type}</span>'

    # Model badge
    model_badge = f'<div class="model-badge">{model_used}</div>' if model_used and model_used != 'unknown' else ''

    # Confidence bar - signature detail
    confidence_bar = (
        f'<div class="confidence-wrap">'
        f'<div class="confidence-bar-bg">'
        f'<div class="confidence-bar-fill" style="width:{conf}%"></div>'
        f'</div>'
        f'<span style="font-size:11px;color:var(--text-muted);font-variant-numeric:tabular-nums">{conf}%</span>'
        f'</div>'
    )

    return (
        f'<div class="card" style="border-left-color:{color}">'
        f'<div class="card-title">{_safe(title)}</div>'
        f'<div class="tag-row">{cat_tag}{src_tag}{repo_tags}{topic_tags}{laya_badge_html}</div>'
        f'{instagram_html}'
        f'<div class="section-text" style="margin-bottom:12px">{_safe(summary)}</div>'
        f'<div style="display:flex;gap:16px;margin-bottom:12px">'
          f'<div class="section-block dual">'
            f'<div class="section-label">Implementability</div>'
            f'<div class="section-text">{_safe(impl)}</div>'
          f'</div>'
          f'<div class="section-block dual">'
            f'<div class="section-label">Work Relevance</div>'
            f'<div class="section-text">{_safe(work_rel)}</div>'
          f'</div>'
        f'</div>'
        f'<div class="section-block">'
          f'<div class="section-label">Verdict</div>'
          f'<div class="verdict-text">{_safe(verdict)}</div>'
        f'</div>'
        f'<div class="section-block">'
          f'<div class="section-label">Next Steps</div>'
          f'{next_steps_html}'
        f'</div>'
        f'<div class="section-block">'
          f'<div class="section-label">OpenCode Fit</div>'
          f'<div class="section-text">{_safe(opencode_fit)}</div>'
        f'</div>'
        f'{enrichment_html}'
        f'<div style="border-top:1px solid var(--hairline);padding-top:8px">'
          f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px">'
            f'<div style="display:flex;align-items:center;gap:12px">{copy_btn}{source_html}</div>'
            f'<div style="display:flex;align-items:center;gap:12px">{confidence_bar}{model_badge}</div>'
          f'</div>'
        f'</div>'
        f'</div>'
    )


# ─── AUTH GATE ────────────────────────────────────────────────────────────────
if not st.session_state.get("authenticated"):
    st.markdown(
        '<div class="auth-header">'
        '<div class="signal-wordmark"><span class="accent-dot"></span>SIGNAL</div>'
        '<div class="auth-sub">Tech Intelligence Digest</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    if not is_password_set():
        st.markdown('<div class="auth-box">', unsafe_allow_html=True)
        st.markdown("Set a password to secure this dashboard.")
        pw = st.text_input("Password", type="password", key="setup_pw")
        pw2 = st.text_input("Confirm", type="password", key="setup_pw2")
        if st.button("Set Password", type="primary", use_container_width=True):
            if pw and pw == pw2 and len(pw) >= 4:
                set_password(pw)
                st.session_state["authenticated"] = True
                st.rerun()
            else:
                st.error("Password must be 4+ chars and match.")
        st.markdown("</div>", unsafe_allow_html=True)
    else:
        st.markdown('<div class="auth-box">', unsafe_allow_html=True)
        pw = st.text_input("Password", type="password", key="login_pw")
        if st.button("Unlock", type="primary", use_container_width=True):
            if verify_password(pw):
                st.session_state["authenticated"] = True
                st.rerun()
            else:
                st.error("Incorrect password.")
        st.markdown("</div>", unsafe_allow_html=True)

    st.stop()


# ─── SIDEBAR ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        '<div class="signal-wordmark"><span class="accent-dot"></span>SIGNAL</div>'
        '<div style="font-size:11px;color:var(--text-muted);margin-top:4px">Tech Intelligence Digest</div>',
        unsafe_allow_html=True,
    )
    st.divider()

    st.markdown("**Provider**")
    from signald.providers import get_provider_chain
    _chain = get_provider_chain()
    st.caption(f"Auto-chain · {len(_chain)} providers · highest quality first")
    with st.expander("Chain", expanded=False):
        for i, p in enumerate(_chain):
            st.markdown(f"`{i+1}.` {p['label']} — `{p['model']}`")
    # These are unused by analyze_content now but kept for signature compat
    provider = "openai"
    base_url = None
    api_key = None
    model_override = None

    st.markdown("**Analysis Depth**")
    tier_options = ["Auto (per source type)", "Light", "Default", "Deep"]
    tier_choice = st.selectbox(
        "Tier", tier_options,
        index=0,
        label_visibility="collapsed",
    )
    tier_map = {"Auto (per source type)": None, "Light": "light", "Default": "default", "Deep": "deep"}
    tier_override = tier_map[tier_choice]

    st.markdown("**Enrichment**")
    run_enrich = st.checkbox("Research entities + find repos", value=True,
                              help="After analysis, extracts tools/repos and searches GitHub for real resources")

    if st.button("Lock", use_container_width=True):
        st.session_state["authenticated"] = False
        st.rerun()

    st.divider()

    st.markdown("**New Entry**")
    input_text = st.text_area(
        "Paste content or URL",
        height=180,
        placeholder="Paste article text, a URL, Instagram post, tweet thread...\n\nURLs are fetched and scraped automatically.",
        label_visibility="collapsed",
    )
    source_override = st.selectbox("Source type", [
        "Auto-detect", "Article", "URL", "Instagram", "Tweet", "Newsletter", "Note"
    ])
    analyze_btn = st.button("ANALYZE", use_container_width=True, type="primary")
    run_inline = st.checkbox("Run inline (debug)", value=False, help="Bypass the worker queue and run in this browser session")

    st.divider()

    st.markdown("**Filter Feed**")
    search_query = st.text_input("Search", placeholder="keyword...", label_visibility="collapsed")
    cat_filter = st.multiselect(
        "Categories",
        options=list(CAT_LABELS.keys()),
        format_func=lambda x: CAT_LABELS[x],
        label_visibility="collapsed",
    )

    st.divider()

    entries_all = load_entries()
    if entries_all:
        md_lines = ["# SIGNAL — Tech Intelligence Digest", "_Exported " + datetime.now().strftime("%Y-%m-%d") + "_", ""]
        for cat, label in CAT_LABELS.items():
            group = [e for e in entries_all if e.get("category") == cat]
            if not group:
                continue
            md_lines += ["## " + label, ""]
            for e in group:
                steps = "\n".join("- " + s for s in (e.get("next_steps") or []))
                raw_exp_conf = e.get("confidence") or 0.8
                if isinstance(raw_exp_conf, str):
                    try:
                        raw_exp_conf = float(raw_exp_conf)
                    except ValueError:
                        raw_exp_conf = 0.8
                md_lines += [
                    "### " + (e.get("title") or "Untitled"),
                    "**Tags:** " + ", ".join((e.get("tags") or [])) + " | **Date:** " + (e.get("created_at") or "")[:10],
                    "", (e.get("summary") or ""), "",
                    "**Implementability:** " + (e.get("implementability") or ""),
                    "**Work Relevance:** " + (e.get("work_relevance") or ""),
                    "**Verdict:** _" + (e.get("verdict") or "") + "_",
                    "**Next Steps:**\n" + steps,
                    "**OpenCode Fit:** " + (e.get("opencode_fit") or ""),
                    "**Confidence:** " + str(round(raw_exp_conf * 100)) + "%",
                    "", "---", ""
                ]
        st.download_button("Export Markdown", "\n".join(md_lines),
                           file_name="signal-digest.md", mime="text/markdown",
                           use_container_width=True)
        st.download_button("Export JSON", json.dumps(entries_all, indent=2),
                           file_name="signal-digest.json", mime="application/json",
                           use_container_width=True)
        if st.button("Clear All", use_container_width=True):
            if st.session_state.get("confirm_clear"):
                truncate()
                st.session_state.confirm_clear = False
                st.rerun()
            else:
                st.session_state.confirm_clear = True
                st.warning("Click again to confirm.")


# ─── ANALYSIS TRIGGER ─────────────────────────────────────────────────────────
if analyze_btn and input_text.strip():
    raw_input = input_text.strip()
    src_type = "auto-detect" if source_override == "Auto-detect" else source_override.lower()

    if run_inline:
        with st.spinner("Running pipeline inline..."):
            try:
                entry, notices = run_pipeline(
                    raw_input, source_type=src_type, provider=provider,
                    tier_override=tier_override, base_url=base_url,
                    model_override=model_override, run_enrich=run_enrich,
                    api_key=api_key, log=lambda m: None,
                )
                save_entry(entry)
                for n in notices:
                    st.toast(n)
                st.toast("Entry added to feed")
                st.rerun()
            except PipelineError as e:
                st.error(str(e))
            except Exception as e:
                st.error("Analysis failed: " + str(e))
    else:
        job_id = enqueue_job({
            "raw_input": raw_input,
            "source_type": src_type,
            "provider": provider,
            "tier_override": tier_override,
            "base_url": base_url,
            "model_override": model_override,
            "run_enrich": 1 if run_enrich else 0,
            "status": "queued",
        })
        st.toast(f"Queued job {job_id}")

elif analyze_btn:
    st.sidebar.warning("Paste some content first.")


# ─── JOBS PANEL ───────────────────────────────────────────────────────────────
_STATUS_LABEL = {"queued": "queued", "running": "running", "done": "done", "failed": "failed"}


@st.fragment(run_every="3s")
def jobs_panel():
    jobs = get_jobs_feed() or []
    active = [j for j in jobs if j.get("status") in ("queued", "running")]
    failed = [j for j in jobs if j.get("status") == "failed"][:5]

    done_n = sum(1 for j in jobs if j.get("status") == "done")
    prev = st.session_state.get("_jobs_done_n")
    st.session_state["_jobs_done_n"] = done_n
    if prev is not None and done_n > prev:
        st.rerun(scope="app")

    if not active and not failed:
        return
    st.markdown("**Processing**")
    for j in active:
        status = _STATUS_LABEL.get(j.get("status"), "•")
        st.markdown(f'<div class="job-item">{status} · {(j.get("raw_input") or "")[:48]}</div>', unsafe_allow_html=True)
    for j in failed:
        c1, c2 = st.columns([4, 1])
        c1.markdown(f'<div class="job-item job-error">failed · {(j.get("raw_input") or "")[:40]} — {(j.get("error") or "")[:80]}</div>', unsafe_allow_html=True)
        if c2.button("Retry", key=f"retry_{j['id']}", help="Retry"):
            retry_job(j["id"])
            st.rerun()


with st.sidebar:
    jobs_panel()


# ─── MAIN FEED ────────────────────────────────────────────────────────────────
entries = load_entries()

if cat_filter:
    entries = [e for e in entries if e.get("category") in cat_filter]
if search_query:
    q = search_query.lower()
    entries = [e for e in entries if
               q in (e.get("title") or "").lower() or
               q in (e.get("summary") or "").lower() or
               q in (e.get("verdict") or "").lower() or
               any(q in t.lower() for t in (e.get("tags") or []))]

all_entries = load_entries()

from signald.config import CAT_LABELS

# Build dynamic metric columns for all categories that have actual entries
cat_counts = {}
for e in all_entries:
    cat = e.get("category", "none") or "none"
    cat_counts[cat] = cat_counts.get(cat, 0) + 1

# Build column list: Total + every category with entries (in defined order)
metric_categories = [c for c in CAT_LABELS if cat_counts.get(c, 0) > 0]

feed_col, _ = st.columns([3, 0.01])

with feed_col:
    # Metric row
    metric_html = ['<div class="metric-row">']
    metric_html.append(f'<div class="metric-box"><div class="metric-value">{len(all_entries)}</div><div class="metric-label">Total</div></div>')
    for cat in metric_categories:
        metric_html.append(f'<div class="metric-box"><div class="metric-value">{cat_counts.get(cat, 0)}</div><div class="metric-label">{CAT_LABELS[cat]}</div></div>')
    metric_html.append('</div>')
    st.markdown("".join(metric_html), unsafe_allow_html=True)

    st.markdown('<div class="feed-header">Intelligence Feed — ' + str(len(entries)) + (' entry' if len(entries) == 1 else ' entries') + '</div>', unsafe_allow_html=True)

    if not entries:
        st.info("Feed is empty. Paste an article, URL, or post in the sidebar and hit Analyze.")
    else:
        for index, entry in enumerate(entries):
            cat    = entry.get("category", "watch")
            color  = CAT_COLORS.get(cat, "#888")
            label  = CAT_LABELS.get(cat, cat)
            raw_conf = entry.get("confidence", 0.8)
            if isinstance(raw_conf, str):
                try:
                    raw_conf = float(raw_conf)
                except ValueError:
                    raw_conf = 0.8
            conf = round(raw_conf * 100)
            tags   = entry.get("tags") or []
            date   = (entry.get("created_at") or "")[:10]
            doc_id = entry.get("doc_id")

            st.markdown(render_card(entry, color, label, conf, tags, date, entry.get('model_used', '')), unsafe_allow_html=True)

            if st.button("Delete", key=f"del_{doc_id}_{index}", help="Remove this entry"):
                delete_entry(doc_id)
                st.rerun()
