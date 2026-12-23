"""Vercel entrypoint. The original local/server entrypoint is v2.app:app."""
import os
import tempfile
from pathlib import Path

# Vercel's deployed code is read-only. Seed a fresh SQLite database in
# writable temporary storage for each running function instance instead.
# Respect an explicitly configured external database or SQLite path.
if not os.environ.get("EV_DATABASE_URL") and not os.environ.get("EV_DB_PATH"):
    _runtime = tempfile.TemporaryDirectory(prefix="ev-intelligence-", dir="/tmp")
    os.environ["EV_DB_PATH"] = str(Path(_runtime.name) / "ev.sqlite")

from v2.app import app as app
