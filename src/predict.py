import sqlite3
from datetime import date
import joblib
import pandas as pd
from src import config

def check_price(town, flat_type, block, street_name, asking_rent, listing_date=None):
    model = joblib.load(config.ROOT / "models" / "fair_price.joblib")
    when = pd.to_datetime(listing_date) if listing_date else date.today()
    street_flat = f"{street_name} | {flat_type}"
    row = pd.DataFrame([{
        "town": town, "flat_type": flat_type,
        "months_since_2021": (when.year - 2021) * 12 + when.month - 1,
        "month": when.month,
        "street_flat": street_flat,
        "block_flat": f"{block} {street_flat}",
    }])
    fair = model.predict(row)[0]
    gap = (asking_rent - fair) / fair * 100
    print(f"{block} {street_name}, {flat_type}")
    print(f"Asking S${asking_rent:.0f}, fair price about S${fair:.0f}, gap {gap:+.0f}%")
    return fair, gap

if __name__ == "__main__":
    # Try it on one random real rental, then pretend it's listed at half price
    con = sqlite3.connect(config.DB_PATH)
    r = pd.read_sql("SELECT * FROM hdb_clean ORDER BY RANDOM() LIMIT 1", con).iloc[0]
    con.close()
    place = (r["town"], r["flat_type"], r["block"], r["street_name"])
    fair, _ = check_price(*place, r["monthly_rent"], r["date"])
    check_price(*place, fair * 0.5)