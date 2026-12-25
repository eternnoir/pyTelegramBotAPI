"""Durable monthly report jobs for one private SQLite file and a single worker."""

# Adapted from the SQLite worker in Primitive Systems examples.
# https://github.com/primitivesystemsdev/examples/blob/7183c30d83da5d939ce6de9b455eb94d3c4bff9a/python/first_worker/app_jobs/jobs.py
# Copyright (c) 2026 Agentic Commerce Inc. MIT License: see LICENSE.jobs.

import json
import sqlite3
from contextlib import closing
from pathlib import Path

# Synthetic invoice line amounts in cents.
INVOICE_LINES = {"2026-04": [50, 75], "2026-05": [125, 250, 500]}


def check_owner(owner):
    if type(owner) is not int or not 0 < owner < 2**63:
        raise ValueError("Expected a positive signed 64-bit integer owner.")


def summarize(lines):
    """Stand in for expensive work; keep any replacement pure."""
    return {"count": len(lines), "total_cents": sum(lines)}


class Jobs:
    def __init__(self, path):
        self.path = Path(path)
        if not self.path.is_absolute():
            raise ValueError("Use the same absolute path for the bot and worker.")

    def connect(self, mode="rw"):
        # mode=rw never creates a missing file, but can recover an interrupted write.
        uri = self.path.as_uri() + "?mode=" + mode
        return closing(sqlite3.connect(uri, uri=True))

    def init(self):
        self.path.touch(mode=0o600, exist_ok=False)
        with self.connect() as db, db:
            db.execute("""
                CREATE TABLE jobs (
                    id INTEGER PRIMARY KEY, owner INTEGER NOT NULL, month TEXT NOT NULL,
                    payload TEXT NOT NULL, result TEXT, UNIQUE(owner, month)
                )
            """)

    def submit(self, owner, month):
        """Commit the first request and its input snapshot, then return the receipt."""
        check_owner(owner)
        payload = json.dumps(INVOICE_LINES.get(month, []))
        with self.connect() as db, db:
            db.execute("""
                INSERT INTO jobs (owner, month, payload) VALUES (?, ?, ?)
                ON CONFLICT(owner, month) DO NOTHING
            """, (owner, month, payload))
        return self.read(owner, month)

    def read(self, owner, month):
        check_owner(owner)
        with self.connect("ro") as db:
            row = db.execute(
                "SELECT result FROM jobs WHERE owner=? AND month=?", (owner, month)
            ).fetchone()
        if row is None:
            return None
        if row[0] is None:
            return {"state": "pending"}
        return {"state": "succeeded", "result": json.loads(row[0])}

    def work_one(self):
        """Process the oldest pending job; return False only when idle."""
        with self.connect() as db:
            job = db.execute(
                "SELECT id, payload FROM jobs WHERE result IS NULL ORDER BY id LIMIT 1"
            ).fetchone()
        if job is None:
            return False

        job_id, payload = job
        result = json.dumps(summarize(json.loads(payload)))  # No database lock held.
        with self.connect() as db, db:
            saved = db.execute(
                "UPDATE jobs SET result=? WHERE id=? AND payload=? AND result IS NULL",
                (result, job_id, payload),
            )
            if saved.rowcount != 1:
                raise RuntimeError("Queue changed during work. Check the saved report.")
        return True
