"""Add up the points and give a risk level with reasons.

The points are judgement calls based on common SPF/CEA warnings, not learned
from data. Change them here if your tests show they are off.

Run:  python -m src.score        (one made-up example, one small paid API call)
"""
from src import config
from src.checks import look_up_agent, run_checks
from src.flags import FlagsError, extract_flags, find_reg_no
from src.normalise import is_blank

# check name: (points, short label for the chart)
POINTS = {
    "price_low": (2, "Rent 20-34% below fair price"),
    "price_very_low": (3, "Rent 35%+ below fair price"),
    "mismatch": (2, "Text and listing don't match"),
    "payment_before_viewing": (3, "Payment before viewing"),
    "avoids_viewing": (3, "Avoids in-person viewing"),
    "urgency": (1, "Pressure to act fast"),
    "sensitive_info": (2, "Asks for ID or bank details"),
    "contact": (1, "Chat app plus a serious sign"),
    "source": (1, "Open site plus a serious sign"),
    "agent_no_number": (2, "Agent gives no reg number"),
    "agent_not_found": (3, "Agent not on CEA register"),
    "agent_phone": (4, "Agent's phone doesn't match"),
}
MEDIUM_FROM = 3
HIGH_FROM = 6
MIN_KNOWN = 5     # need answers to at least 5 of the 10 checks to say "Low"


def score_results(results):
    reasons = []
    for r in results:
        if r["status"] == "flag":
            points, label = POINTS[r["name"]]
            reasons.append({"label": label, "points": points, "detail": r["detail"]})
    reasons.sort(key=lambda reason: -reason["points"])

    total = sum(reason["points"] for reason in reasons)
    known = sum(r["status"] != "unknown" for r in results)
    if total >= HIGH_FROM:
        level = "High"
    elif total >= MEDIUM_FROM:
        level = "Medium"
    elif known < MIN_KNOWN:
        level = "Not enough information"
    else:
        level = "Low"
    return {"level": level, "points": total, "known": known, "checks": len(results),
            "reasons": reasons, "results": results}


def check_listing(listing, client=None, lookup=look_up_agent):
    """Check one listing (a dictionary with the manual_listings.csv columns)."""
    listing = dict(listing)
    description, chat = listing.get("description"), listing.get("chat_text")
    if is_blank(listing.get("agent_reg_no")):
        listing["agent_reg_no"] = find_reg_no(description, chat)
    facts = extract_flags(description, chat, client)
    results, price = run_checks(listing, facts, lookup)
    report = score_results(results)
    report["price"] = price
    return report


def print_report(report):
    print(f"\nRisk level: {report['level']}  ({report['points']} points, "
          f"{report['known']} of {report['checks']} checks answered)")
    for reason in report["reasons"]:
        print(f"  +{reason['points']}  {reason['detail']}")
    for r in report["results"]:
        if r["status"] != "flag":
            print(f"  {'ok' if r['status'] == 'ok' else '??'}  {r['detail']}")
    print("This is a risk signal, not proof. Nothing here says a person is a scammer.")


if __name__ == "__main__":
    from src.charts import points_chart

    example = {
        "listing_date": "2026-12-20", "price": 1800, "town": "Tampines", "block": "",
        "street_name": "Tampines Street 81", "flat_type": "4-room", "contact_method": "WhatsApp",
        "description": "Whole 4-room flat in Tampines, $1,800 a month. I am overseas now so no "
                       "viewing. Pay 1 month deposit today to secure, many people asking!",
    }
    try:
        report = check_listing(example)
    except FlagsError as error:
        raise SystemExit(f"Stopped: {error}")
    print_report(report)
    config.REPORTS_DIR.mkdir(exist_ok=True)
    path = config.REPORTS_DIR / "example_risk_points.png"
    points_chart(report).savefig(path, dpi=150)
    print("Chart saved to", path)
