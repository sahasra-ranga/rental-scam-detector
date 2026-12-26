"""The checks. Each returns a dictionary:

  name    short name, used to look up the points in src/score.py
  status  "flag" (warning sign), "ok" or "unknown" (can't tell)
  detail  one sentence explaining why

"unknown" is never treated as safe.

Run:  python -m src.checks R012345A     (looks up one agent number)
"""
import json
import re
import sys

import pandas as pd
import requests

from src import config
from src.normalise import is_blank, normalise_flat_type, normalise_town
from src.predict import estimate_price

CHAT_APPS = ["whatsapp", "telegram", "wechat"]


def result(name, status, detail):
    return {"name": name, "status": status, "detail": detail}


# ---------- Price ----------
def check_price_gap(listing, facts):
    if facts and facts["rental_scope"] == "room":
        return result("price", "unknown", "This looks like a room. The fair price only covers whole flats."), None
    price = estimate_price(listing.get("town"), listing.get("flat_type"), listing.get("block"),
                           listing.get("street_name"), listing.get("price"),
                           listing.get("listing_date"))
    if price["gap"] is None:
        return result("price", "unknown", price["note"]), price

    gap = price["gap"]
    side = "below" if gap < 0 else "above"
    detail = f"Rent is {abs(gap):.0f}% {side} the fair price of about S${price['fair']:,.0f}."
    if price["note"]:
        detail += " " + price["note"]
    if gap <= -35:
        return result("price_very_low", "flag", detail), price
    if gap <= -20:
        return result("price_low", "flag", detail), price
    return result("price", "ok", detail), price


# ---------- Does the text match the listing's own fields? ----------
def check_mismatch(listing, facts):
    if not facts:
        return result("mismatch", "unknown", "No text to compare with the listing.")
    differences, compared = [], 0

    pairs = [
        ("town", normalise_town(facts["stated_town"]), normalise_town(listing.get("town"))),
        ("flat type", normalise_flat_type(facts["stated_flat_type"]),
         normalise_flat_type(listing.get("flat_type"))),
    ]
    for label, in_text, in_listing in pairs:
        if in_text and in_listing:
            compared += 1
            if in_text != in_listing:
                differences.append(f"{label}: text says {in_text}, listing says {in_listing}")

    rent_text = facts["stated_monthly_rent"]
    rent_listing = pd.to_numeric(listing.get("price"), errors="coerce")
    if rent_text and not pd.isna(rent_listing):
        compared += 1
        if abs(rent_text - rent_listing) > 50:
            differences.append(f"rent: text says S${rent_text:,.0f}, listing says S${rent_listing:,.0f}")

    if differences:
        return result("mismatch", "flag", "Details don't match. " + "; ".join(differences) + ".")
    if compared:
        return result("mismatch", "ok", "The details in the text match the listing.")
    return result("mismatch", "unknown", "The text doesn't repeat the town, flat type or rent.")


# ---------- The LLM's answers ----------
# question: (sentence when yes, sentence when no, status when the text says nothing)
TEXT_CHECKS = {
    "payment_before_viewing": ("Asks for money before a viewing", "Offers a viewing before payment", "unknown"),
    "avoids_viewing": ("Avoids an in-person viewing", "Offers an in-person viewing", "unknown"),
    "urgency": ("Pushes you to decide or pay quickly", "Doesn't rush you", "ok"),
    "sensitive_info": ("Asks for ID, Singpass or bank details early", "Doesn't ask for personal documents", "ok"),
}


def check_text(facts):
    results = []
    for name, (yes_text, no_text, silent_status) in TEXT_CHECKS.items():
        if not facts:
            results.append(result(name, "unknown", f"{yes_text}? No text to read."))
            continue
        answer, quote = facts[name]["answer"], facts[name]["quote"]
        if answer == "yes":
            results.append(result(name, "flag", f'{yes_text}: "{quote}"'))
        elif answer == "no":
            results.append(result(name, "ok", f'{no_text}: "{quote}"'))
        elif answer == "unclear":
            results.append(result(name, "unknown", f"{yes_text}? The LLM's quote wasn't in the text, so read it yourself."))
        else:
            results.append(result(name, silent_status, f"{yes_text}? Not in the text."))
    return results


# ---------- Contact method ----------
def check_contact(listing, facts):
    method = "" if is_blank(listing.get("contact_method")) else str(listing["contact_method"])
    if any(app in method.lower() for app in CHAT_APPS):
        return result("contact", "flag", f"Contact is through {method}, outside the listing site.")
    if facts and facts["off_platform"]["answer"] == "yes":
        return result("contact", "flag", f'Moves you to a chat app: "{facts["off_platform"]["quote"]}"')
    if method:
        return result("contact", "ok", f"Contact is through {method}.")
    return result("contact", "unknown", "Contact method not given.")


# ---------- Agent ----------
def look_up_agent(reg_no):
    """Search the CEA register. Returns a list of records (empty = not found)."""
    response = requests.get(
        config.API_URL,
        params={"resource_id": config.CEA_DATASET_ID,
                "filters": json.dumps({"registration_no": reg_no})},
        headers={"User-Agent": config.USER_AGENT}, timeout=30)
    response.raise_for_status()
    return response.json()["result"]["records"]


def check_agent(listing, facts, lookup=look_up_agent):
    """Two checks: is the number on the register, and does the phone match?"""
    reg_no = "" if is_blank(listing.get("agent_reg_no")) else str(listing["agent_reg_no"]).strip().upper()
    if not reg_no:
        if facts and facts["claims_agent"]["answer"] == "yes":
            return [result("agent_no_number", "flag", "Says they are an agent but gives no registration number."),
                    result("agent_phone", "unknown", "No registration number, so the phone can't be checked.")]
        if facts and facts["claims_agent"]["answer"] == "no":
            detail = "Says no agent is involved, so there is no register to check."
        else:
            detail = "No agent registration number given."
        return [result("agent", "unknown", detail),
                result("agent_phone", "unknown", "No agent number, so there is no phone number to compare.")]

    if not re.fullmatch(r"[RP]\d{6}[A-Z]", reg_no):
        register = result("agent_not_found", "flag", f"{reg_no} is not a valid registration number format.")
    else:
        try:
            records = lookup(reg_no)
        except (requests.RequestException, KeyError, ValueError):
            register = result("agent", "unknown", "Couldn't reach the CEA register. Try again later.")
        else:
            if records:
                r = records[0]
                register = result("agent", "ok", f"{reg_no} belongs to {r['salesperson_name']} of "
                                  f"{r['estate_agent_name']}. Check that this is who you're dealing with.")
            else:
                register = result("agent_not_found", "flag", f"{reg_no} is not on the CEA register.")

    # The downloadable register has no phone numbers, so you check this by hand
    phone = "" if is_blank(listing.get("agent_phone_matches")) else str(listing["agent_phone_matches"]).strip().lower()
    if phone in ("no", "false", "0", "0.0"):
        phone_check = result("agent_phone", "flag", "The phone number isn't the one CEA lists for this agent.")
    elif phone in ("yes", "true", "1", "1.0"):
        phone_check = result("agent_phone", "ok", "The phone number matches the CEA register.")
    else:
        phone_check = result("agent_phone", "unknown", "Compare the phone number with the CEA public register yourself.")
    return [register, phone_check]


def run_checks(listing, facts, lookup=look_up_agent):
    """Run everything. Returns (list of 9 results, price details)."""
    price_result, price = check_price_gap(listing, facts)
    results = [price_result, check_mismatch(listing, facts), *check_text(facts),
               check_contact(listing, facts), *check_agent(listing, facts, lookup)]
    return results, price


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m src.checks R012345A")
    print(check_agent({"agent_reg_no": sys.argv[1]}, None)[0]["detail"])
