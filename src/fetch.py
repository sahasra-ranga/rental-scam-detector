import json
import time
import requests
from src import config

def fetch_all_hdb():
    """Download every row, 1000 at a time, and save each page."""
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    all_rows, offset = [], 0
    headers = {"User-Agent": config.USER_AGENT}

    while True:
        params = {"resource_id": config.HDB_DATASET_ID,
                  "limit": config.PAGE_SIZE, "offset": offset}
        r = requests.get(config.API_URL, params=params, headers=headers, timeout=30)
        if r.status_code == 429:          # too many requests: wait, retry
            print("Rate limited, waiting 10s...")
            time.sleep(10)
            continue
        r.raise_for_status()

        rows = r.json()["result"]["records"]
        if not rows:
            break
        (config.RAW_DIR / f"hdb_{offset}.json").write_text(json.dumps(rows))
        all_rows.extend(rows)
        print(f"Got {len(all_rows)} rows so far")
        offset += config.PAGE_SIZE
        time.sleep(config.SLEEP_SECONDS)

    return all_rows