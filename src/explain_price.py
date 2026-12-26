"""Use SHAP to explain the fair-price model (not the risk score).

SHAP starts from the model's average rent and shows how much each feature
moves the estimate up or down for one flat.

Run:  python -m src.explain_price
"""
import sqlite3
from functools import lru_cache

import numpy as np
import pandas as pd
import shap

from src import config
from src.charts import importance_chart, price_chart
from src.model import FEATURES
from src.predict import estimate_price, load_model


@lru_cache(maxsize=1)
def _explainer():
    return shap.TreeExplainer(load_model()[-1])     # [-1] is the random forest


def _group_of(column):
    """The model splits town into 27 columns. Join them back into one feature.

    Street and block were each combined with the flat type in training, so most
    of the flat type's effect shows up there, not under "Flat type".
    """
    if "town_" in column:
        return "Town"
    if "flat_type_" in column:
        return "Flat type"
    if "street_flat" in column:
        return "Street + flat type"
    if "block_flat" in column:
        return "Block + flat type"
    return "Time of listing"


def _grouped_shap(rows):
    """One row per flat, one column per feature, values in S$."""
    prepare = load_model()[0]
    table = prepare.transform(rows[FEATURES])
    table = table.toarray() if hasattr(table, "toarray") else table
    values = _explainer().shap_values(np.asarray(table, dtype=float), check_additivity=False)
    columns = [_group_of(c) for c in prepare.get_feature_names_out()]
    return pd.DataFrame(values, columns=columns, index=rows.index).T.groupby(level=0).sum().T


def explain_row(row):
    """Explain one estimate. row comes from estimate_price(...)["row"]."""
    parts = _grouped_shap(row).iloc[0].sort_values(key=abs, ascending=False)
    return {
        "average": float(np.ravel(_explainer().expected_value)[0]),
        "fair": float(load_model().predict(row)[0]),
        "parts": {name: float(value) for name, value in parts.items()},
    }


def overall_importance(sample_size=300):
    """Average effect of each feature over a random sample of recent rentals."""
    con = sqlite3.connect(config.DB_PATH)
    df = pd.read_sql("SELECT * FROM hdb_clean WHERE date >= ? AND is_outlier = 0", con,
                     params=[config.MODEL_FIRST_MONTH + "-01"])
    con.close()
    df = df.sample(min(sample_size, len(df)), random_state=42)
    df["street_flat"] = df["street_name"] + " | " + df["flat_type"]
    df["block_flat"] = df["block"] + " " + df["street_flat"]
    return _grouped_shap(df).abs().mean().sort_values(ascending=False).to_dict()


if __name__ == "__main__":
    config.REPORTS_DIR.mkdir(exist_ok=True)

    price = estimate_price("TOA PAYOH", "3-ROOM", "117", "LOR 1 TOA PAYOH", 3200, "2026-12-01")
    explanation = explain_row(price["row"])
    print(f"Average S${explanation['average']:.0f} -> fair price S${explanation['fair']:.0f}")
    for name, value in explanation["parts"].items():
        print(f"  {name:20} {value:+.0f}")
    price_chart(explanation).savefig(config.REPORTS_DIR / "shap_one_flat.png", dpi=150)

    print("Checking 300 recent rentals, this can take a minute or two...")
    importance_chart(overall_importance()).savefig(config.REPORTS_DIR / "shap_overall.png", dpi=150)
    print("Saved shap_one_flat.png and shap_overall.png in", config.REPORTS_DIR)
