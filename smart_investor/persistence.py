"""Optional run history in SQLite (standard library, no server needed).

Mirrors the `risk_assessment` table in schema.sql (PostgreSQL version). Stores scores and
the profile only: no names, contact details or ID numbers. Sessions are random UUIDs.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path

import pandas as pd

from .config import METHODOLOGY_VERSION
from .risk_engine import RiskResult

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "runs.db"

DDL = """
CREATE TABLE IF NOT EXISTS risk_assessment (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    anon_session_id TEXT NOT NULL,
    capacity        REAL, tolerance REAL, required REAL, bearable REAL,
    profile         TEXT NOT NULL,
    required_return REAL,
    equity_weight   REAL,
    warnings        TEXT
);
"""


DDL_V11 = """
CREATE TABLE IF NOT EXISTS investor_profile (
    anon_session_id TEXT PRIMARY KEY,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    consent_at      TEXT,
    consent_text    TEXT,
    methodology_version TEXT
);
CREATE TABLE IF NOT EXISTS audit_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    anon_session_id TEXT,
    event           TEXT NOT NULL,
    detail          TEXT
);
CREATE TABLE IF NOT EXISTS saved_report (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    anon_session_id TEXT NOT NULL,
    title           TEXT,
    methodology_version TEXT,
    markdown        TEXT NOT NULL
);
"""
_NEW_COLS = {"methodology_version": "TEXT", "investor_ref": "TEXT", "review_by": "TEXT"}


def _migrate(conn: sqlite3.Connection) -> None:
    have = {r[1] for r in conn.execute("PRAGMA table_info(risk_assessment)")}
    for col, typ in _NEW_COLS.items():
        if col not in have:
            conn.execute(f"ALTER TABLE risk_assessment ADD COLUMN {col} {typ}")


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path else DEFAULT_DB
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.execute(DDL)
    conn.executescript(DDL_V11)
    _migrate(conn)
    return conn


def new_session_id() -> str:
    return str(uuid.uuid4())


def save_run(conn: sqlite3.Connection, session_id: str, risk: RiskResult, equity_weight: float,
             investor_ref: str = "", review_months: int = 12) -> int:
    cur = conn.execute(
        "INSERT INTO risk_assessment (anon_session_id, capacity, tolerance, required, bearable, profile, "
        "required_return, equity_weight, warnings, methodology_version, investor_ref, review_by) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?, date('now', ?))",
        (session_id, risk.capacity, risk.tolerance, risk.required, risk.bearable, risk.profile,
         risk.required_return, equity_weight, json.dumps(risk.warnings), METHODOLOGY_VERSION,
         investor_ref or None, f"+{int(review_months)} months"))
    conn.commit()
    log_event(conn, session_id, "assessment_saved", f"profile={risk.profile}")
    return int(cur.lastrowid)


def log_event(conn: sqlite3.Connection, session_id: str | None, event: str, detail: str = "") -> None:
    """Append-only audit trail. Never put personal data in `detail`."""
    conn.execute("INSERT INTO audit_log (anon_session_id, event, detail) VALUES (?,?,?)", (session_id, event, detail))
    conn.commit()


def record_consent(conn: sqlite3.Connection, session_id: str, consent_text: str) -> None:
    conn.execute("INSERT OR REPLACE INTO investor_profile (anon_session_id, consent_at, consent_text, methodology_version) "
                 "VALUES (?, datetime('now'), ?, ?)", (session_id, consent_text, METHODOLOGY_VERSION))
    conn.commit()
    log_event(conn, session_id, "consent_recorded")


def has_consent(conn: sqlite3.Connection, session_id: str) -> bool:
    r = conn.execute("SELECT consent_at FROM investor_profile WHERE anon_session_id=?", (session_id,)).fetchone()
    return bool(r and r[0])


def save_report(conn: sqlite3.Connection, session_id: str, title: str, markdown: str) -> int:
    cur = conn.execute("INSERT INTO saved_report (anon_session_id, title, methodology_version, markdown) VALUES (?,?,?,?)",
                       (session_id, title, METHODOLOGY_VERSION, markdown))
    conn.commit()
    log_event(conn, session_id, "report_saved", title)
    return int(cur.lastrowid)


def list_reports(conn: sqlite3.Connection, session_id: str | None = None) -> pd.DataFrame:
    q = "SELECT id, created_at, title, methodology_version FROM saved_report"
    p: tuple = ()
    if session_id:
        q += " WHERE anon_session_id=?"
        p = (session_id,)
    return pd.read_sql_query(q + " ORDER BY id DESC", conn, params=p)


def get_report(conn: sqlite3.Connection, report_id: int) -> str | None:
    r = conn.execute("SELECT markdown FROM saved_report WHERE id=?", (report_id,)).fetchone()
    return r[0] if r else None


def dashboard_stats(conn: sqlite3.Connection, session_id: str | None = None) -> dict:
    """Counts for the dashboard cards. Scoped to one session when given."""
    w, p = ("WHERE anon_session_id=?", (session_id,)) if session_id else ("", ())
    one = lambda q, pp=p: conn.execute(q, pp).fetchone()[0]
    return {
        "active_profiles": one(f"SELECT COUNT(DISTINCT anon_session_id) FROM risk_assessment {w}"),
        "assessments": one(f"SELECT COUNT(*) FROM risk_assessment {w}"),
        "reviews_due": one(f"SELECT COUNT(*) FROM risk_assessment {w + (' AND' if w else 'WHERE')} review_by IS NOT NULL AND review_by <= date('now')"),
        "reports": one(f"SELECT COUNT(*) FROM saved_report {w}"),
    }


def delete_session(conn: sqlite3.Connection, session_id: str) -> None:
    """Erase everything held for one anonymous session (right to delete)."""
    for tb in ("risk_assessment", "saved_report", "investor_profile"):
        conn.execute(f"DELETE FROM {tb} WHERE anon_session_id=?", (session_id,))
    conn.commit()
    log_event(conn, None, "session_deleted")


def load_runs(conn: sqlite3.Connection, session_id: str | None = None, limit: int = 100) -> pd.DataFrame:
    q = ("SELECT id, created_at, capacity, tolerance, required, bearable, profile, required_return, "
         "equity_weight, warnings FROM risk_assessment")
    params: tuple = ()
    if session_id:
        q += " WHERE anon_session_id = ?"
        params = (session_id,)
    q += " ORDER BY id DESC LIMIT ?"
    df = pd.read_sql_query(q, conn, params=params + (limit,))
    if not df.empty:
        df["warnings"] = df["warnings"].map(lambda s: len(json.loads(s)) if s else 0)
        df = df.rename(columns={"warnings": "warning_count"})
    return df


def delete_all(conn: sqlite3.Connection) -> None:
    for tb in ("risk_assessment", "saved_report", "investor_profile"):
        conn.execute(f"DELETE FROM {tb}")
    conn.commit()
    log_event(conn, None, "all_data_deleted")
