# EV Intelligence – India's EV Adoption & Charging Infrastructure Analysis

## Version 2 — Infrastructure planning application

This development branch adds a runnable decision-support application with a validated ingestion pipeline, SQLite/PostgreSQL support, FastAPI, an interactive dashboard, historical charging snapshots, screening scores, configurable scenarios, CSV export, tests and Docker packaging. See [Version 2 setup, methodology and limitations](v2/README.md). The original analysis below is retained unchanged.

## Project Overview

EV Intelligence is a data analytics project that explores electric vehicle (EV) adoption across Indian states and union territories and examines the availability of public EV charging infrastructure.

The project uses government data to identify registration trends, compare vehicle categories, analyse state-wise adoption, and examine the relationship between EV registrations and charging infrastructure.

## Objectives

- Analyse EV registration trends across different years.
- Compare electric two-wheelers, four-wheelers, and buses.
- Identify states with the highest EV registrations.
- Examine the distribution of public charging stations.
- Calculate EV registrations per public charging station as an infrastructure comparison proxy.
- Build an interactive dashboard to communicate findings.

## Tools & Technologies

- Python
- Pandas
- Matplotlib
- SQL
- SQLite
- Google Colab
- Looker Studio
- Google Sheets

## Project Workflow

1. **Data Collection:** Used official government-reported EV registration and public charging station data.
2. **Data Cleaning:** Processed and cleaned datasets using Python and Pandas.
3. **Exploratory Data Analysis:** Examined yearly trends, vehicle categories, and state-wise registrations.
4. **SQL Analysis:** Used aggregation, filtering, grouping, CASE statements, subqueries, CTEs, and window functions.
5. **Infrastructure Analysis:** Combined registration and charging station data to compare infrastructure availability across states.
6. **Dashboard Development:** Created an interactive Looker Studio dashboard.

## Dashboard

**View the interactive dashboard:** [https://datastudio.google.com/reporting/c43c9fcc-091a-467c-a286-2030753066c9]

## Repository Structure

- `EV_Intelligence_Advanced_Queries.sql` – SQL analysis queries.
- `ev_registrations_clean.csv` – Cleaned EV registration data.
- `ev_charging_stations_clean.csv` – Cleaned charging station data.
- `state_summary.csv` – State-wise registration summary.
- `vehicle_summary_2025.csv` – Vehicle category summary for 2025.
- `infrastructure_summary.csv` – State-wise infrastructure comparison.
- `*.ipynb` – Python analysis notebook.

## Key Analysis Areas

- Year-wise EV registration trends.
- Vehicle category comparison.
- Top EV-adopting states.
- State-wise public charging station distribution.
- EV registrations per charging station.

## Important Data Limitations

- **Partial-year data:** 2026 EV registrations cover data only up to 29 March 2026 and should not be compared directly with complete calendar years.
- **Infrastructure proxy:** EV registrations per charging station is a rough comparison metric, not a direct measure of charging demand, station utilisation, or charging capacity.
- **Missing data:** Lakshadweep is absent from the four-wheeler registration dataset. Missing data should not be interpreted as zero registrations.

## Data Source

Government-reported information from the Ministry of Road Transport and Highways / Ministry of Heavy Industries, based on the Lok Sabha Unstarred Question No. 6236, dated 2 April 2026.

## Author

**Aryan Kohli**

GitHub: https://github.com/23bai70310
