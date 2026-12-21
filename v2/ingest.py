"""Validated, repeatable ETL. Run from repository root: python -m v2.ingest."""
import argparse
import csv
import json
import re
from datetime import date
from pathlib import Path
from .db import connection, prepare, many

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = {"EV Bus", "Four Wheeler", "Two Wheeler"}
STATES = (
    "Andaman & Nicobar Islands|Andhra Pradesh|Arunachal Pradesh|Assam|Bihar|"
    "Chandigarh|Chhattisgarh|Dadra and Nagar Haveli and Daman and Diu|Delhi|Goa|"
    "Gujarat|Haryana|Himachal Pradesh|Jammu & Kashmir|Jharkhand|Karnataka|Kerala|"
    "Ladakh|Lakshadweep|Madhya Pradesh|Maharashtra|Manipur|Meghalaya|Mizoram|"
    "Nagaland|Odisha|Puducherry|Punjab|Rajasthan|Sikkim|Tamil Nadu|Telangana|"
    "Tripura|Uttar Pradesh|Uttarakhand|West Bengal"
).split("|")

def key(name):
    return " ".join(name.strip().lower().replace("&", "and").split())

ALIASES = {key(s): s for s in STATES}
ALIASES.update({
    key("Andaman & Nicobar"): "Andaman & Nicobar Islands",
    key("Andaman & Nicobar Island"): "Andaman & Nicobar Islands",
    key("UT of DNH and DD"): "Dadra and Nagar Haveli and Daman and Diu",
    key("UT of DNH and D&D"): "Dadra and Nagar Haveli and Daman and Diu",
})

def state_name(value):
    if key(value) not in ALIASES:
        raise ValueError(f"Unknown state/UT: {value!r}. Add a reviewed alias first.")
    return ALIASES[key(value)]

def integer(value, label):
    if not re.fullmatch(r"[0-9]+", value.strip()):
        raise ValueError(f"{label} must be a non-negative integer: {value!r}")
    number = int(value)
    if number > 10**10:
        raise ValueError(f"{label} exceeds supported count")
    return number

def read_csv(path, fields):
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames or not set(fields).issubset(reader.fieldnames):
            raise ValueError(f"{path}: expected fields {fields}")
        for row in reader:
            if any(row.get(field) is None for field in fields):
                raise ValueError(f"{path}:{reader.line_num}: incomplete row")
            try:
                yield row
            except Exception:
                raise

def ingest(registration_file, station_files, cutoff, source, database=None, station_sources=None):
    cutoff = date.fromisoformat(cutoff)
    reg = {}
    for row in read_csv(registration_file, ["State", "Vehicle_Type", "Year", "Registrations"]):
        state = state_name(row["State"])
        category = row["Vehicle_Type"].strip()
        if category not in CATEGORIES:
            raise ValueError(f"Unknown vehicle type: {category}")
        year = integer(row["Year"], "Year")
        if year < 2000 or year > cutoff.year:
            raise ValueError(f"Registration year outside 2000–{cutoff.year}: {year}")
        k = (state, category, year)
        if k in reg:
            raise ValueError(f"Duplicate registration key: {k}")
        reg[k] = integer(row["Registrations"], "Registrations")

    stations = {}
    for path in station_files:
        for row in read_csv(path, ["State", "Charging_Stations", "Reference_Date"]):
            k = (state_name(row["State"]), date.fromisoformat(row["Reference_Date"]).isoformat())
            if k in stations:
                raise ValueError(f"Duplicate station key: {k}")
            stations[k] = integer(row["Charging_Stations"], "Charging_Stations")
    if not reg or not stations:
        raise ValueError("Both registration and station datasets must contain records.")
    years = sorted({k[2] for k in reg})
    dates = sorted({k[1] for k in stations})
    if not any(y < cutoff.year or (y == cutoff.year and cutoff.month == 12 and cutoff.day == 31) for y in years):
        raise ValueError("At least one complete calendar year is required.")
    # Source-specific facts are supplied explicitly; never guess provenance.
    station_sources = station_sources or {}
    meta = {"registration_cutoff": cutoff.isoformat(), "registration_source": source,
            "station_sources": json.dumps({d: station_sources.get(d, "User-supplied CSV; verify provenance") for d in dates})}
    # All validation happens before the transaction, preserving the previous database if validation fails.
    with connection(database) as conn:
        prepare(conn)
        for table in ("registrations", "stations", "metadata"):
            conn.execute(f"DELETE FROM {table}")
        many(conn, "INSERT INTO registrations VALUES (?, ?, ?, ?)", [(*k, v) for k, v in reg.items()])
        many(conn, "INSERT INTO stations VALUES (?, ?, ?)", [(*k, v) for k, v in stations.items()])
        many(conn, "INSERT INTO metadata VALUES (?, ?)", list(meta.items()))
    missing = [(s, y, sorted(CATEGORIES - {k[1] for k in reg if k[0] == s and k[2] == y}))
               for s in STATES for y in years]
    return {"registration_rows": len(reg), "station_rows": len(stations), "years": years,
            "snapshots": dates, "incomplete_state_years": sum(bool(m[2]) for m in missing)}

def seed(database=None):
    return ingest(ROOT / "ev_registrations_clean.csv",
                  [ROOT / "ev_charging_stations_clean.csv", ROOT / "v2/data/charging_stations_2026-07-29.csv"],
                  "2026-03-29", "Lok Sabha Unstarred Q. 6236, answered 2 April 2026 (VAHAN; original repository CSV)",
                  database, {
                    "2026-03-30": "Lok Sabha Unstarred Q. 6236, 2 Apr 2026 (BHEL; original repository CSV)",
                    "2026-07-29": "Ministry of Heavy Industries, Rajya Sabha UQ 2333, 7 Aug 2026 (BHEL): https://www.heavyindustries.gov.in/sites/default/files/2026-08/rsauq_2333.pdf",
                  })

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--registrations", type=Path)
    p.add_argument("--stations", type=Path, action="append", help="Repeat for each snapshot CSV")
    p.add_argument("--cutoff", help="Registration cutoff YYYY-MM-DD")
    p.add_argument("--source", help="Registration source citation")
    p.add_argument("--station-source", action="append", default=[], metavar="DATE=SOURCE")
    args = p.parse_args()
    if args.registrations or args.stations or args.cutoff or args.source:
        if not all([args.registrations, args.stations, args.cutoff, args.source]):
            p.error("Custom refresh requires registrations, stations, cutoff and source.")
        try:
            sources = dict(item.split("=", 1) for item in args.station_source)
        except ValueError:
            p.error("--station-source must be DATE=SOURCE")
        result = ingest(args.registrations, args.stations, args.cutoff, args.source, station_sources=sources)
    else:
        result = seed()
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
