"""Database access with zero-configuration SQLite and optional PostgreSQL."""
import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parent
SCHEMA = [
    """CREATE TABLE IF NOT EXISTS registrations (
        state TEXT NOT NULL, vehicle_type TEXT NOT NULL, year INTEGER NOT NULL,
        registrations BIGINT NOT NULL CHECK (registrations >= 0),
        PRIMARY KEY (state, vehicle_type, year))""",
    """CREATE TABLE IF NOT EXISTS stations (
        state TEXT NOT NULL, snapshot TEXT NOT NULL,
        stations BIGINT NOT NULL CHECK (stations >= 0),
        PRIMARY KEY (state, snapshot))""",
    """CREATE TABLE IF NOT EXISTS metadata (
        key TEXT PRIMARY KEY, value TEXT NOT NULL)""",
]

@contextmanager
def connection(database=None):
    """Use a transaction, roll back errors, and close connections."""
    url = database or os.environ.get("EV_DATABASE_URL")
    if url and url.startswith(("postgresql://", "postgres://")):
        import psycopg
        conn = psycopg.connect(url)
    else:
        path = Path(url or os.environ.get("EV_DB_PATH", ROOT / "runtime" / "ev.sqlite"))
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, timeout=20)
    try:
        with conn:
            yield conn
    finally:
        conn.close()

def prepare(conn):
    for statement in SCHEMA:
        conn.execute(statement)

def execute(conn, sql, parameters=()):
    # SQLite and PostgreSQL have different positional placeholder formats.
    if not isinstance(conn, sqlite3.Connection):
        sql = sql.replace("?", "%s")
    return conn.execute(sql, parameters)

def many(conn, sql, rows):
    if not isinstance(conn, sqlite3.Connection):
        with conn.cursor() as cur:
            cur.executemany(sql.replace("?", "%s"), rows)
    else:
        conn.executemany(sql, rows)

def records(cur):
    keys = [item[0] for item in cur.description]
    return [dict(zip(keys, row)) for row in cur.fetchall()]
