# Deploy EV Intelligence India 2.0 on Vercel

This branch adapts the existing FastAPI dashboard for Vercel's serverless
Python runtime. Import the repository, select this branch for deployment,
and use the **FastAPI** framework preset with the repository root as the
root directory. Keep the Hobby plan for non-commercial portfolio use.
No custom install or build command is needed.

- `main.py` exposes the existing FastAPI application and configures a
  writable temporary SQLite database if no database environment variable
  is supplied.
- The existing lifespan handler validates and loads the bundled CSVs when
  a new function instance starts. The data is historical, not a live feed.
- `requirements.txt` lists Python dependencies at the project root.
- `vercel.json` includes the source CSVs and dashboard assets in the
  function bundle.

Temporary SQLite files are not durable across instances or deployments.
For this read-only demonstration the app recreates the database automatically
from the bundled snapshots. To refresh them, update and redeploy the source
data. For persistent updates, configure an external PostgreSQL database
through the server-side `EV_DATABASE_URL` environment variable.

After deployment, verify `/`, `/health`, `/docs`, and `/api/overview`.
The dashboard's 2026 registration data is partial-year and infrastructure
metrics are screening proxies, not live charging demand.

Local original server: `uvicorn v2.app:app --port 8000`.
Local Vercel-style server: `uvicorn main:app --port 8000`.
Test: `python -m unittest discover -s v2/tests -v`.
