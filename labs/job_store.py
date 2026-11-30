"""A local baseline for lease fencing. One SQLite database shared by workers."""
import hashlib
import sqlite3
import uuid


def open_store(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY, owner TEXT NOT NULL, request_key TEXT NOT NULL,
        digest TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'queued',
        lease_until REAL, token TEXT, result TEXT,
        UNIQUE(owner, request_key)
    )""")
    return db


def submit(db, owner, request_key, canonical_payload):
    digest = hashlib.sha256(canonical_payload.encode()).hexdigest()
    with db:
        db.execute("""INSERT INTO jobs(owner, request_key, digest)
            VALUES(?, ?, ?) ON CONFLICT(owner, request_key) DO NOTHING""",
            (owner, request_key, digest))
        row = db.execute(
            "SELECT id, digest FROM jobs WHERE owner = ? AND request_key = ?",
            (owner, request_key),
        ).fetchone()
        if row["digest"] != digest:
            raise ValueError("same request key with different payload")
        return row["id"]


def claim(db, now, lease_seconds):
    token = uuid.uuid4().hex
    with db:
        return db.execute("""UPDATE jobs SET status = 'running',
            lease_until = ?, token = ?
            WHERE id = (SELECT id FROM jobs WHERE status = 'queued'
                OR (status = 'running' AND lease_until <= ?)
                ORDER BY id LIMIT 1)
            RETURNING id, token""",
            (now + lease_seconds, token, now)).fetchone()


def finish(db, job_id, token, now, result):
    with db:
        changed = db.execute("""UPDATE jobs SET status = 'succeeded', result = ?,
            token = NULL, lease_until = NULL
            WHERE id = ? AND token = ? AND status = 'running' AND lease_until > ?""",
            (result, job_id, token, now))
        return changed.rowcount == 1
