"""Shared sidebar nav for sequoiaanalytics.com tools (SIGNAL).

Two render modes:
  * ``render_sidebar_nav(app)`` — opens its own ``st.sidebar`` block.
    Use when the calling page has no sidebar of its own.
  * ``render_sidebar_nav_inline(app)`` — emits the nav into the
    *current* ``st.sidebar`` context. Use when the page already has a
    ``with st.sidebar:`` block and you want the nav to appear partway
    down that block rather than above it.
"""

import streamlit as st

APPS = [
    ("Quanto", "https://quanto.sequoiaanalytics.com"),
    ("Distillate", "https://distillate.sequoiaanalytics.com"),
    ("LocalLens", "https://locallens.sequoiaanalytics.com"),
    ("Signal", "https://signal.sequoiaanalytics.com"),
    ("Signal-Strategies", "https://signal-strat.sequoiaanalytics.com"),
    ("Aqualytica", "https://aqualytica.sequoiaanalytics.com"),
    ("Watermark", "https://watermark.sequoiaanalytics.com"),
    ("Librarian", "https://librarian.sequoiaanalytics.com"),
]


@st.cache_data(ttl=60, show_spinner=False)
def _probe_apps() -> dict:
    """Probe each app with a real-browser User-Agent.

    Returns a dict {label: bool}. A label is True if the app responded with
    a 2xx/3xx/4xx (reachable); False only on connection-refused / DNS / timeout.

    The 4xx case (e.g. 403 from Cloudflare bot detection on python's default
    UA) is treated as reachable — the app is up, our probe just didn't get
    past the edge. This stops every app showing as "offline" when Streamlit
    itself can't reach them through its own WAF fingerprint.
    """
    import urllib.request
    import urllib.error

    UA = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
    )
    status = {}
    for label, url in APPS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=5) as resp:
                # Any HTTP response means the tunnel reached the backend.
                status[label] = resp.status < 500
        except urllib.error.HTTPError as e:
            # 403/401 from Cloudflare = reachable, just blocked at edge.
            if e.code in (401, 403, 429):
                status[label] = True
            else:
                status[label] = False
        except Exception:
            # Connection refused, DNS fail, timeout = truly down.
            status[label] = False
    return status


def render_sidebar_nav_inline(current_app: str = "") -> None:
    """Render the nav INSIDE an existing st.sidebar context (no own block).

    Wraps the app list in a st.expander so it can be collapsed. Defaults to
    expanded=False so apps are visible on first load; user can collapse to a
    single line to declutter the sidebar.
    """
    try:
        status = _probe_apps()
    except Exception:
        status = {}

    online_count = sum(1 for v in status.values() if v)
    total = len(APPS)
    header = f"### 🌐 Sequoia Apps ({online_count}/{total} online)"

    with st.expander(header, expanded=False):
        for label, url in APPS:
            if label == current_app:
                st.markdown(f"**• {label}** _(this app)_")
                continue
            online = status.get(label, True)
            # Always render the link — even when offline the URL is bookmarkable.
            # Show a small offline indicator only when the probe returned False.
            if online:
                st.markdown(f"[{label}]({url})")
            else:
                st.markdown(
                    f"[{label}]({url}) <span style='color:#a04040'>(offline)</span>",
                    unsafe_allow_html=True,
                )
    st.markdown("---")


def render_sidebar_nav(current_app: str = "") -> None:
    """Show a uniform sidebar nav linking to all sister apps."""
    with st.sidebar:
        render_sidebar_nav_inline(current_app=current_app)
