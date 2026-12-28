"""Turn a Singapore postal code into the block, street and town of an HDB flat.

It looks in data/hdb_postal_codes.csv, so it needs no internet or account.
src/build_postal_codes.py makes that file.

Run:  python -m src.address 520813
"""
import re
import sys
from functools import lru_cache

import pandas as pd

from src import config
from src.normalise import is_blank


class AddressError(Exception):
    """The postal code couldn't be used. The message says why."""


def clean_postal_code(value):
    """Return the 6 digits, e.g. "S(520813)" -> "520813"."""
    text = "" if is_blank(value) else str(value).strip()
    match = re.fullmatch(r"(?:singapore|s)?\s*\(?\s*(\d{6})\s*\)?", text, re.IGNORECASE)
    if not match:
        raise AddressError("A Singapore postal code has 6 digits, such as 520813.")
    return match.group(1)


@lru_cache(maxsize=1)
def load_postal_codes():
    """Load the file once. Reading as text keeps the 0 at the start of "050001"."""
    if not config.POSTAL_CODES_CSV.exists():
        raise AddressError("data/hdb_postal_codes.csv is missing. Run: python -m src.build_postal_codes")
    df = pd.read_csv(config.POSTAL_CODES_CSV, dtype=str, keep_default_na=False)
    return df.set_index("postal_code").to_dict("index")


def find_address(postal_code):
    """Return {"block", "street_name", "town"} in HDB's spelling, or raise AddressError."""
    postal_code = clean_postal_code(postal_code)
    address = load_postal_codes().get(postal_code)
    if address is None:
        raise AddressError(f"{postal_code} isn't in HDB's list of residential blocks. Check the number. "
                           "If it's right, it may be private housing, which this tool doesn't cover.")
    return dict(address)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m src.address 520813")
    try:
        print(find_address(sys.argv[1]))
    except AddressError as error:
        raise SystemExit(f"Stopped: {error}")
