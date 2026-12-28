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
# Licensed agents and owners use chat apps too, so a chat app alone adds no
# points. It counts only next to a serious sign, because asking for money or ID
# over WhatsApp is the pattern in the SPF and CEA rental scam warnings.
SERIOUS_SIGNS = {"payment_before_viewing", "sensitive_info",
                 "agent_no_number", "agent_not_found", "agent_phone"}


def has_serious_sign(results):
    return any(r["status"] == "flag" and r["name"] in SERIOUS_SIGNS for r in results)


def check_contact(listing, facts, other_results):
    """Run this last: it needs the results of the text and agent checks."""
    method = "" if is_blank(listing.get("contact_method")) else str(listing["contact_method"])
    asks_to_move = bool(facts) and facts["off_platform"]["answer"] == "yes"
    if not asks_to_move and not any(app in method.lower() for app in CHAT_APPS):
        if method:
            return result("contact", "ok", f"Contact is through {method}.")
        return result("contact", "unknown", "Contact method not given.")

    if has_serious_sign(other_results):
        return result("contact", "flag", "Uses a chat app, together with another serious warning sign.")
    if any(r["status"] == "ok" and r["name"] == "agent_phone" for r in other_results):
        return result("contact", "ok", "Uses a chat app, and the phone number is on the CEA register.")
    return result("contact", "unknown", "Uses a chat app. That's normal, so it adds no points, but "
                  "check who is behind the number before you pay.")


# ---------- Where the listing was posted ----------
# Anyone can post on these. Plenty of real owners do, so like a chat app, the
# site alone adds no points and counts only next to a serious sign.
OPEN_SITES = {"facebook": "Facebook", "fb": "Facebook", "carousell": "Carousell"}


def check_source(listing, other_results):
    """Run this after the text and agent checks."""
    source = "" if is_blank(listing.get("source")) else str(listing["source"]).strip()
    words = re.findall(r"[a-z]+", source.lower())
    site = next((name for word, name in OPEN_SITES.items() if word in words), None)
    if site:
        if has_serious_sign(other_results):
            return result("source", "flag", f"Posted on {site}, together with another serious warning sign.")
        return result("source", "unknown", f"Posted on {site}, where anyone can post. That adds no points, "
                      "but check who the poster is.")
    if "propertyguru" in "".join(words):
        if is_blank(listing.get("agent_reg_no")):
            return result("source", "unknown", "Posted on PropertyGuru, where listings mostly come from "
                          "registered agents. Ask for the agent's registration number.")
        return result("source", "ok", "Posted on PropertyGuru, where listings mostly come from registered "
                      "agents. Agents can be impersonated, so still check the phone number.")
    if source:
        return result("source", "unknown", f"Posted on {source}. No rule for this site.")
    return result("source", "unknown", "You didn't say where the listing was posted.")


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


def check_agent_phone(listing):
    """The downloadable register has no phone numbers, so you check this by hand."""
    phone = "" if is_blank(listing.get("agent_phone_matches")) else str(listing["agent_phone_matches"]).strip().lower()
    if phone in ("no", "false", "0", "0.0"):
        return result("agent_phone", "flag", "The phone number isn't the one CEA lists for this agent.")
    if phone in ("yes", "true", "1", "1.0"):
        return result("agent_phone", "ok", "The phone number matches the CEA register.")
    return result("agent_phone", "unknown", "Compare the phone number with the CEA public register yourself.")


def check_agent(listing, facts, lookup=look_up_agent):
    """Two checks: is the number on the register, and does the phone match?"""
    reg_no = "" if is_blank(listing.get("agent_reg_no")) else str(listing["agent_reg_no"]).strip().upper()
    if not reg_no:
        if facts and facts["claims_agent"]["answer"] == "yes":
            return [result("agent_no_number", "flag", "Says they are an agent but gives no registration number."),
                    check_agent_phone(listing)]
        if facts and facts["claims_agent"]["answer"] == "no":
            detail = "Says no agent is involved, so there is no register to check."
        else:
            detail = "No agent registration number given."
        phone_check = check_agent_phone(listing)
        if phone_check["status"] != "ok":      # an owner's phone isn't on the register, and that's fine
            phone_check = result("agent_phone", "unknown", "No agent named, so there is no register entry to compare.")
        return [result("agent", "unknown", detail), phone_check]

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

    return [register, check_agent_phone(listing)]


def run_checks(listing, facts, lookup=look_up_agent):
    """Run everything. Returns (list of 10 results, price details)."""
    price_result, price = check_price_gap(listing, facts)
    results = [price_result, check_mismatch(listing, facts), *check_text(facts),
               *check_agent(listing, facts, lookup)]
    contact, source = check_contact(listing, facts, results), check_source(listing, results)
    results += [contact, source]
    return results, price


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m src.checks R012345A")
    print(check_agent({"agent_reg_no": sys.argv[1]}, None)[0]["detail"])
