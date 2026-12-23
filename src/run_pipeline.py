from src.fetch import fetch_all_hdb
from src.db import save_rentals
from src.clean import clean_rentals      # NEW: bring in the cleaning function

if __name__ == "__main__":
    rows = fetch_all_hdb()               # 1. download
    save_rentals(rows)                   # 2. save the raw rows to SQLite
    print(f"Done: saved {len(rows)} rentals")
    clean_rentals()                      # NEW: 3. clean, save to hdb_clean