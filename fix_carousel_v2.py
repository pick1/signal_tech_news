import sys

with open('signald/scrapers.py', 'r') as f:
    content = f.read()

start_idx = content.find('def fetch_reel_cards_with_vision(')
if start_idx == -1:
    print("ERROR: Function not found")
    sys.exit(1)

next_func = content.find('\ndef ', start_idx + 1)
if next_func == -1:
    next_func = len(content)

new_func = '''def fetch_reel_cards_with_vision(url: str, vision_model: str = "qwen3.5:9b") -> tuple[str, dict]:
    """Fetch Instagram carousel by enumerating img_index. Uses authenticated session for CDN access."""
    import base64
    import io
    import logging
    import urllib.parse
    from PIL import Image
    from urllib.parse import urlparse, urlunparse

    log = logging.getLogger("signal.scrapers")

    # Try to get authenticated instagrapi session
    auth_session = None
    try:
        from instagrapi import Client
        import os
        
        # Load credentials from environment
        username = os.getenv('INSTAGRAM_USERNAME')
        password = os.getenv('INSTAGRAM_PASSWORD')
        session_file = os.getenv('SESSION_FILE', 'instagram_session.json')
        
        if username and password:
            client = Client()
            # Try to load cached session first
            try:
                client.load_session_from_file(session_file)
                log.info("Loaded cached Instagram session")
            except:
                log.info(f"No cached session, logging in as {username}")
                client.login(username, password)
                client.dump_session_to_file(session_file)
            
            auth_session = client.private  # This is a requests.Session with auth
            log.info("✓ Authenticated Instagram session ready")
    except Exception as e:
        log.warning(f"Could not establish authenticated session: {e}")
        auth_session = None

    match = re.search(r'/(?:p|reel)/([A-Za-z0-9_-]+)', url)
    if not match:
        return "[Could not parse Instagram URL]", {}

    parsed = urllib.parse.urlparse(url)
    params = urllib.parse.parse_qs(parsed.query)
    requested_index = None
    if 'img_index' in params:
        try:
            requested_index = int(params['img_index'][0])
        except (ValueError, IndexError):
            pass

    parsed = urlparse(url)
    base_url = urlunparse((parsed.scheme, parsed.netloc, parsed.path, '', '', ''))

    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

        instagram_meta = {
            "author": "",
            "caption": "",
            "is_carousel": True,
            "requested_card": requested_index,
            "cards": []
        }

        content_parts = []
        carousel_images = []
        seen_urls = set()

        # Enumerate carousel pages to extract og:image URLs
        for idx in range(1, 25):
            enum_url = f"{base_url}?img_index={idx}"
            try:
                resp = requests.get(enum_url, headers=headers, timeout=10)
                resp.raise_for_status()
                img_match = re.search(r'<meta property="og:image" content="([^"]+)"', resp.text)
                
                if not img_match:
                    break

                img_url = img_match.group(1)
                if img_url in seen_urls:
                    break

                seen_urls.add(img_url)
                carousel_images.append((idx, img_url))

            except Exception as e:
                log.warning(f"Enumeration failed at card {idx}: {e}")
                break

        if not carousel_images:
            return "[No carousel images found]", {}

        # Extract caption from first page
        try:
            resp = requests.get(f"{base_url}?img_index=1", headers=headers, timeout=10)
            caption_match = re.search(r'<meta property="og:description" content="([^"]*)"', resp.text)
            if caption_match:
                instagram_meta["caption"] = caption_match.group(1)
        except:
            pass

        if instagram_meta["caption"]:
            content_parts.append(f"Caption: {instagram_meta['caption']}")

        total_cards = len(carousel_images)
        content_parts.append(f"\\n=== CAROUSEL ({total_cards} CARDS) ===\\n")

        # Process each carousel card with vision analysis
        for idx, img_url in carousel_images:
            card_data = {"index": idx}
            if idx == requested_index:
                card_data["is_requested"] = True

            try:
                # Download image using authenticated session if available
                if auth_session:
                    log.info(f"Downloading card {idx} via authenticated session")
                    img_resp = auth_session.get(img_url, timeout=10)
                else:
                    log.warning(f"No auth session - card {idx} may 403")
                    img_resp = requests.get(img_url, headers=headers, timeout=10)
                
                img_resp.raise_for_status()
                img = Image.open(io.BytesIO(img_resp.content))

                # Convert to base64 for vision model
                img_bytes = io.BytesIO()
                img.save(img_bytes, format='JPEG')
                img_b64 = base64.b64encode(img_bytes.getvalue()).decode()

                # Send to vision model
                prompt = f"Card {idx}/{total_cards}: Extract ALL text, headings, solutions, tips, key points. Be concise but thorough."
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
                    content_parts.append(f"[Card {idx}{marker}]\\n{vision_result}")
                    log.info(f"✓ Card {idx} analyzed")
                else:
                    card_data["error"] = "Vision failed"
                    content_parts.append(f"[Card {idx}] (vision analysis failed)")
            except Exception as e:
                log.warning(f"Card {idx} failed: {e}")
                card_data["error"] = str(e)
                content_parts.append(f"[Card {idx}] (error: {str(e)[:80]})")

            instagram_meta["cards"].append(card_data)

        return "\\n".join(content_parts), instagram_meta

    except Exception as e:
        log.error(f"Carousel enumeration failed: {e}")
        return f"[Instagram carousel error: {e}]", {}

'''

content = content[:start_idx] + new_func + content[next_func:]

with open('signald/scrapers.py', 'w') as f:
    f.write(content)

print("✓ Fixed fetch_reel_cards_with_vision() — now initializes Client directly from .env")
