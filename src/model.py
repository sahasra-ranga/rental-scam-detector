import sqlite3
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, TargetEncoder  
from src import config
import joblib

FEATURES = ["town", "flat_type", "months_since_2021", "month", "street_flat", "block_flat"]

def train_model():
    # 1. Load the clean data
    con = sqlite3.connect(config.DB_PATH)
    df = pd.read_sql("SELECT * FROM hdb_clean", con, parse_dates=["date"])
    con.close()
    
    # Combine location with flat type
    df["street_flat"] = df["street_name"] + " | " + df["flat_type"]
    df["block_flat"] = df["block"] + " " + df["street_flat"]

    # 2. Split by time: the latest 6 months are the test
    last = df["date"].max()
    cutoff = last - pd.DateOffset(months=6)
    train = df[(df["date"] <= cutoff) & (df["is_outlier"] == 0)]
    train = train[train["date"] > cutoff - pd.DateOffset(months=24)]   # recent rents only
    test = df[df["date"] > cutoff]
    print(f"Train: {len(train)} rows, up to {cutoff:%Y-%m}")
    print(f"Test:  {len(test)} rows, up to {last:%Y-%m}")

    # 3. Baseline: median rent per town + flat type, last 6 months of training
    recent = train[train["date"] > cutoff - pd.DateOffset(months=6)]
    medians = (recent.groupby(["town", "flat_type"])["monthly_rent"]
                     .median().rename("baseline").reset_index())
    base = test.merge(medians, on=["town", "flat_type"], how="left")["baseline"]
    base = base.fillna(recent["monthly_rent"].median())

    # 4. Random forest
    model = make_pipeline(
        make_column_transformer(
                    (OneHotEncoder(handle_unknown="ignore"), ["town", "flat_type"]),
                    (TargetEncoder(target_type="continuous", random_state=42),
                     ["street_flat", "block_flat"]),
                    remainder="passthrough"),
        RandomForestRegressor(n_estimators=100, min_samples_leaf=20,
                              n_jobs=-1, random_state=42))
    model.fit(train[FEATURES], train["monthly_rent"])
    pred = model.predict(test[FEATURES])
            

    # 5. Compare
    print(f"Baseline MAE:      S${mean_absolute_error(test['monthly_rent'], base):.0f}")
    print(f"Random forest MAE: S${mean_absolute_error(test['monthly_rent'], pred):.0f}")
    
    # 6. Retrain on the latest 24 months, including the test months, and save
    final = df[(df["is_outlier"] == 0) & (df["date"] > last - pd.DateOffset(months=24))]
    model.fit(final[FEATURES], final["monthly_rent"])
    path = config.ROOT / "models" / "fair_price.joblib"
    path.parent.mkdir(exist_ok=True)
    joblib.dump(model, path)
    print("Saved", path)
    return model

if __name__ == "__main__":
    train_model()
