"""Content fetching and scraping for SIGNAL.

URL fetching, Instagram post/reel extraction (with Whisper audio transcription),
and GitHub repository metadata enrichment.
"""

import os
import re
import tempfile
from pathlib import Path

import requests
import trafilatura
from bs4 import BeautifulSoup
# NOTE: whisper and instaloader are imported lazily inside the functions that need them
# because torch (whisper's dependency) can hang on CUDA init if loaded at module top level.

from signald.config import INSTAGRAM_RE, GITHUB_REPO_RE
from urllib.parse import quote


# ─── URL Scraping ────────────────────────────────────────────────────────────

# Text-extraction proxies tried in Stage 3 when direct fetch fails.
# They bypass paywalls, Cloudflare, and other anti-bot measures.
# Ordered by effectiveness for news/tech articles.
PROXY_SERVICES = [
    "https://r.jina.ai/{url}",
    "https://webcache.googleusercontent.com/search?q=cache:{url}",
]

# Common boilerplate/template phrases that indicate a bot challenge page
_BOILERPLATE_PATTERNS = [
    "enable javascript",
    "enable cookies",
    "please turn javascript on",
    "browser check",
    "checking your browser",
    "verifying you are human",
    "ddos protection",
    "cloudflare",
    "just a moment",
    "attention required",
    "your request has been blocked",
    "access denied",
]
# Tags that dominate in boilerplate but not in real articles
_BOILERPLATE_TAGS = {"script", "style", "link", "meta", "noscript", "iframe", "svg"}


def _is_boilerplate(text: str) -> bool:
    """Check if fetched content is a bot challenge page, not real article text.

    Heuristics:
    - Very high tag-to-text ratio
    - Contains known boilerplate phrases
    - Missing basic article structure (sentences, paragraphs)
    """
    if not text or len(text) < 100:
        return True

    # Check for boilerplate phrases
    lower = text.lower()
    match_count = sum(1 for p in _BOILERPLATE_PATTERNS if p in lower)
    if match_count >= 2:
        return True

    # Check HTML tag density — boilerplate pages have lots of markup
    tag_chars = sum(
        len(m.group())
        for m in __import__("re").finditer(r"<[^>]+>", text)
    )
    if len(text) > 0 and (tag_chars / len(text)) > 0.4:
        return True

    # Check for minimum sentence structure
    sentence_count = len([s for s in text.split(".") if len(s.strip()) > 20])
    if sentence_count < 3 and len(text) > 500:
        return True

    return False


def fetch_url_content(url: str) -> str:
    """Four-stage scraping: trafilatura → requests (Chrome UA) → cloudscraper → text-extraction proxy.
    Each stage includes a boilerplate check.
    Includes special handling for PDF files.
    """
    # Handle PDF files separately
    is_pdf = False
    try:
        # Quick HEAD request to check content-type (with redirect following)
        head_resp = requests.head(url, allow_redirects=True, timeout=10)
        content_type = head_resp.headers.get('content-type', '').lower()
        if 'application/pdf' in content_type or url.lower().endswith('.pdf'):
            is_pdf = True
    except:
        # If HEAD fails, fall back to checking URL extension
        if url.lower().endswith('.pdf'):
            is_pdf = True
    
    if is_pdf:
        try:
            # Download the PDF
            resp = requests.get(url, timeout=30)
            if resp.status_code == 200:
                # Write to temp file and extract text with pdftotext
                import tempfile
                import os
                import subprocess
                with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
                    tmp.write(resp.content)
                    tmp_path = tmp.name
                
                try:
                    # Use pdftotext to extract text
                    result = subprocess.run(
                        ['pdftotext', '-layout', tmp_path, '-'],
                        capture_output=True,
                        text=True,
                        timeout=30
                    )
                    if result.returncode == 0:
                        text = result.stdout.strip()
                        if text and len(text) > 50:  # Reasonable minimum for academic paper
                            return text
                        else:
                            # Fall through to regular processing if PDF extraction failed
                            pass
                    else:
                        # Fall through to regular processing if pdftotext failed
                        pass
                finally:
                    # Clean up temp file
                    try:
                        os.unlink(tmp_path)
                    except:
                        pass
            else:
                # Fall through to regular processing if HTTP failed
                pass
        except Exception:
            # Fall through to regular processing if any error
            pass

    CHROME_UA = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    )
    extracted = ""

    # Stage 1: trafilatura (handles most news sites)
    try:
        downloaded = trafilatura.fetch_url(url)
        if downloaded:
            extracted = trafilatura.extract(downloaded, include_comments=False, include_tables=True)
            if extracted and len(extracted) > 200 and not _is_boilerplate(extracted):
                return extracted
    except Exception:
        pass

    # Stage 2: requests with a real Chrome UA
    try:
        resp = requests.get(url, headers={"User-Agent": CHROME_UA}, timeout=15)
        if resp.ok:
            soup = BeautifulSoup(resp.text, "lxml")
            for tag in soup(["script", "style", "nav", "footer", "aside"]):
                tag.decompose()
            extracted = soup.get_text(separator="\n", strip=True)[:8000]
            if len(extracted) > 200 and not _is_boilerplate(extracted):
                return extracted
    except Exception:
        pass

    # Stage 3: cloudscraper (bypasses Cloudflare/WAF)
    try:
        import cloudscraper
        scraper = cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "linux", "mobile": False}
        )
        resp = scraper.get(url, timeout=25)
        if resp.ok:
            soup = BeautifulSoup(resp.text, "lxml")
            for tag in soup(["script", "style", "nav", "footer", "aside"]):
                tag.decompose()
            extracted = soup.get_text(separator="\n", strip=True)[:8000]
            if len(extracted) > 200 and not _is_boilerplate(extracted):
                return extracted
    except ImportError:
        pass  # cloudscraper not installed, skip
    except Exception:
        pass

    # Stage 4: text-extraction proxy (bypasses paywalls, blocks)
    for proxy in PROXY_SERVICES:
        proxy_url = proxy.format(url=url)
        try:
            resp = requests.get(proxy_url, headers={"User-Agent": CHROME_UA}, timeout=20)
            if resp.ok:
                extracted = resp.text[:8000]
                if len(extracted) > 200 and not _is_boilerplate(extracted):
                    return extracted
        except Exception:
            continue

    return f"[Could not fetch URL: {url} — all fetch methods failed]"


# ─── Instagram ───────────────────────────────────────────────────────────────


def extract_shortcode(url: str) -> str | None:
    """Extract Instagram post/reel shortcode from URL."""
    m = INSTAGRAM_RE.search(url)
    return m.group(1) if m else None


_instaloader_instance = None
_whisper_model = None


def get_instaloader():
    """Singleton Instaloader instance."""
    global _instaloader_instance
    if _instaloader_instance is None:
        import instaloader
        L = instaloader.Instaloader(
            quiet=True,
            download_pictures=False,
            download_videos=False,
            download_video_thumbnails=False,
            download_geotags=False,
            download_comments=False,
            save_metadata=False,
            compress_json=False,
        )
        config_dir = Path.home() / ".config" / "instaloader"
        if config_dir.is_dir():
            session_files = list(config_dir.glob("session*"))
            if session_files:
                try:
                    L.load_session_from_file(None, str(session_files[0]))
                except Exception:
                    pass
        _instaloader_instance = L
    return _instaloader_instance


def get_whisper():
    """Singleton Whisper model (base)."""
    global _whisper_model
    if _whisper_model is None:
        import warnings
        warnings.filterwarnings("ignore", category=UserWarning, module="torch")
        import whisper
        _whisper_model = whisper.load_model("base")
    return _whisper_model


def transcribe_video(video_url: str) -> str:
    """Download a reel video and transcribe with Whisper."""
    tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
    try:
        resp = requests.get(video_url, stream=True, timeout=30)
        resp.raise_for_status()
        for chunk in resp.iter_content(chunk_size=8192):
            if chunk:
                tmp.write(chunk)
        tmp.close()
        model = get_whisper()
        result = model.transcribe(tmp.name, language="en")
        return result.get("text", "").strip()
    except Exception as e:
        return f"[transcription error: {e}]"
    finally:
        try:
            os.unlink(tmp.name)
        except Exception:
            pass


from datetime import datetime

# Matches og:description, e.g. 1,305 likes, 18 comments - get2ai on November 6, 2026: "caption".
_IG_DESC_RE = re.compile(
    r'^\s*(?P<likes>[\d.,]+[KkMm]?)\s+likes?,\s*'
    r'(?P<comments>[\d.,]+[KkMm]?)\s+comments?\s*-\s*'
    r'(?P<author>[\w.]+)\s+on\s+'
    r'(?P<date>[A-Z][a-z]+ \d{1,2}, \d{4})\s*:\s*'
    r'"(?P<caption>.*)"\.?\s*$',
    re.DOTALL,
)


def _parse_ig_count(s: str) -> int:
    """'1,305' -> 1305, '1.2K' -> 1200, '3M' -> 3000000."""
    s = s.replace(",", "").strip()
    mult = 1
    if s[-1:].lower() == "k":
        mult, s = 1_000, s[:-1]
    elif s[-1:].lower() == "m":
        mult, s = 1_000_000, s[:-1]
    try:
        return int(float(s) * mult)
    except ValueError:
        return 0


def _parse_ig_meta_tags(html: str, shortcode: str):
    """Parse Instagram page meta tags into (content, meta). None if nothing usable."""
    soup = BeautifulSoup(html, "lxml")

    def tag(*names):
        for n in names:
            t = soup.find("meta", attrs={"property": n}) or soup.find("meta", attrs={"name": n})
            if t and t.get("content"):
                return t["content"].strip()
        return ""

    desc = tag("og:description", "description", "twitter:description")
    keywords = tag("keywords")
    if not desc:
        return None
    meta = {"author": "", "date": "", "caption": "", "likes": 0, "comments_count": 0,
            "is_video": False, "shortcode": shortcode, "source": "meta_tags"}
    m = _IG_DESC_RE.match(desc)
    if m:
        meta["author"] = m["author"]
        meta["caption"] = m["caption"].strip()
        meta["likes"] = _parse_ig_count(m["likes"])
        meta["comments_count"] = _parse_ig_count(m["comments"])
        try:
            meta["date"] = datetime.strptime(m["date"], "%B %d, %Y").date().isoformat()
        except ValueError:
            meta["date"] = m["date"]
    else:
        meta["caption"] = desc
    if not meta["caption"]:
        return None
    parts = []
    if meta["author"]:
        parts.append(f"Author: @{meta['author']}")
    if meta["date"]:
        parts.append(f"Date: {meta['date']}")
    parts.append("Caption:\n" + meta["caption"])
    if meta["likes"]:
        parts.append(f"Likes: {meta['likes']}  Comments: {meta['comments_count']}")
    if keywords:
        parts.append(f"Keywords: {keywords}")
    return "\n\n".join(parts), meta


def fetch_instagram_content(url: str) -> tuple[str, dict]:
    """Fetch Instagram post/reel metadata and optional audio transcript.
    Returns (content_for_llm, metadata_for_display).

    Uses three strategies in order:
      1. Instaloader (best -- needs login session at ~/.config/instaloader/)
      2. Instagram oEmbed API (public, no login)
      3. Direct page scrape of meta tags (last resort)
    """
    shortcode = extract_shortcode(url)
    if not shortcode:
        return f"[Could not parse Instagram URL: {url}]", {}

    # Strategy 1: yt-dlp + Whisper (no login needed)
    try:
        import subprocess, tempfile, os as _os
        parts = []
        meta = {"is_video": True, "shortcode": shortcode}

        # Get metadata via yt-dlp --dump-json
        info_result = subprocess.run(
            ["/home/dp/.local/bin/yt-dlp", "--dump-json", "--quiet", url],
            capture_output=True, text=True, timeout=30
        )
        if info_result.returncode == 0:
            import json as _json
            info = _json.loads(info_result.stdout)
            author = info.get("channel") or info.get("uploader") or info.get("uploader_id", "")
            caption = info.get("description", "")
            likes = info.get("like_count", 0)
            upload_date = info.get("upload_date", "")
            meta["author"] = author
            meta["caption"] = caption
            meta["likes"] = likes
            meta["date"] = upload_date
            if author:
                parts.append(f"Author: @{author}")
            if upload_date:
                parts.append(f"Date: {upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:]}")
            if caption:
                parts.append("Caption:\n" + caption)
            if likes:
                parts.append(f"Likes: {likes}")

        # Download audio and transcribe
        with tempfile.TemporaryDirectory() as tmp:
            audio_path = _os.path.join(tmp, "audio.mp3")
            dl_result = subprocess.run(
                ["/home/dp/.local/bin/yt-dlp", "-x", "--audio-format", "mp3", "--quiet", "-o", audio_path, url],
                capture_output=True, text=True, timeout=120
            )
            if dl_result.returncode == 0 and _os.path.exists(audio_path):
                model = get_whisper()
                result = model.transcribe(audio_path)
                transcript = result["text"].strip()
                meta["transcript"] = transcript
                if transcript:
                    parts.append("Audio transcript:\n" + transcript)

        if parts:
            return "\n\n".join(parts), meta
    except Exception as _e:
        import logging as _log
        _log.getLogger("signal.scrapers").warning("yt-dlp strategy failed: %s", _e)

    # Strategy 2: oEmbed API (no login)
    try:
        resp = requests.get(
            "https://api.instagram.com/oembed",
            params={"url": url, "maxwidth": 640},
            timeout=15,
            headers={"User-Agent": "Mozilla/5.0 (compatible; SIGNALBot/1.0)"},
        )
        if resp.status_code == 200:
            data = resp.json()
            parts = []
            title = data.get("title", "")
            if title:
                parts.append(f"Title: {title}")
            author = data.get("author_name", "")
            if author:
                parts.append(f"Author: @{author}")
            desc = data.get("description", "")
            if desc:
                parts.append(f"Description:\n{desc}")
            content = "\n\n".join(parts) or f"[Instagram post {shortcode} -- no text returned from oEmbed]"
            meta = {
                "author": data.get("author_name", "unknown"),
                "date": "",
                "caption": data.get("description", ""),
                "likes": 0,
                "comments_count": 0,
                "is_video": False,
            }
            return content, meta
    except Exception:
        pass

    # Strategy 3: scrape page meta tags
    try:
        resp = requests.get(
            url,
            timeout=15,
            headers={"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36"},
        )
        if resp.status_code == 200:
            parsed = _parse_ig_meta_tags(resp.text, shortcode)
            if parsed:
                return parsed
            return f"[Instagram post {shortcode} -- could not extract content]", {}
    except Exception:
        pass

    return f"[Instagram post {shortcode} -- could not fetch: requires login]", {}


# ─── GitHub ──────────────────────────────────────────────────────────────────


def fetch_repo_info(owner: str, repo: str) -> dict | None:
    """Fetch repository metadata from GitHub API."""
    try:
        resp = requests.get(
            f"https://api.github.com/repos/{owner}/{repo}",
            headers={"Accept": "application/vnd.github.v3+json"},
            timeout=10,
        )
        if resp.status_code == 200:
            d = resp.json()
            return {
                "full_name": d.get("full_name"),
                "description": (d.get("description") or "")[:200],
                "stars": d.get("stargazers_count"),
                "language": d.get("language"),
                "topics": d.get("topics", [])[:5],
                "url": d.get("html_url"),
                "forks": d.get("forks_count"),
                "license": d.get("license", {}).get("spdx_id") if d.get("license") else None,
            }
    except Exception:
        pass
    return None


def search_repo_by_name(name: str) -> dict | None:
    """Search GitHub for a repository by name prefix variations."""
    for prefix in ["", "scrape", "ai-", "py-", "node-"]:
        q = f"{prefix}{name}"
        try:
            resp = requests.get(
                f"https://api.github.com/search/repositories?q={q}+in:name&sort=stars&per_page=1",
                headers={"Accept": "application/vnd.github.v3+json"},
                timeout=10,
            )
            if resp.status_code == 200:
                items = resp.json().get("items", [])
                if items:
                    d = items[0]
                    # Guard: require >100 stars to avoid irrelevant matches
                    if d.get("stargazers_count", 0) < 100:
                        continue
                    return {
                        "full_name": d.get("full_name"),
                        "description": (d.get("description") or "")[:200],
                        "stars": d.get("stargazers_count"),
                        "language": d.get("language"),
                        "topics": d.get("topics", [])[:5],
                        "url": d.get("html_url"),
                        "forks": d.get("forks_count"),
                        "license": d.get("license", {}).get("spdx_id") if d.get("license") else None,
                    }
        except Exception:
            pass
    return None


SLASH_REPO_RE = re.compile(r'(?<!/|\w)([A-Z][A-Za-z0-9_.-]+)/([A-Z][A-Za-z0-9_.-]+)(?!/|\w)')
GITHUB_CONTEXT_RE = re.compile(r'\b(github|repo|repos|repository|stars|MIT\s*license)\b', re.IGNORECASE)
REPO_CANDIDATE_RE = re.compile(r'[A-Z][a-z]+[A-Z][A-Za-z-]*')
_STOP_WORDS = {
    'the','a','an','is','was','are','were','it','its','this','that',
    'for','of','to','in','on','with','and','or','by','from','at','has',
    'have','had','not','but','all','just','got','dropped','one','free',
    'already','every','does','now','then','than','more','much','can',
    'will','would','could','should','may','also','very','here','there',
    'their','our','your','how','what','why','who','github','repo','repos',
    'repository','stars','license',
}


def _github_search(q: str, seen: set) -> dict | None:
    """Single GitHub search helper."""
    try:
        r = requests.get(
            f"https://api.github.com/search/repositories?q={quote(q)}+in:name&sort=stars&per_page=1",
            headers={"Accept": "application/vnd.github.v3+json"}, timeout=10,
        )
        if r.status_code == 200:
            items = r.json().get("items", [])
            if items and items[0].get("stargazers_count", 0) > 100:
                d = items[0]
                fn = d["full_name"].lower()
                if fn not in seen:
                    seen.add(fn)
                    return {
                        "full_name": d.get("full_name"),
                        "description": (d.get("description") or "")[:200],
                        "stars": d.get("stargazers_count"),
                        "language": d.get("language"),
                        "topics": d.get("topics", [])[:5],
                        "url": d.get("html_url"),
                        "forks": d.get("forks_count"),
                        "license": d.get("license", {}).get("spdx_id") if d.get("license") else None,
                    }
    except Exception:
        pass
    return None


def enrich_with_repos(content: str, raw_input: str = "") -> tuple[str, list[dict]]:
    """Scan content for repo references and enrich with GitHub metadata.
    Returns (enriched_content, list_of_repo_dicts).
    """
    scan_text = raw_input + "\n" + content
    seen = set()
    repos = []

    # 1. Match github.com/owner/repo URLs
    for m in GITHUB_REPO_RE.finditer(scan_text):
        owner, repo = m.group(1).strip("/"), m.group(2).strip("/")
        key = f"{owner}/{repo}"
        if key in seen or not owner or not repo:
            continue
        seen.add(key)
        info = fetch_repo_info(owner, repo)
        if info:
            repos.append(info)

    # 2. Match inline Owner/Repo patterns
    for m in SLASH_REPO_RE.finditer(scan_text):
        owner, repo = m.group(1), m.group(2)
        key = f"{owner}/{repo}"
        if key in seen:
            continue
        seen.add(key)
        info = fetch_repo_info(owner, repo)
        if info:
            repos.append(info)

    # 3. Content with GitHub context → search by candidate project names
    has_context = bool(GITHUB_CONTEXT_RE.search(scan_text))
    if has_context:
        seen.add("github")
        for m in REPO_CANDIDATE_RE.finditer(scan_text):
            name = m.group()
            if name.lower() in seen:
                continue
            seen.add(name.lower())
            info = search_repo_by_name(name)
            if info:
                repos.append(info)

    # 4. Smart fallback: keyword-based repo search
    if has_context and not repos and len(scan_text) > 50:
        terms = [w for w in re.findall(r'[A-Za-z][A-Za-z0-9]*', scan_text)
                 if w.lower() not in _STOP_WORDS and (len(w) > 2 or (len(w) == 2 and w[0].isupper()))]

        candidates = []
        for i in range(len(terms) - 1):
            info = _github_search(" ".join(terms[i:i+2]), seen)
            if info: candidates.append(info)

        for i in range(len(terms) - 1):
            info = _github_search(terms[i] + terms[i+1], seen)
            if info: candidates.append(info)

        if len(terms) > 2:
            for i in range(len(terms) - 2):
                info = _github_search(terms[i] + terms[i+1] + terms[i+2], seen)
                if info: candidates.append(info)

        if len(terms) > 2:
            for i in range(len(terms) - 2):
                joined = terms[i] + terms[i+1].lower() + terms[i+2].lower()
                info = _github_search(joined, seen)
                if info: candidates.append(info)

        for i in range(len(terms) - 1):
            info = _github_search(terms[i].title() + terms[i+1].title(), seen)
            if info: candidates.append(info)

        # 6. Try single words as potential repository names
        # (e.g., for cases like "these 3 repos are blowing up: strix page-agent meeting")
        for term in terms[:20]:  # Limit to first 20 terms to avoid excessive API calls
            # Skip very short terms and obvious non-repo words
            if len(term) >= 3 and term.lower() not in {'github', 'git', 'repo', 'repos', 'repository', 'source', 'code'}:
                info = _github_search(term, seen)
                if info: candidates.append(info)

        if candidates:
            candidates.sort(key=lambda x: x["stars"] or 0, reverse=True)
            repos.append(candidates[0])

    # Dedup
    seen_names = set()
    unique_repos = []
    for r in repos:
        key = r["full_name"].lower()
        if key not in seen_names:
            seen_names.add(key)
            unique_repos.append(r)
    repos = unique_repos

    if not repos:
        return content, []

    lines = [content, "", "--- Referenced Repositories ---"]
    for r in repos:
        bits = [f"{r['full_name']}: {r['description'] or 'No description'}"]
        meta_bits = []
        if r["stars"] is not None:
            meta_bits.append(f"stars: {r['stars']}")
        if r["language"]:
            meta_bits.append(r["language"])
        if r["topics"]:
            meta_bits.append(f"topics: {', '.join(r['topics'])}")
        if meta_bits:
            bits.append(" | ".join(meta_bits))
        lines.append("  ".join(bits))
    return "\n".join(lines), repos


# ─── Input Detection ─────────────────────────────────────────────────────────


def detect_input_type(text: str) -> str:
    """Guess whether user input is a URL, Instagram post, tweet, or article."""
    text = text.strip()
    if re.match(r"https?://", text):
        if INSTAGRAM_RE.search(text):
            return "instagram"
        return "url"
    if len(text) < 400 and ("#" in text or "@" in text):
        return "instagram"
    if len(text) < 300:
        return "tweet"
    return "article"


# ─── Vision-based Reel Card Extraction ───────────────────────────────────────

def fetch_reel_cards_with_vision(url: str, vision_model: str = "qwen3.5:9b", progress_callback=None) -> tuple[str, dict]:
    """Fetch Instagram carousel using instagrapi's resources (actual carousel structure in v3.0.14).
    Falls back to fetch_instagram_content (yt-dlp + oEmbed + scrape) if login fails.
    """
    import base64
    import io
    import logging
    import urllib.parse
    from PIL import Image

    log = logging.getLogger("signal.scrapers")

    # Try instagrapi login
    client = None
    try:
        from instagrapi import Client
        from signald.instagram_config import INSTAGRAM_USERNAME, INSTAGRAM_PASSWORD
        
        log.info("Initializing Instagram client...")
        client = Client()
        client.login(INSTAGRAM_USERNAME, INSTAGRAM_PASSWORD)
        log.info(f"✓ Logged in as {INSTAGRAM_USERNAME}")
    except TypeError as e:
        # Handle instagrapi bug: int(None) when ig-set-password-encryption-key-id header is missing
        if "int() argument must be a string" in str(e) and "NoneType" in str(e):
            log.warning(f"Instagram login failed due to instagrapi bug (missing encryption header): {e}")
            log.info("Falling back to fetch_instagram_content (no-login method)")
            return fetch_instagram_content(url)
        else:
            log.error(f"Instagram authentication failed (TypeError): {e}")
            return f"[Instagram login failed: {e}]", {}
    except Exception as e:
        log.error(f"Instagram authentication failed: {e}")
        return f"[Instagram login failed: {e}]", {}

    match = re.search(r'/(?:p|reel)/([A-Za-z0-9_-]+)', url)
    if not match:
        return "[Could not parse Instagram URL]", {}

    shortcode = match.group(1)
    
    parsed = urllib.parse.urlparse(url)
    params = urllib.parse.parse_qs(parsed.query)
    requested_index = None
    if 'img_index' in params:
        try:
            requested_index = int(params['img_index'][0])
        except (ValueError, IndexError):
            pass

    try:
        log.info(f"Fetching media {shortcode}...")
        media_pk = client.media_pk_from_code(shortcode)
        media = client.media_info(media_pk)
        
        if not media:
            return "[Could not fetch media]", {}

        log.info(f"Media type: {media.media_type} (1=photo, 8=carousel, 2=video)")

        instagram_meta = {
            "author": media.user.username if hasattr(media, 'user') and media.user else "",
            "caption": (media.caption_text or "") if hasattr(media, 'caption_text') else "",
            "is_carousel": media.media_type == 8,
            "requested_card": requested_index,
            "cards": []
        }

        content_parts = []
        carousel_items = []

        if media.media_type == 8:
            log.info(f"Carousel detected, fetching resources...")
            if hasattr(media, 'resources') and media.resources:
                carousel_items = list(enumerate(media.resources, 1))
                log.info(f"Found {len(carousel_items)} carousel items in resources")
            else:
                return "[Carousel resources not found]", {}
        else:
            log.info("Single media (not carousel)")
            carousel_items = [(1, media)]

        if not carousel_items:
            return "[No carousel items found]", {}

        if instagram_meta["caption"]:
            content_parts.append(f"Caption: {instagram_meta['caption']}")

        total_cards = len(carousel_items)
        content_parts.append(f"\n=== CAROUSEL ({total_cards} CARDS) ===\n")

        for card_num, (idx, item) in enumerate(carousel_items, 1):
            card_data = {"index": idx}
            if idx == requested_index:
                card_data["is_requested"] = True
            
            # Update progress
            if progress_callback:
                progress_callback(card_num, len(carousel_items))

            try:
                image_url = None
                
                if hasattr(item, 'thumbnail_url') and item.thumbnail_url:
                    image_url = str(item.thumbnail_url)
                elif hasattr(item, 'image_versions2'):
                    try:
                        image_url = str(item.image_versions2.candidates[0].url)
                    except (AttributeError, IndexError):
                        pass
                
                if not image_url:
                    log.warning(f"Card {idx}: No image URL found, skipping")
                    card_data["error"] = "No image URL"
                    content_parts.append(f"[Card {idx}] (no image available)")
                    instagram_meta["cards"].append(card_data)
                    continue

                log.info(f"Card {idx}: Downloading {image_url[:60]}...")
                img_resp = requests.get(str(image_url), timeout=15)
                img_resp.raise_for_status()
                img_data = img_resp.content
                
                log.info(f"✓ Card {idx} downloaded ({len(img_data)} bytes)")

                img = Image.open(io.BytesIO(img_data))
                img_bytes = io.BytesIO()
                img.save(img_bytes, format='JPEG')
                img_b64 = base64.b64encode(img_bytes.getvalue()).decode()

                prompt = f"Card {idx}/{total_cards}: Extract ALL visible text, headings, code, solutions, tips, key points. Be concise but thorough."
                resp = requests.post(
                    'http://localhost:11434/api/generate',
                    json={
                        "model": vision_model,
                        "prompt": prompt,
                        "images": [img_b64],
                        "stream": False
                    },
                    timeout=120
                )

                if resp.status_code == 200:
                    vision_result = resp.json().get('response', '')
                    card_data["vision_analysis"] = vision_result
                    marker = " [REQUESTED]" if idx == requested_index else ""
                    content_parts.append(f"[Card {idx}{marker}]\n{vision_result}")
                    log.info(f"✓ Card {idx} analyzed")
                else:
                    card_data["error"] = f"Vision HTTP {resp.status_code}"
                    content_parts.append(f"[Card {idx}] (vision analysis failed: HTTP {resp.status_code})")
                    log.warning(f"Card {idx}: Vision model returned HTTP {resp.status_code}")
            except Exception as e:
                log.warning(f"Card {idx} failed: {e}")
                card_data["error"] = str(e)
                content_parts.append(f"[Card {idx}] (error: {str(e)[:60]})")

            instagram_meta["cards"].append(card_data)

        return "\n".join(content_parts), instagram_meta
    except Exception as e:
        log.error(f"Media fetch failed: {e}")
        import traceback
        traceback.print_exc()
        return f"[Instagram media error: {e}]", {}

def is_instagram_carousel(url: str) -> bool:
    """Check if URL has ?img_index parameter (indicates carousel/multi-card post)."""
    import urllib.parse
    parsed = urllib.parse.urlparse(url)
    params = urllib.parse.parse_qs(parsed.query)
    return 'img_index' in params
