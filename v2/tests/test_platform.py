"""Run with python -m unittest discover -s v2/tests -v"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from v2.ingest import seed, ingest, ROOT
from v2.analytics import overview, trend, scenario
from fastapi.testclient import TestClient
from v2.app import app

class PlatformTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "test.sqlite")
        self.addCleanup(self.tmp.cleanup)
        self.result = seed(self.db)

    def test_reconciled_snapshots(self):
        a, b = overview(2025,"2026-03-30",self.db), overview(2025,"2026-07-29",self.db)
        self.assertEqual(a["summary"]["stations"],49909)
        self.assertEqual(b["summary"]["stations"],52718)
        self.assertEqual(b["summary"]["station_change"],2809)
        self.assertEqual(len(b["rows"]),36)
        self.assertEqual(b["summary"]["reported_registrations"],1564623)
        self.assertEqual(b["summary"]["comparable_regions"],32)
        self.assertTrue(all(r["stations"] is not None for r in b["rows"]))

    def test_missing_categories_not_zero(self):
        rows={r["state"]:r for r in overview(database=self.db)["rows"]}
        for state in ("Maharashtra","Lakshadweep","Tamil Nadu","Telangana"):
            self.assertEqual(rows[state]["categories"],2)
            self.assertIsNone(rows[state]["ratio"])
            self.assertIsNone(rows[state]["score"])
        self.assertAlmostEqual(rows["Chandigarh"]["ratio"],4839/76)
        self.assertTrue(all(0 <= r["score"] <= 100 for r in rows.values() if r["score"] is not None))

    def test_partial_year_rejected_but_visible(self):
        with self.assertRaises(ValueError):
            overview(2026,database=self.db)
        self.assertTrue(trend(database=self.db)["years"][-1]["partial_year"])
        self.assertFalse(trend("Maharashtra",self.db)["years"][0]["coverage_complete"])

    def test_scenario(self):
        r=scenario("Chandigarh",2025,"2026-07-29",30,15,2,self.db)
        self.assertEqual(r["projected_annual_registrations"],6400)
        self.assertEqual(r["implied_stations"],214)
        self.assertEqual(r["additional_stations_under_assumptions"],138)
        with self.assertRaises(ValueError):
            scenario("Maharashtra",2025,"2026-07-29",30,15,2,self.db)
        with self.assertRaises(ValueError):
            scenario("Chandigarh",2023,"2026-07-29",30,15,1,self.db)

    def test_ingest_repeated_and_rejects_duplicates(self):
        seed(self.db)
        self.assertEqual(overview(database=self.db)["summary"]["stations"],52718)
        f=Path(self.tmp.name)/"bad.csv"
        f.write_text("State,Charging_Stations,Reference_Date\nDelhi,1,2026-03-30\nDelhi,2,2026-03-30\n")
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            ingest(ROOT/"ev_registrations_clean.csv",[f],"2026-03-29","test",self.db)
        self.assertEqual(overview(database=self.db)["summary"]["stations"],52718)

    def test_validation_alias_negative_unknown(self):
        c=Path(self.tmp.name)/"bad.csv"
        for state,value in [("Delhi","-1"),("Not a state","1")]:
            c.write_text(f"State,Charging_Stations,Reference_Date\n{state},{value},2026-03-30\n")
            with self.assertRaises(ValueError):
                ingest(ROOT/"ev_registrations_clean.csv",[c],"2026-03-29","test",self.db)

    def test_api_and_dashboard(self):
        with patch.dict(os.environ, {"EV_DB_PATH":self.db,"EV_DATABASE_URL":""}):
            with TestClient(app) as client:
                self.assertEqual(client.get("/").status_code,200)
                self.assertIn("EV Intelligence India",client.get("/").text)
                self.assertEqual(client.get("/health").json()["status"],"ok")
                self.assertEqual(client.get("/api/metadata").json()["complete_years"],[2023,2024,2025])
                self.assertEqual(client.get("/api/overview?year=2026").status_code,422)
                self.assertEqual(client.get("/api/overview").json()["summary"]["stations"],52718)
                self.assertEqual(client.get("/api/trend?state=notreal").status_code,422)
                self.assertIn("registration_year,station_snapshot",client.get("/api/export").text)
                r=client.get("/api/scenario",params={"state":"Chandigarh","year":2025,"snapshot":"2026-07-29"})
                self.assertEqual(r.json()["additional_stations_under_assumptions"],138)
                self.assertEqual(client.get("/api/scenario",params={"state":"Chandigarh","year":2025,"snapshot":"2026-07-29","target":0}).status_code,422)
