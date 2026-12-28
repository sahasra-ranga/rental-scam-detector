from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "processed" / "rentals.db"

# --- HDB rental data ---
HDB_DATASET_ID = "d_c9f57187485a850908655db0e8cfe651"
API_URL = "https://data.gov.sg/api/action/datastore_search"
PAGE_SIZE = 5000
SLEEP_SECONDS = 1   # be polite between requests
USER_AGENT = "rental-scam-detector (student project)"

# --- Fair-price model ---
MODEL_PATH = ROOT / "models" / "fair_price.joblib"
# The saved model learned from the latest 24 months only. If you retrain it
# on newer data, move this forward too.
MODEL_FIRST_MONTH = "2024-12"
# Fewest rentals needed to use a town's typical rent
MIN_TOWN_RENTALS = 10

# --- CEA register of property agents (also on data.gov.sg) ---
CEA_DATASET_ID = "d_07c63be0f37e6e59c07a4ddc2fd87fcb"

# --- Postal code -> address (two more HDB files on data.gov.sg) ---
POSTAL_CODES_CSV = ROOT / "data" / "hdb_postal_codes.csv"
HDB_BLOCKS_DATASET_ID = "d_17f5382f26140b1fdae0ba2ef6239d2f"      # HDB Property Information
HDB_BUILDINGS_DATASET_ID = "d_16b157c52ed637edd6ba1232e026258d"   # HDB Existing Building
DOWNLOAD_URL = "https://api-open.data.gov.sg/v1/public/api/datasets/{}/poll-download"

# --- LLM that reads the listing text ---
LLM_MODEL = "claude-haiku-5-5"
LLM_INPUT_USD_PER_MILLION = 0.10    # prices checked 25 Dec 2026
LLM_OUTPUT_USD_PER_MILLION = 0.50
FLAGS_CACHE = ROOT / "data" / "processed" / "flags_cache.json"

# --- Your own files ---
LISTINGS_CSV = RAW_DIR / "manual_listings.csv"
SYNTHETIC_CSV = ROOT / "tests" / "synthetic_listings.csv"
RESULTS_CSV = ROOT / "data" / "processed" / "risk_results.csv"
REPORTS_DIR = ROOT / "reports"
