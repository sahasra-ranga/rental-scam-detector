import sqlite3
from src import config

def save_rentals(rows):
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.DB_PATH)
    con.execute("""CREATE TABLE IF NOT EXISTS hdb_rentals (
        id INTEGER PRIMARY KEY,
        rent_approval_date TEXT, town TEXT, block TEXT,
        street_name TEXT, flat_type TEXT, monthly_rent INTEGER)""")
    con.executemany(
        "INSERT OR REPLACE INTO hdb_rentals VALUES (?,?,?,?,?,?,?)",
        [(r["_id"], r["rent_approval_date"], r["town"], r["block"],
          r["street_name"], r["flat_type"], int(r["monthly_rent"])) for r in rows])
    con.commit()
    con.close()