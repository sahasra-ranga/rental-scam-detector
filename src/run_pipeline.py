from src.fetch import fetch_all_hdb
from src.db import save_rentals

if __name__ == "__main__":
    rows = fetch_all_hdb()
    save_rentals(rows)
    print(f"Done: saved {len(rows)} rentals")