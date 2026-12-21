# EV Intelligence India 2.0

A runnable, state-level EV infrastructure screening application. It extends the original analytics portfolio project into a database-backed web app and REST API. The original CSVs, SQL, notebook and dashboard remain unchanged.

## Quick start (macOS, Linux, Windows)

From the repository root:

```bash
git clone --branch version-2 https://github.com/23bai70310/ev-intelligence-india.git
cd ev-intelligence-india
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r v2/requirements.txt
python -m v2.ingest
python -m uvicorn v2.app:app --reload
```

Windows PowerShell: activate with `.venv\Scripts\Activate.ps1` instead of `source`. Open **http://127.0.0.1:8000**. Interactive API documentation: **http://127.0.0.1:8000/docs**. The app seeds the database automatically if no imported data exists.

## Architecture

```
Government-reported historical CSVs + July 2026 station snapshot
                            |
                Validated Python ingestion
                            |
          SQLite (default) or PostgreSQL (optional)
                            |
              SQL aggregation + Python analytics
                            |
                   FastAPI REST endpoints
                    /                  \
            Browser dashboard       CSV export
```

- `ingest.py`: canonical region names, typed counts, duplicate rejection, provenance, transactional refresh.
- `db.py`: database schema, parameterized queries, connection management.
- `analytics.py`: state comparisons, reporting coverage, scoring, trends and scenario model.
- `app.py`: read-only API, validation, static dashboard and data export.
- `static/index.html`: responsive client using the same API as the export.
- `tests/test_platform.py`: automated regression and API checks.
- `data/charging_stations_2026-07-29.csv`: newly transcribed public government data.

### Data model

| Table | Grain |
|---|---|
| registrations | State/UT × vehicle type × calendar year |
| stations | State/UT × snapshot date |
| metadata | Registration source/cutoff and per-snapshot source |

Primary keys prevent duplicates. Missing category rows are preserved as unknown; a missing region is different from a reported zero. Alias normalization reconciles the Andaman & Nicobar, Jammu & Kashmir and Dadra & Nagar Haveli and Daman & Diu naming mismatches in the original files.

## Source provenance and checks

| Dataset | Reference date | Source |
|---|---|---|
| Selected EV registration categories | 2023–2025, plus 2026 through 29 March | Lok Sabha UQ 6236, answered 2 April 2026, original repository's VAHAN data |
| Installed public charging stations | 30 March 2026 | Same question, original repository CSV (BHEL) |
| Installed EV charging stations | 29 July 2026 | [Ministry of Heavy Industries, Rajya Sabha UQ 2333, answered 7 August 2026](https://www.heavyindustries.gov.in/sites/default/files/2026-08/rsauq_2333.pdf), annexure (BHEL) |

July snapshot: 36 listed states/UTs, 52,718 installed stations, matching the annexure's stated total. March snapshot: 49,909. The nominal difference is 2,809, not proof that exactly that many newly operational stations opened (coverage/reporting can differ). Counts are installed stations, not plugs or operational capacity. The July source is a later snapshot, not verified to be the latest available as of today.

The original registration file has 416 rows and 36 regions. Four regions have missing vehicle category rows in each of the four years: Maharashtra (bus), Tamil Nadu (four-wheeler), Telangana (two-wheeler), Lakshadweep (four-wheeler). Confirm these with the underlying government tables before using their totals for decisions; a parsing omission is possible. The original 2025 total of 1,564,623 covers only reported categories. The app leaves these states unscored; 32 are eligible for the 2025 comparison.

## Decision support, not a deployment recommendation

1. Choose a completed calendar year and a charging snapshot dated on/after year-end. 2026 partial-year registrations are visible in trends, never ranked against full years.
2. Compare reported registrations, installed stations and station inventory changes.
3. The ratio divides **annual new registrations** (two-wheelers, four-wheelers, buses only) by installed stations in the selected snapshot. It does not measure actual charging demand, accumulated EV fleet, charging capacity, utilization or accessibility.
4. Screen eligible regions: **score = 0.7 × ratio percentile + 0.3 × prior-year growth percentile**. Mid-rank percentiles are computed among eligible regions at the selected baseline/snapshot. Eligibility requires all three categories in the baseline and previous year, positive prior registrations and a positive station count. Zero-station regions or incomplete inputs remain visible but unscored. Weights are an illustrative design decision, not validated industry benchmarks.
5. Select a region and change the annual growth assumption, target annual registrations/station and horizon. The calculator projects the baseline annual registration flow using compound growth and calculates the implied station inventory. It holds the chosen snapshot's inventory fixed, rounds up and reports nonnegative additional stations under assumptions. The target has no official significance; it is a user input. This is a scenario (not an ML prediction). Only three full calendar years are available, too few for a credible train/test forecast.
6. Export CSV and use the results as a shortlist for further research, not as an instruction to install or invest. More granular traffic, operational station/connector, location, land, grid, utilisation, vehicle stock, and financial data are needed.

The regional tile map is **schematic** rather than a surveyed geographic boundary map. No external map service or API key is required.

## Refresh with new real data

Retrieve authorized CSV exports or transcribe and verify official annexures from the [VAHAN analytics portal](https://analytics.parivahan.gov.in/analytics/vahanpublicreport), [EV Yatra](https://evyatra.beeindia.gov.in/) or parliamentary answers. Use the same column formats as the checked-in CSVs. Record the true cutoff and sources. The following command refreshes the database atomically; include *all* station snapshots you intend to retain.

```bash
python -m v2.ingest \
  --registrations ev_registrations_clean.csv \
  --stations ev_charging_stations_clean.csv \
  --stations v2/data/charging_stations_2026-07-29.csv \
  --cutoff 2026-03-29 \
  --source "Lok Sabha UQ 6236, 2 Apr 2026" \
  --station-source "2026-03-30=Lok Sabha UQ 6236, BHEL" \
  --station-source "2026-07-29=Rajya Sabha UQ 2333, BHEL"
```

Update file paths and dates for new snapshots. Validation rejects malformed counts, dates, unknown regions and duplicate keys before replacing tables; do not use scraped, unverified data. Source download is manual rather than an unreliable automated scrape. CI runs validation of the checked-in data when the repository changes.

## Backend and deployment

API endpoints: `/health`, `/api/metadata`, `/api/overview?year=2025&snapshot=2026-07-29`, `/api/trend?state=Chandigarh`, `/api/scenario?state=Chandigarh&year=2025&snapshot=2026-07-29&growth=15&target=30&horizon=2`, `/api/export`. Use `/docs` for parameters and interactive requests.

SQLite needs no setup; persisted database: `v2/runtime/ev.sqlite` (ignored by Git). Set `EV_DB_PATH` for a persistent writable location. PostgreSQL is supported by setting `EV_DATABASE_URL` to a valid private PostgreSQL connection string and running the ingestion command. Never commit a password or other secret. The SQLite path was tested; PostgreSQL requires a separate integration test against a real server.

Docker build from the root:

```bash
docker build -f v2/Dockerfile -t ev-intelligence-v2 .
docker run --rm -p 8000:8000 ev-intelligence-v2
```

For a production/pilot hosting service, deploy the Dockerfile, configure persistent storage or a managed database, and use HTTPS. The application exposes only read-only public data; refresh is a trusted operator CLI operation. A live public deployment, operational security review, production monitoring and PostgreSQL integration testing are not included yet.

## Verification

```bash
python -m pip install -r v2/requirements-dev.txt
python -m unittest discover -s v2/tests -v
```

The tests cover snapshot reconciliation, incomplete categories, partial year handling, scoring bounds, a worked scenario, duplicate/negative/unknown inputs, transaction safety and API/export behavior.

## Pilot validation plan

Before claiming a business impact, show the tool to a charging network analyst, EV researcher or university sustainability team. Ask them to:
- compare two states and two snapshots;
- inspect why incomplete records are unscored;
- choose assumptions and export a scenario;
- identify missing metrics and rate the clarity of the warnings;
- tell you whether this helps prioritize their next research task.

Record permission, their role (without exposing private contact data), feedback and changes you make. No real user adoption or business outcomes have been verified.

## Interview walkthrough

- **Problem:** Existing dashboard was static; build a repeatable tool that exposes data quality, comparative charts and configurable scenarios.
- **Challenge:** Mismatched names silently excluded three stations rows; missing vehicle categories could distort comparisons. Canonical aliases, coverage indicators and eligibility rules remediate these issues.
- **Engineering:** Data contracts, transactional full refreshes, parameterized SQL, split analytics/API layers, reusable browser UI, tests and deployable container.
- **Honest limitation:** Installed station counts and annual registrations are proxies. This is a decision-support prototype, not a validated recommendation engine.
- **Practice:** Run the app, change a snapshot, trace `/api/overview` through SQL and score code, and implement one small feature yourself. Be transparent about AI-assisted development, and do not claim to have manually authored or deployed features you have not actually implemented or tested.
