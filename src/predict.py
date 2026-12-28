"""Estimate a fair rent for one whole HDB flat.

Run:  python -m src.predict
"""
import sqlite3
from datetime import date
from functools import lru_cache

import joblib
import pandas as pd

from src import config
from src.normalise import is_blank, normalise_flat_type, normalise_street, normalise_town


@lru_cache(maxsize=1)
def load_model():
    """Load the saved model once and reuse it (loading is slow)."""
    if not config.MODEL_PATH.exists():
        raise FileNotFoundError("No saved model yet. Run: python -m src.model")
    return joblib.load(config.MODEL_PATH)


@lru_cache(maxsize=1)
def known_places():
    """The streets and blocks the model saw in training."""
    encoder = load_model()[0].named_transformers_["targetencoder"]
    street_flats, block_flats = encoder.categories_
    streets = {s.split(" | ")[0] for s in street_flats}
    return streets, set(street_flats), set(block_flats)

@lru_cache(maxsize=1)
def street_towns():
    """Which town each street is in, e.g. {"LOR 1 TOA PAYOH": "TOA PAYOH"}."""
    con = sqlite3.connect(config.DB_PATH)
    df = pd.read_sql("SELECT DISTINCT street_name, town FROM hdb_clean", con)
    con.close()
    return dict(zip(df["street_name"], df["town"]))

def make_row(town, flat_type, block, street_name, when):
    """Build the one-row table the model expects."""
    street_flat = f"{street_name} | {flat_type}"
    return pd.DataFrame([{
        "town": town, "flat_type": flat_type,
        "months_since_2021": (when.year - 2021) * 12 + when.month - 1,
        "month": when.month,
        "street_flat": street_flat,
        "block_flat": f"{block} {street_flat}",
    }])


def estimate_price(town, flat_type, block, street_name, asking_rent, listing_date=None):
    """Compare a rent with the fair price.

    Returns a dictionary. "fair" and "gap" are None when we can't give a
    trustworthy estimate, and "note" says why.
    """
    result = {"fair": None, "gap": None, "note": "", "row": None}

    clean_town = normalise_town(town)
    clean_type = normalise_flat_type(flat_type)
    streets, street_flats, block_flats = known_places()
    street, suggestion = normalise_street(street_name, streets)

    if clean_town is None and street is not None:
        clean_town = street_towns().get(street)      # work it out from the street
    if clean_town is None and street is not None:
        result["note"] = "Town is missing or not an HDB town name."
        return result
    if clean_type is None:
        result["note"] = "Flat type is missing or not recognised (use e.g. 4-ROOM)."
        return result
    if street is None:
        hint = f" Did you mean {suggestion}?" if suggestion else ""
        result["note"] = "Street is missing or not in the HDB data (check the spelling, or it may be private housing)." + hint
        return result

    if is_blank(listing_date):
        when = pd.Timestamp(date.today())
    else:
        when = pd.to_datetime(listing_date, errors="coerce")
        if pd.isna(when):
            result["note"] = "Listing date is not readable (use YYYY-MM-DD)."
            return result
    if when < pd.Timestamp(config.MODEL_FIRST_MONTH + "-01"):
        result["note"] = f"Listing is older than the model's data ({config.MODEL_FIRST_MONTH})."
        return result

    asking = pd.to_numeric(asking_rent, errors="coerce")
    if pd.isna(asking) or asking <= 0:
        result["note"] = "Asking rent is missing."
        return result

    block = "" if is_blank(block) else str(block).strip().upper().removesuffix(".0")
    row = make_row(clean_town, clean_type, block, street, when)
    fair = float(load_model().predict(row)[0])
    result.update(fair=fair, gap=(float(asking) - fair) / fair * 100, row=row)
    if row["street_flat"][0] not in street_flats:
        result["note"] = "No recent rentals of this flat type on this street, so this is a rough estimate."
    elif row["block_flat"][0] not in block_flats:
        result["note"] = "Block not in the recent data, so this uses the street and town."
    return result


def check_price(town, flat_type, block, street_name, asking_rent, listing_date=None):
    """Same as before: print the result and return (fair, gap)."""
    result = estimate_price(town, flat_type, block, street_name, asking_rent, listing_date)
    print(f"{block} {street_name}, {flat_type}")
    if result["fair"] is None:
        print("No fair price:", result["note"])
    else:
        print(f"Asking S${asking_rent:.0f}, fair price about S${result['fair']:.0f}, "
              f"gap {result['gap']:+.0f}%")
    return result["fair"], result["gap"]


if __name__ == "__main__":
    # Try it on one random recent rental, then pretend it's listed at half price
    con = sqlite3.connect(config.DB_PATH)
    r = pd.read_sql(
        "SELECT * FROM hdb_clean WHERE date >= ? ORDER BY RANDOM() LIMIT 1",
        con, params=[config.MODEL_FIRST_MONTH + "-01"]).iloc[0]
    con.close()
    place = (r["town"], r["flat_type"], r["block"], r["street_name"])
    fair, _ = check_price(*place, r["monthly_rent"], r["date"])
    if fair:
        check_price(*place, fair * 0.5)
