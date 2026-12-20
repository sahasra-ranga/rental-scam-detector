from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "processed" / "rentals.db"

HDB_DATASET_ID = "d_c9f57187485a850908655db0e8cfe651"
API_URL = "https://data.gov.sg/api/action/datastore_search"
PAGE_SIZE = 5000
SLEEP_SECONDS = 1   # be polite between requests
USER_AGENT = "rental-scam-detector (student project)"