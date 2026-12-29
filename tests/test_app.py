"""Free tests of the demo page. The real check is replaced, so nothing is paid for."""
from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src import score, style

APP = str(Path(__file__).resolve().parent.parent / "app.py")
FULL = {"Postal code *": "520813", "Listing description *": "Nice flat", "Flat type *": "4-ROOM",
        "Monthly rent (S$) *": 3000, "Listing date *": date(2026, 12, 1), "Where was it posted? *": "Facebook"}


@pytest.fixture
def checked(monkeypatch):
    """Collects the listings that get past the compulsory fields."""
    listings = []

    def fake_check(listing):
        listings.append(listing)
        return {"level": "Low", "points": 0, "known": 5, "checks": 10, "reasons": [], "results": [], "price": None}
    monkeypatch.setattr(score, "check_listing", fake_check)
    return listings


def submit(fields):
    """Fill in the page, press the button and return the error messages."""
    page = AppTest.from_file(APP, default_timeout=60).run()
    for label, value in fields.items():
        widgets = [*page.text_input, *page.text_area, *page.selectbox, *page.number_input, *page.date_input]
        next(w for w in widgets if w.label == label).set_value(value)
    page.button[0].click().run()
    assert not page.exception
    return [e.value for e in page.error]


def test_complete_listing_is_checked(checked):
    assert submit(FULL) == []
    assert checked[0]["street_name"] == "TAMPINES ST 81"


def test_block_and_street_replace_the_postal_code(checked):
    address = {"Block *": "813", "Street *": "Tampines Street 81"}
    fields = {k: v for k, v in FULL.items() if k != "Postal code *"}
    assert submit({**fields, **address}) == []
    assert len(checked) == 1
    for label in address:                          # one without the other isn't enough
        assert "block and street" in submit({**fields, label: address[label]})[0]
    assert len(checked) == 1


@pytest.mark.parametrize("label", FULL)
def test_each_compulsory_field(checked, label):
    errors = submit({k: v for k, v in FULL.items() if k != label})
    assert len(errors) == 1 and errors[0].startswith("Please fill in: ")
    assert ";" not in errors[0]                    # only the missing field is named
    assert checked == []


def test_blank_text_and_zero_rent_count_as_missing(checked):
    errors = submit({**FULL, "Listing description *": "   ", "Monthly rent (S$) *": 0})
    assert errors == ["Please fill in: Listing description; Monthly rent."]
    assert checked == []


# --- the result at the top ---
@pytest.mark.parametrize("level", ["Low", "Medium", "High"])
def test_badge_highlights_only_the_current_level(level):
    html = style.risk_badge({"level": level, "points": 1, "known": 8, "checks": 10})
    assert f"{level} risk" in html and "1 point from" in html
    assert html.count("#FFFFFF") == 1              # one solid segment with white text


def test_badge_without_enough_information_is_grey():
    html = style.risk_badge({"level": "Not enough information", "points": 0, "known": 3, "checks": 10})
    assert "#FFFFFF" not in html and "Not enough information risk" not in html


def test_price_cards():
    html = style.price_cards(1500, {"fair": 2400.0, "gap": -37.5})
    assert "S$1,500" in html and "S$2,400" in html and "38% below" in html
    for no_price in (None, {"fair": None, "gap": None}):      # None = the text says it's a room
        assert "Not available" in style.price_cards(1500, no_price)
