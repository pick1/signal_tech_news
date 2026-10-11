"""Instagram authentication config for instagrapi."""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file first
env_file = Path(__file__).parent.parent / ".env"
if env_file.exists():
    load_dotenv(env_file)

# Now read from environment
INSTAGRAM_USERNAME = os.getenv("INSTAGRAM_USERNAME", "").strip()
INSTAGRAM_PASSWORD = os.getenv("INSTAGRAM_PASSWORD", "").strip()

# Session cache directory
SESSION_DIR = Path(os.getenv("HOME")) / ".cache" / "signal" / "instagram"
SESSION_DIR.mkdir(parents=True, exist_ok=True)
SESSION_FILE = SESSION_DIR / "session.json"
