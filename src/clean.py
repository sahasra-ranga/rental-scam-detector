import sqlite3
import pandas as pd
from src import config

def clean_rentals():
    con = sqlite3.connect(config.DB_PATH)
    df = pd.read_sql("SELECT * FROM hdb_rentals", con)
    n0 = len(df)

    # 1. Types
    df["date"] = pd.to_datetime(df["rent_approval_date"], errors="coerce")
    df["monthly_rent"] = pd.to_numeric(df["monthly_rent"], errors="coerce")

    # 2. Missing + duplicates
    df = df.dropna(subset=["date", "town", "flat_type", "monthly_rent"])
    df = df.drop_duplicates(subset=["id"])

    # 3. Tidy text
    for col in ["town", "block", "street_name", "flat_type"]:
        df[col] = df[col].astype(str).str.strip().str.upper()

    # 4. Time features
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df["months_since_2021"] = (df["year"] - 2021) * 12 + df["month"] - 1

    # 5. Flag extremes within each town + flat type + year (don't delete)
    grp = df.groupby(["town", "flat_type", "year"])["monthly_rent"]
    df["grp_median"] = grp.transform("median")
    df["gap_pct"] = (df["monthly_rent"] - df["grp_median"]) / df["grp_median"] * 100
    q1, q3 = grp.transform(lambda s: s.quantile(0.25)), grp.transform(lambda s: s.quantile(0.75))
    iqr = q3 - q1
    df["is_outlier"] = ((df["monthly_rent"] < q1 - 1.5 * iqr) | (df["monthly_rent"] > q3 + 1.5 * iqr)).astype(int)

    # 6. Save
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    df.to_sql("hdb_clean", con, if_exists="replace", index=False)
    con.close()

    print(f"Rows: {n0} -> {len(df)} (removed {n0 - len(df)})")
    print(f"Outliers flagged: {df['is_outlier'].sum()} ({df['is_outlier'].mean()*100:.1f}%)")
    return df

if __name__ == "__main__":
    clean_rentals()