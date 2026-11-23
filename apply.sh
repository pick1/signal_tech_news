cd /home/dp/projects/signal && cp signald/scrapers.py signald/scrapers.py.bak && python3 - <<'PY'
import re
p = "signald/scrapers.py"
s = open(p).read()

helpers = r'''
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


'''

new_s3 = '''    # Strategy 3: scrape page meta tags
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

'''

anchor = "def fetch_instagram_content("
assert s.count(anchor) == 1 and "_parse_ig_meta_tags" not in s, "anchor missing or already patched"
s = s.replace(anchor, helpers.lstrip("\n") + anchor, 1)

start = s.index("    # Strategy 3: scrape page meta tags")
end = s.index('    return f"[Instagram post {shortcode} -- could not fetch: requires login]"', start)
s = s[:start] + new_s3 + s[end:]

dead = '''    # If login failed (client is None), fall back to no-login method
    if client is None:
        log.info("Using fallback fetch_instagram_content")
        return fetch_instagram_content(url)

'''
s = s.replace(dead, "", 1)
open(p, "w").write(s)
print("PATCHED")
PY
grep -n "def _parse_ig\|_IG_DESC_RE = \|Strategy 3\|_parse_ig_meta_tags(resp\|client is None" signald/scrapers.py
venv/bin/python -m py_compile signald/scrapers.py && echo COMPILE_OK
venv/bin/python -c "import sys; sys.path.append('.'); from signald.scrapers import fetch_instagram_content as f; c,m=f('https://www.instagram.com/p/DfZzqG2jfEb/'); print(c); print(m)"
