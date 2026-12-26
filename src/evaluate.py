"""Test the checker. Both commands use the paid API (repeat runs are free,
because answers are remembered).

  python -m src.evaluate synthetic   does the LLM answer the questions correctly?
  python -m src.evaluate listings    risk level for each row of manual_listings.csv
"""
import sys

import pandas as pd

from src import config
from src.flags import QUESTIONS, FlagsError, extract_flags
from src.score import check_listing


def evaluate_synthetic():
    df = pd.read_csv(config.SYNTHETIC_CSV, keep_default_na=False)
    right, total, false_alarms, missed = 0, 0, 0, 0
    for _, row in df.iterrows():
        facts = extract_flags(row["description"], row["chat_text"])
        for question in QUESTIONS:
            expected = row[question] == "yes"
            got = facts[question]["answer"] == "yes"
            total += 1
            right += expected == got
            false_alarms += got and not expected
            missed += expected and not got
            if expected != got:
                print(f"  #{row['id']} {question}: expected {row[question]}, "
                      f"LLM said {facts[question]['answer']} \"{facts[question]['quote']}\"")
    print(f"\n{right} of {total} answers correct on {len(df)} synthetic texts "
          f"({missed} warning signs missed, {false_alarms} false alarms).")
    print("These texts are made up, so this is not a scam detection accuracy.")


def evaluate_listings():
    if not config.LISTINGS_CSV.exists():
        raise SystemExit(f"File not found: {config.LISTINGS_CSV}")
    df = pd.read_csv(config.LISTINGS_CSV, dtype={"block": str})
    rows = []
    for number, listing in df.iterrows():
        report = check_listing(listing.to_dict())
        rows.append({
            "row": number + 2,       # the row number you see in Excel or Sheets
            "label": listing.get("label"), "level": report["level"], "points": report["points"],
            "checks_answered": f"{report['known']}/{report['checks']}",
            "reasons": "; ".join(r["label"] for r in report["reasons"]),
        })
    results = pd.DataFrame(rows)
    config.RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(config.RESULTS_CSV, index=False)
    print(results.to_string(index=False))
    print("\nHow many of each label got each level:")
    print(pd.crosstab(results["label"].fillna("no label"), results["level"]))
    print("\nSaved to", config.RESULTS_CSV)


if __name__ == "__main__":
    commands = {"synthetic": evaluate_synthetic, "listings": evaluate_listings}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        raise SystemExit("Usage: python -m src.evaluate synthetic   (or: listings)")
    try:
        commands[sys.argv[1]]()
    except FlagsError as error:
        raise SystemExit(f"Stopped: {error}")
