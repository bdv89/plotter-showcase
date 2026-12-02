"""Référents auto-déclarés pour Plotter (qui contacter pour de l'aide/conseil).

Calqué sur `core/metrics.py` : même SQLite (`METRICS_DB`), connexions sqlite courtes
ouvertes/fermées par appel, `threading.Lock` pour sérialiser les écritures (un seul
worker uvicorn). Consommé par le portail du labo (fiche Plotter : liste + self-déclaration).
"""
from __future__ import annotations

import re
import sqlite3
import threading
from datetime import datetime

_db_path: str | None = None
_lock = threading.Lock()

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def init_referents(db_path: str) -> None:
    """Create the referents table if needed and remember the DB path."""
    global _db_path
    _db_path = db_path
    with sqlite3.connect(_db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS referents (
                email TEXT PRIMARY KEY,
                created_at TEXT
            )
            """
        )
        conn.commit()


def is_valid_email(email: str) -> bool:
    return bool(_EMAIL_RE.match(email.strip()))


def list_referents() -> list[str]:
    """Referent emails, sorted."""
    if not _db_path:
        return []
    with sqlite3.connect(_db_path) as conn:
        rows = conn.execute("SELECT email FROM referents ORDER BY email").fetchall()
    return [r[0] for r in rows]


def add_referent(email: str) -> list[str]:
    """Insert `email` if absent (idempotent) and return the updated, sorted list."""
    email = email.strip()
    if not _db_path:
        return []
    with _lock, sqlite3.connect(_db_path) as conn:
        conn.execute(
            """
            INSERT INTO referents (email, created_at) VALUES (?, ?)
            ON CONFLICT(email) DO NOTHING
            """,
            (email, datetime.now().isoformat()),
        )
        conn.commit()
    return list_referents()
