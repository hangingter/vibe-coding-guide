"""SQLite reference implementation. All balance changes append a ledger entry."""
import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    owner TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK(available >= 0)
);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL REFERENCES accounts(owner),
    request_key TEXT NOT NULL,
    digest TEXT NOT NULL,
    payload TEXT NOT NULL,
    reserved INTEGER NOT NULL CHECK(reserved > 0),
    status TEXT NOT NULL CHECK(status IN
        ('queued', 'running', 'succeeded', 'failed', 'review')),
    attempt INTEGER NOT NULL DEFAULT 0 CHECK(attempt >= 0),
    lease_token TEXT,
    lease_until REAL,
    result TEXT,
    error TEXT,
    created REAL NOT NULL,
    UNIQUE(owner, request_key)
);
CREATE INDEX IF NOT EXISTS ready_jobs ON jobs(status, created);
CREATE TABLE IF NOT EXISTS ledger (
    id INTEGER PRIMARY KEY,
    owner TEXT NOT NULL REFERENCES accounts(owner),
    job_id TEXT REFERENCES jobs(id),
    event TEXT NOT NULL,
    delta INTEGER NOT NULL,
    UNIQUE(job_id, event)
);
CREATE TABLE IF NOT EXISTS provider_calls (
    logical_key TEXT PRIMARY KEY,
    created REAL NOT NULL,
    result TEXT,
    outcome TEXT NOT NULL
);
"""


class Conflict(Exception):
    pass


class InsufficientCredits(Exception):
    pass


@contextmanager
def open_store(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=5)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        yield db
    finally:
        db.close()


@contextmanager
def atomic(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def initialize(path, initial_units=20):
    with open_store(path) as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript(SCHEMA)
        with atomic(db):
            for owner in ("studio-a", "studio-b"):
                inserted = db.execute("INSERT OR IGNORE INTO accounts VALUES(?, ?)",
                                      (owner, initial_units)).rowcount
                if inserted:
                    db.execute("INSERT INTO ledger(owner, event, delta) VALUES(?, 'seed', ?)",
                               (owner, initial_units))


def account(db, owner):
    return db.execute("SELECT available FROM accounts WHERE owner = ?", (owner,)).fetchone()[0]


def submit(db, owner, key, payload, now):
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    price = payload["duration_seconds"] // 2 + 1
    with atomic(db):
        existing = db.execute("SELECT id, digest, status FROM jobs WHERE owner=? AND request_key=?",
                              (owner, key)).fetchone()
        if existing:
            if existing["digest"] != digest:
                raise Conflict
            return existing["id"], existing["status"], True

        debited = db.execute("UPDATE accounts SET available=available-? WHERE owner=? AND available>=?",
                             (price, owner, price)).rowcount
        if not debited:
            raise InsufficientCredits
        job_id = uuid.uuid4().hex
        db.execute("""INSERT INTO jobs(id, owner, request_key, digest, payload, reserved, status, created)
                      VALUES(?, ?, ?, ?, ?, ?, 'queued', ?)""",
                   (job_id, owner, key, digest, canonical, price, now))
        db.execute("INSERT INTO ledger(owner, job_id, event, delta) VALUES(?, ?, 'reserve', ?)",
                   (owner, job_id, -price))
        return job_id, "queued", False


def get_job(db, owner, job_id):
    row = db.execute("""SELECT id, status, attempt, reserved, result, error
                        FROM jobs WHERE owner = ? AND id = ?""",
                     (owner, job_id)).fetchone()
    return dict(row) if row else None


def claim(db, now, lease_seconds):
    with atomic(db):
        return db.execute("""UPDATE jobs SET status='running', attempt=attempt+1,
                             lease_token=?, lease_until=?
                             WHERE id=(SELECT id FROM jobs WHERE status='queued'
                                 OR (status='running' AND lease_until<=?)
                                 ORDER BY created, id LIMIT 1)
                             RETURNING id, payload, lease_token, attempt""",
                          (uuid.uuid4().hex, now + lease_seconds, now)).fetchone()


def finish(db, job_id, token, now, status, *, result=None, error=None):
    if status not in {"succeeded", "failed", "review"}:
        raise ValueError("invalid terminal status")
    with atomic(db):
        row = db.execute("""UPDATE jobs SET status=?, result=?, error=?,
                             lease_token=NULL, lease_until=NULL
                             WHERE id=? AND status='running' AND lease_token=? AND lease_until>?
                             RETURNING owner, reserved""", (status, result, error, job_id, token, now)).fetchone()
        if not row:
            return False
        owner, reserved = row["owner"], row["reserved"]
        if status == "failed":
            db.execute("UPDATE accounts SET available=available+? WHERE owner=?", (reserved, owner))
            db.execute("INSERT INTO ledger(owner, job_id, event, delta) VALUES(?, ?, 'release', ?)",
                       (owner, job_id, reserved))
        elif status == "succeeded":
            db.execute("INSERT INTO ledger(owner, job_id, event, delta) VALUES(?, ?, 'capture', 0)",
                       (owner, job_id))
        return True


def provider_operation(db, job_id, now, outcome):
    """The simulator controls both sides and can model an idempotent vendor."""
    with atomic(db):
        db.execute("""INSERT OR IGNORE INTO provider_calls(logical_key, created, result, outcome)
                      VALUES(?, ?, ?, ?)""",
                   (job_id, now, "preview.mp4" if outcome == "succeeded" else None, outcome))
        return db.execute("SELECT result, outcome FROM provider_calls WHERE logical_key=?",
                          (job_id,)).fetchone()
