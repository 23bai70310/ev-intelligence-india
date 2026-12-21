"""Read-only HTTP API and responsive browser dashboard."""
from contextlib import asynccontextmanager
from pathlib import Path
import csv
import io
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from . import analytics
from .db import connection, prepare
from .ingest import seed

STATIC = Path(__file__).resolve().parent / "static"

@asynccontextmanager
async def lifespan(app):
    with connection() as conn:
        prepare(conn)
        initialized = conn.execute("SELECT COUNT(*) FROM metadata").fetchone()[0] > 0
    if not initialized:
        seed()
    yield

app = FastAPI(title="EV Intelligence India", version="2.0.0", lifespan=lifespan,
              description="State-level screening with historical registrations and charging snapshots.")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC / "index.html")

@app.get("/health")
def health():
    return {"status": "ok"}

def checked(func, *args):
    try:
        return func(*args)
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc

@app.get("/api/metadata")
def get_meta():
    return analytics.get_metadata()

@app.get("/api/overview")
def overview(year: int | None = None, snapshot: str | None = None):
    return checked(analytics.overview, year, snapshot)

@app.get("/api/trend")
def trend(state: str | None = None):
    return checked(analytics.trend, state)

@app.get("/api/scenario")
def scenario(state: str, year: int, snapshot: str, target: float = Query(30, ge=1, le=10000),
             growth: float = Query(15, ge=-90, le=150), horizon: int = Query(2, ge=1, le=5)):
    return checked(analytics.scenario, state, year, snapshot, target, growth, horizon)

@app.get("/api/export")
def export(year: int | None = None, snapshot: str | None = None):
    result = checked(analytics.overview, year, snapshot)
    out = io.StringIO()
    fields = ["state","registrations","categories","stations","station_change","ratio","growth_pct","score","status"]
    writer = csv.DictWriter(out, fieldnames=fields + ["registration_year","station_snapshot"])
    writer.writeheader()
    for r in result["rows"]:
        writer.writerow({**r, "registration_year": result["year"], "station_snapshot": result["snapshot"]})
    return StreamingResponse(iter([out.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="ev-screening-{result["year"]}-{result["snapshot"]}.csv"'})
