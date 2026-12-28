"""Build data/hdb_postal_codes.csv: postal code -> block, street and town.

You only need to run this again every few months, to pick up new blocks:
  python -m src.build_postal_codes

It joins two HDB files from data.gov.sg:
  A. HDB Existing Building    has postal code, block and a street CODE ("TAS13M")
  B. HDB Property Information has block and street NAME ("TAMPINES ST 12")

No file says which code is which street, so we work it out: a code and a name
are the same street when they have the same set of block numbers.
"""
import sqlite3
import time

import pandas as pd
import requests

from src import config

HEADERS = {"User-Agent": config.USER_AGENT}
MIN_OVERLAP = 0.9     # share of block numbers that must agree


def get_json(url, params=None):
    for _ in range(10):
        response = requests.get(url, params=params, headers=HEADERS, timeout=120)
        if response.status_code != 429:       # 429 = too many requests: wait, retry
            break
        time.sleep(10)
    response.raise_for_status()
    return response.json()


def download_buildings():
    """File A, as a table of block, code and postal_code."""
    link = get_json(config.DOWNLOAD_URL.format(config.HDB_BUILDINGS_DATASET_ID))["data"]["url"]
    rows = [f["properties"] for f in get_json(link)["features"]]
    df = pd.DataFrame(rows)[["BLK_NO", "ST_COD", "POSTAL_COD"]].astype(str)
    df.columns = ["block", "code", "postal_code"]
    df["postal_code"] = df["postal_code"].str.zfill(6)
    return df


def download_blocks():
    """File B, as a table of block, street_name and residential (Y or N)."""
    rows = []
    while True:
        page = get_json(config.API_URL, {"resource_id": config.HDB_BLOCKS_DATASET_ID,
                                         "limit": config.PAGE_SIZE, "offset": len(rows)})
        records = page["result"]["records"]
        if not records:
            break
        rows.extend(records)
        time.sleep(config.SLEEP_SECONDS)
    df = pd.DataFrame(rows)[["blk_no", "street", "residential"]]
    df.columns = ["block", "street_name", "residential"]
    return df


def match_codes(buildings, blocks):
    """Return {street code: street name}, leaving out codes we aren't sure about."""
    names = blocks.groupby("street_name")["block"].agg(set)
    matches = {}
    for code, code_blocks in buildings.groupby("code")["block"].agg(set).items():
        scores = names.map(lambda b: len(b & code_blocks) / len(b | code_blocks))
        best = scores[scores == scores.max()].index
        if len(best) > 1:       # a tie: codes start like a word in the name, "QUE01M" = QUEEN'S RD
            best = [s for s in best if any(w.startswith(code[:2]) for w in s.split())]
        if scores.max() >= MIN_OVERLAP and len(best) == 1:
            matches[code] = best[0]
    return matches


def build():
    buildings, blocks = download_buildings(), download_blocks()
    matches = match_codes(buildings, blocks)

    df = buildings.assign(street_name=buildings["code"].map(matches))
    df = df.merge(blocks[blocks["residential"] == "Y"], on=["block", "street_name"])

    con = sqlite3.connect(config.DB_PATH)
    towns = pd.read_sql("SELECT DISTINCT street_name, town FROM hdb_clean", con)
    con.close()
    df = df.merge(towns, on="street_name", how="left")     # no town = no rentals there yet

    df = df[["postal_code", "block", "street_name", "town"]].drop_duplicates()
    df = df.sort_values(["postal_code", "block"])
    df.to_csv(config.POSTAL_CODES_CSV, index=False)
    print(f"Matched {len(matches)} of {buildings['code'].nunique()} street codes")
    print(f"Saved {len(df)} blocks ({(blocks['residential'] == 'Y').sum()} residential blocks in HDB's list)")


if __name__ == "__main__":
    build()
