"""Takip kayıtları (SQLite). Yalnızca uygulamanın çalıştığı bilgisayarda tutulur, modele gönderilmez."""

import json
import os
import sqlite3
from contextlib import closing
from datetime import date, datetime, time
from pathlib import Path

from .schedule import Plan

_SCHEMA = """
CREATE TABLE IF NOT EXISTS medication_plan (
    drug_id TEXT PRIMARY KEY, name TEXT NOT NULL, active_ingredient TEXT NOT NULL, amount TEXT NOT NULL,
    times TEXT NOT NULL, start_date TEXT NOT NULL, days INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS taken_dose (dose_key TEXT PRIMARY KEY, marked_at TEXT NOT NULL);
"""


def _connect() -> sqlite3.Connection:
    db_path = os.getenv("TRACKER_DB") or str(Path(__file__).resolve().parent.parent / "tracker.db")
    b = sqlite3.connect(db_path)
    b.executescript(_SCHEMA)
    return b


def plans() -> list[Plan]:
    with closing(_connect()) as b:
        rows = b.execute("SELECT * FROM medication_plan ORDER BY rowid").fetchall()
    return [
        Plan(i, name, em, m, tuple(time.fromisoformat(s) for s in json.loads(st)), date.fromisoformat(start), days)
        for i, name, em, m, st, start, days in rows
    ]


def save_plan(p: Plan) -> None:
    """İlacın önceki planı varsa yenisiyle değiştirir."""
    with closing(_connect()) as b, b:
        b.execute(
            "INSERT OR REPLACE INTO medication_plan VALUES (?,?,?,?,?,?,?)",
            (
                p.drug_id,
                p.name,
                p.active_ingredient,
                p.amount,
                json.dumps([s.isoformat("minutes") for s in p.times]),
                p.start_date.isoformat(),
                p.days,
            ),
        )


def taken_keys() -> set[str]:
    with closing(_connect()) as b:
        return {a for (a,) in b.execute("SELECT dose_key FROM taken_dose")}


def set_taken(key: str, is_taken: bool) -> None:
    with closing(_connect()) as b, b:
        if is_taken:
            b.execute(
                "INSERT OR IGNORE INTO taken_dose VALUES (?,?)", (key, datetime.now().isoformat(timespec="seconds"))
            )
        else:
            b.execute("DELETE FROM taken_dose WHERE dose_key=?", (key,))


def clear() -> None:
    with closing(_connect()) as b, b:
        b.execute("DELETE FROM medication_plan")
        b.execute("DELETE FROM taken_dose")
