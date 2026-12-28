"""Turn the many ways people write a town, flat type or street into the
spelling used in the HDB data, e.g. "Toa Payoh Lorong 1" -> "LOR 1 TOA PAYOH".
"""
import difflib
import re

TOWNS = [
    "ANG MO KIO", "BEDOK", "BISHAN", "BUKIT BATOK", "BUKIT MERAH", "BUKIT PANJANG",
    "BUKIT TIMAH", "CENTRAL", "CHOA CHU KANG", "CLEMENTI", "GEYLANG", "HOUGANG",
    "JURONG EAST", "JURONG WEST", "KALLANG/WHAMPOA", "MARINE PARADE", "PASIR RIS",
    "PUNGGOL", "QUEENSTOWN", "SEMBAWANG", "SENGKANG", "SERANGOON", "TAMPINES",
    "TENGAH", "TOA PAYOH", "WOODLANDS", "YISHUN",
]
FLAT_TYPES = ["1-ROOM", "2-ROOM", "3-ROOM", "4-ROOM", "5-ROOM", "EXECUTIVE"]

TOWN_NICKNAMES = {
    "AMK": "ANG MO KIO", "CCK": "CHOA CHU KANG", "KALLANG": "KALLANG/WHAMPOA",
    "WHAMPOA": "KALLANG/WHAMPOA", "CENTRAL AREA": "CENTRAL",
}

# Full word -> the short form HDB uses in street names
STREET_WORDS = {
    "AVENUE": "AVE", "STREET": "ST", "ROAD": "RD", "DRIVE": "DR", "CRESCENT": "CRES",
    "NORTH": "NTH", "SOUTH": "STH", "CENTRAL": "CTRL", "BUKIT": "BT", "JALAN": "JLN",
    "LORONG": "LOR", "UPPER": "UPP", "CLOSE": "CL", "PLACE": "PL", "PARK": "PK",
    "GARDENS": "GDNS", "GARDEN": "GDN", "TERRACE": "TER", "HEIGHTS": "HTS",
    "KAMPONG": "KG", "TANJONG": "TG", "MARKET": "MKT", "COMMONWEALTH": "C'WEALTH",
    "SAINT": "ST.",
}


def is_blank(value):
    """True for None, empty text and the NaN that pandas uses for empty cells."""
    return value is None or value != value or str(value).strip() == ""


def normalise_town(value):
    """Return the HDB town name, or None if we don't recognise it."""
    if is_blank(value):
        return None
    text = re.sub(r"\s+", " ", str(value)).strip().upper()
    text = TOWN_NICKNAMES.get(text, text)
    return text if text in TOWNS else None


def normalise_flat_type(value):
    """Return e.g. "3-ROOM", or None. "3 bedroom" is NOT the same as "3-room"."""
    if is_blank(value):
        return None
    text = str(value).upper()
    if re.search(r"\b(EXECUTIVE|EA|EM|MAISONETTE)\b", text):
        return "EXECUTIVE"
    match = re.search(r"\b([1-5])\s*-?\s*(?:ROOM|RM|R)\b", text)
    return f"{match.group(1)}-ROOM" if match else None


def normalise_phone(value):
    """Return a Singapore number as "9123 4567", or None if it isn't one.

    Accepts "+65 9123-4567", "6591234567" and "wa.me/6591234567".
    """
    if is_blank(value):
        return None
    text = re.sub(r"^(https?://)?wa\.me/", "", str(value).strip(), flags=re.IGNORECASE)
    match = re.fullmatch(r"(?:\+?65)?([3689]\d{7})", re.sub(r"[\s().-]", "", text))
    return f"{match.group(1)[:4]} {match.group(1)[4:]}" if match else None


def _street_words(street):
    text = str(street).upper().replace(",", " ").replace("\u2019", "'")
    return [STREET_WORDS.get(word, word) for word in text.split()]


def normalise_street(value, known_streets):
    """Return (street, suggestion). street is None if there is no safe match."""
    if is_blank(value):
        return None, None
    raw = re.sub(r"\s+", " ", str(value)).strip().upper()
    if raw in known_streets:
        return raw, None
    words = _street_words(raw)
    # Same words in any order: "TOA PAYOH LOR 1" matches "LOR 1 TOA PAYOH"
    matches = [s for s in known_streets if sorted(s.split()) == sorted(words)]
    if len(matches) == 1:
        return matches[0], None
    close = difflib.get_close_matches(" ".join(words), list(known_streets), n=1)
    return None, (close[0] if close else None)
