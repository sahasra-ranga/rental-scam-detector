from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "rentals.db"
LOG_DIR = ROOT / "logs"

BASE_URL = "PASTE_SEARCH_URL_HERE?page={page}"
MAX_PAGES = 5
MIN_DELAY = 2   # seconds between requests
MAX_DELAY = 5
USER_AGENT = "Mozilla/5.0 (student research project; contact: your_email@example.com)"