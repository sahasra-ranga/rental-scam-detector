"""Free tests: they use made-up LLM answers, so no API key or money is needed.

Run:  python -m pytest
"""
import pytest

from src import address, checks, flags, predict, score
from src.normalise import normalise_flat_type, normalise_phone, normalise_street, normalise_town


def make_facts(**changes):
    facts = {q: {"answer": "not_mentioned", "quote": ""} for q in flags.QUESTIONS}
    facts.update(stated_town=None, stated_flat_type=None, stated_monthly_rent=None,
                 rental_scope="not_mentioned")
    facts.update(changes)
    return facts


def yes(quote):
    return {"answer": "yes", "quote": quote}


@pytest.fixture
def fake_price(monkeypatch):
    """Pretend the fair price is always S$3,000."""
    def estimate(town, flat_type, block, street_name, asking_rent, listing_date=None):
        return {"fair": 3000, "gap": (asking_rent - 3000) / 30, "note": "", "row": None}
    monkeypatch.setattr(checks, "estimate_price", estimate)


LISTING = {"town": "Tampines", "flat_type": "4-room", "price": 3000, "contact_method": "in-app chat"}


# --- postal code ---
def test_postal_code_gives_address():
    expected = {"block": "813", "street_name": "TAMPINES ST 81", "town": "TAMPINES"}
    assert address.find_address("520813") == expected
    assert address.find_address(" S(520813) ") == expected


@pytest.mark.parametrize("bad", ["", "5208", "999999"])
def test_bad_postal_code_is_refused(bad):
    with pytest.raises(address.AddressError):
        address.find_address(bad)


# --- spelling ---
def test_spelling():
    assert normalise_town("amk") == "ANG MO KIO"
    assert normalise_town("Atlantis") is None
    assert normalise_flat_type("4 room") == "4-ROOM"
    assert normalise_flat_type("3 bedroom") is None
    streets = {"LOR 1 TOA PAYOH", "LOR 2 TOA PAYOH"}
    assert normalise_street("Toa Payoh Lorong 1", streets)[0] == "LOR 1 TOA PAYOH"
    assert normalise_street("Toa Payoh Lorong 9", streets)[0] is None


# --- privacy ---
def test_personal_details_are_hidden():
    text = flags.redact("Call Mr Tan at +65 9123 4567 or a@b.com, NRIC S1234567D, R012345A, wa.me/6591234567")
    for secret in ["Tan", "9123", "a@b.com", "S1234567D", "R012345A", "wa.me"]:
        assert secret not in text


def test_rent_is_not_hidden():
    assert flags.redact("Rent $3,200, blk 811, 520811") == "Rent $3,200, blk 811, 520811"


# --- quotes ---
def test_invented_quote_becomes_unclear():
    facts = make_facts(urgency=yes("pay within the hour"), avoids_viewing=yes("I am  Overseas"))
    checked = flags.verify_quotes(facts, "Sorry, I am overseas.")
    assert checked["urgency"]["answer"] == "unclear"
    assert checked["avoids_viewing"]["answer"] == "yes"


# --- score ---
def run(listing, facts, lookup=lambda reg_no: []):
    results, _ = checks.run_checks(listing, facts, lookup)
    assert len(results) == 10
    return score.score_results(results)


def test_normal_listing_is_low(fake_price):
    report = run(LISTING, make_facts(stated_town="Tampines"))
    assert (report["level"], report["points"]) == ("Low", 0)


def test_scammy_listing_is_high(fake_price):
    facts = make_facts(payment_before_viewing=yes("x"), avoids_viewing=yes("x"))
    report = run({**LISTING, "price": 1500}, facts)
    assert (report["level"], report["points"]) == ("High", 9)


def test_missing_information_is_not_low(fake_price):
    assert run({**LISTING, "contact_method": ""}, None)["level"] == "Not enough information"


def test_mismatch_is_found(fake_price):
    report = run(LISTING, make_facts(stated_flat_type="3-room", stated_monthly_rent=2000))
    assert report["points"] == 2
    assert "3-ROOM" in report["reasons"][0]["detail"]


def test_room_gets_no_price_check(fake_price):
    report = run({**LISTING, "price": 900}, make_facts(rental_scope="room"))
    assert report["points"] == 0


def test_agent_checks(fake_price):
    record = {"salesperson_name": "TEST AGENT", "estate_agent_name": "TEST AGENCY"}
    listing = {**LISTING, "agent_reg_no": "R012345A"}
    assert run(listing, make_facts(), lambda n: [])["points"] == 3
    assert run(listing, make_facts(), lambda n: [record])["points"] == 0
    assert run({**listing, "agent_phone_matches": "No"}, make_facts(), lambda n: [record])["points"] == 4
    assert run(LISTING, make_facts(claims_agent=yes("agent here")))["points"] == 2


# --- chat apps ---
def test_whatsapp_alone_adds_no_points(fake_price):
    whatsapp = {**LISTING, "contact_method": "WhatsApp"}
    assert run(whatsapp, make_facts())["points"] == 0
    assert run(LISTING, make_facts(off_platform=yes("WhatsApp me")))["points"] == 0
    assert run({**whatsapp, "price": 2250}, make_facts())["points"] == 2      # only the price counts


def test_whatsapp_counts_with_a_serious_sign(fake_price):
    whatsapp = {**LISTING, "contact_method": "WhatsApp"}
    assert run(whatsapp, make_facts(payment_before_viewing=yes("x")))["points"] == 4     # 3 + 1
    assert run(LISTING, make_facts(payment_before_viewing=yes("x")))["points"] == 3


def test_phone_check_without_a_registration_number(fake_price):
    listing = {**LISTING, "contact_method": "WhatsApp"}
    agent = make_facts(claims_agent=yes("agent here"))
    assert run({**listing, "agent_phone_matches": "Yes"}, make_facts())["points"] == 0
    assert run({**listing, "agent_phone_matches": "No"}, make_facts())["points"] == 0    # could be an owner
    assert run({**listing, "agent_phone_matches": "No"}, agent)["points"] == 7           # 2 + 4 + 1


# --- phone number and source ---
def test_phone_spelling():
    for text in ["91234567", "+65 9123 4567", "9123-4567", "https://wa.me/6591234567"]:
        assert normalise_phone(text) == "9123 4567"
    for text in ["", "1234", "+44 7911 123456", "51234567"]:
        assert normalise_phone(text) is None


def test_open_site_alone_adds_no_points(fake_price):
    for site in ["Facebook", "FB group", "Carousell"]:
        assert run({**LISTING, "source": site}, make_facts())["points"] == 0
        assert run({**LISTING, "source": site}, make_facts(payment_before_viewing=yes("x")))["points"] == 4


def test_propertyguru_never_lowers_the_score(fake_price):
    listing = {**LISTING, "source": "PropertyGuru"}
    assert run(listing, make_facts())["points"] == 0
    assert run(listing, make_facts(payment_before_viewing=yes("x")))["points"] == 3
    record = {"salesperson_name": "TEST AGENT", "estate_agent_name": "TEST AGENCY"}
    copied = {**listing, "agent_reg_no": "R012345A", "agent_phone_matches": "No"}
    assert run(copied, make_facts(), lambda n: [record])["points"] == 4       # real name, wrong phone


# --- typical rent for the town ---
@pytest.fixture
def fake_town(monkeypatch):
    """Tampines St 81 has 4-room rentals only. The town has 20 2-room and 3 1-room rentals."""
    street = "TAMPINES ST 81"
    monkeypatch.setattr(predict, "known_places", lambda: ({street}, {f"{street} | 4-ROOM"}, set()))
    monkeypatch.setattr(predict, "street_towns", lambda: {street: "TAMPINES"})
    monkeypatch.setattr(predict, "town_rent", lambda town, flat: {"2-ROOM": (2400.0, 20)}.get(flat, (2000.0, 3)))


def test_new_flat_type_on_a_street_uses_the_town(fake_town):
    price = predict.estimate_price("Tampines", "2-room", "813", "Tampines Street 81", 2400, "2026-12-01")
    assert (price["fair"], price["gap"], price["row"]) == (2400, 0, None)
    assert "20 2-room flats in Tampines" in price["note"]
    no_street = predict.estimate_price("Tampines", "2-room", "", "", 1200, "2026-12-01")
    assert no_street["gap"] == -50


def test_no_town_rent_without_enough_evidence(fake_town):
    few = predict.estimate_price("Tampines", "1-room", "813", "Tampines Street 81", 2000, "2026-12-01")
    private = predict.estimate_price("Marine Parade", "2-room", "", "Meyer Place", 2000, "2026-12-01")
    assert few["fair"] is None and "Too few" in few["note"]
    assert private["fair"] is None
