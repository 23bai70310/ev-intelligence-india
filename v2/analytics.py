"""SQL aggregation and transparent screening/scenario calculations."""
import json
import math
from datetime import date
from .db import connection, execute, records
from .ingest import CATEGORIES, STATES

def metadata(conn):
    values = dict(conn.execute("SELECT key, value FROM metadata").fetchall())
    cutoff = date.fromisoformat(values["registration_cutoff"])
    years = [r[0] for r in conn.execute("SELECT DISTINCT year FROM registrations ORDER BY year").fetchall()]
    dates = [r[0] for r in conn.execute("SELECT DISTINCT snapshot FROM stations ORDER BY snapshot").fetchall()]
    complete = [y for y in years if y < cutoff.year or (cutoff.month == 12 and cutoff.day == 31)]
    return {"registration_cutoff": cutoff.isoformat(), "registration_source": values["registration_source"],
            "station_sources": json.loads(values["station_sources"]), "years": years,
            "complete_years": complete, "snapshots": dates}

def get_metadata(database=None):
    with connection(database) as conn:
        return metadata(conn)

def percentile(value, values):
    # Mid-rank percentile, tied values receive the same score. 0–100 scale.
    return 100 * (sum(v < value for v in values) + 0.5 * sum(v == value for v in values)) / len(values)

def overview(year=None, snapshot=None, database=None):
    with connection(database) as conn:
        meta = metadata(conn)
        year = year if year is not None else max(meta["complete_years"])
        snapshot = snapshot or meta["snapshots"][-1]
        if year not in meta["complete_years"]:
            raise ValueError("Choose a complete calendar year for the screening comparison.")
        if snapshot not in meta["snapshots"]:
            raise ValueError("Unknown charging snapshot")
        # Do not use a station inventory predating the registration baseline's year-end.
        if snapshot < f"{year}-12-31":
            raise ValueError("Station snapshot must be on or after the selected year's end.")
        annual = records(execute(conn, """SELECT state, year, SUM(registrations) AS registrations,
                     COUNT(DISTINCT vehicle_type) AS categories FROM registrations
                     WHERE year IN (?, ?) GROUP BY state, year""", (year, year-1)))
        station_rows = records(execute(conn, """SELECT state, stations FROM stations WHERE snapshot = ?""", (snapshot,)))
        prev_dates = [d for d in meta["snapshots"] if d < snapshot]
        previous = prev_dates[-1] if prev_dates else None
        prior_stations = records(execute(conn, "SELECT state, stations FROM stations WHERE snapshot = ?", (previous,))) if previous else []
    grouped = {(r["state"], r["year"]): r for r in annual}
    station_counts = {r["state"]: int(r["stations"]) for r in station_rows}
    prior = {r["state"]: int(r["stations"]) for r in prior_stations}
    rows = []
    for s in STATES:
        now, before = grouped.get((s, year)), grouped.get((s, year-1))
        count = int(now["registrations"]) if now else None
        categories = int(now["categories"]) if now else 0
        stations = station_counts.get(s)
        # Missing source categories are unknown, not zero. Do not score these regions.
        complete = categories == len(CATEGORIES)
        ratio = count / stations if complete and stations and count is not None else None
        growth = None
        if complete and before and before["categories"] == len(CATEGORIES) and before["registrations"] > 0:
            growth = 100 * (count / int(before["registrations"]) - 1)
        rows.append({"state": s, "registrations": count, "categories": categories, "stations": stations,
                     "station_change": stations-prior[s] if stations is not None and s in prior else None,
                     "ratio": ratio, "growth_pct": growth, "score": None,
                     "status": ("Incomplete registration coverage" if not complete else
                                "Missing station count" if stations is None else
                                "Zero stations; ratio undefined" if stations == 0 else
                                "Prior-year growth unavailable" if growth is None else "Comparable")})
    eligible = [r for r in rows if r["ratio"] is not None and r["growth_pct"] is not None]
    for r in eligible:
        r["score"] = round(0.7 * percentile(r["ratio"], [x["ratio"] for x in eligible])
                         + 0.3 * percentile(r["growth_pct"], [x["growth_pct"] for x in eligible]), 1)
    rows.sort(key=lambda r: (r["score"] is None, -(r["score"] or 0), r["state"]))
    return {"year": year, "snapshot": snapshot, "previous_snapshot": previous, "rows": rows,
            "summary": {"reported_registrations": sum(r["registrations"] or 0 for r in rows),
                        "stations": sum(station_counts.values()), "station_regions": len(station_counts),
                        "station_change": sum(station_counts.values())-sum(prior.values()) if previous and set(station_counts)==set(prior) else None,
                        "comparable_regions": len(eligible), "total_regions": len(rows)},
            "metadata": meta}

def trend(state=None, database=None):
    if state is not None and state not in STATES:
        raise ValueError("Unknown state")
    with connection(database) as conn:
        meta = metadata(conn)
        query = "SELECT year, vehicle_type, SUM(registrations) AS registrations, COUNT(*) AS region_count FROM registrations"
        values = ()
        if state:
            query += " WHERE state = ?"
            values = (state,)
        query += " GROUP BY year, vehicle_type ORDER BY year, vehicle_type"
        rows = records(execute(conn, query, values))
    result = []
    for y in meta["years"]:
        groups = [r for r in rows if r["year"] == y]
        by_type = {r["vehicle_type"]: int(r["registrations"]) for r in groups}
        coverage = {r["vehicle_type"]: r["region_count"] for r in groups}
        expected = 1 if state else len(STATES)
        result.append({"year": y, "partial_year": y not in meta["complete_years"],
                       "reported_registrations": sum(by_type.values()) if groups else None,
                       "vehicles": by_type, "coverage_complete": all(coverage.get(c,0)==expected for c in CATEGORIES)})
    return {"state": state, "years": result, "registration_cutoff": meta["registration_cutoff"]}

def scenario(state, year, snapshot, target, annual_growth, horizon, database=None):
    """Annual registration flow scenario, NOT total EV fleet or actual charging demand."""
    if not (math.isfinite(target) and 1 <= target <= 10000):
        raise ValueError("Target must be 1–10,000 annual registrations per station.")
    if not (math.isfinite(annual_growth) and -90 <= annual_growth <= 150):
        raise ValueError("Annual growth assumption must be between -90% and 150%.")
    if not 1 <= horizon <= 5:
        raise ValueError("Horizon must be 1–5 years.")
    if f"{year + horizon}-12-31" < snapshot:
        raise ValueError("Projection year must not precede the station snapshot year.")
    result = overview(year, snapshot, database)
    row = next((r for r in result["rows"] if r["state"] == state), None)
    if not row or row["categories"] != len(CATEGORIES) or row["stations"] is None:
        raise ValueError("Scenario requires a region with complete category coverage and known station inventory.")
    projected = math.ceil(row["registrations"] * (1 + annual_growth / 100) ** horizon)
    implied = math.ceil(projected / target)
    return {"state": state, "baseline_year": year, "projection_year": year+horizon, "station_snapshot": snapshot,
            "baseline_registrations": row["registrations"], "existing_stations": row["stations"],
            "annual_growth_pct": annual_growth, "target_registrations_per_station": target,
            "projected_annual_registrations": projected, "implied_stations": implied,
            "additional_stations_under_assumptions": max(0, implied - row["stations"]),
            "method": "Illustrative compound-growth scenario; holds station inventory fixed; not a statistical forecast or site recommendation."}
