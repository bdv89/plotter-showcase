"""Share links: send a link, the recipient opens Plotter with the same data, ready to explore.

A share is a FROZEN SNAPSHOT of the sender's session: the same `.db` as "Save" (data, styles,
processing, extractions, figure settings incl. drawings and recipes), stored server-side as
SHARES_DIR/<token>.db. Opening the link copies it into the RECIPIENT's session — the sender's
session is never touched, and later changes on either side stay private. The frontend opens a
share link on a session of its own (per tab), so the recipient's usual session is not replaced.

The token is the only key (128 random bits, URL-safe): whoever has the link sees the data,
like everything else in Plotter (trusted LAN). Snapshots older than SHARE_RETENTION_DAYS are
refused and purged.
"""

import os
import re
import secrets
import time
from datetime import date, timedelta

from api.pool import _session_payload, _sync_state
from config import PUBLIC_URL, SHARE_RETENTION_DAYS, SHARES_DIR
from core.db_schema import load_from_sqlite, save_to_sqlite
from fastapi import APIRouter, Depends, HTTPException
from models.schemas import PoolSaveRequest
from sessions import build_data_pool, get_session, manager, restore_from_data_pool
from state import AppState

router = APIRouter()

TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")


def _path(token: str) -> str:
    if not TOKEN_RE.match(token):  # also guarantees no path separator: no escape from SHARES_DIR
        raise HTTPException(status_code=404, detail="Unknown or expired link")
    return os.path.join(SHARES_DIR, f"{token}.db")


def _expired(path: str) -> bool:
    return SHARE_RETENTION_DAYS > 0 and time.time() - os.path.getmtime(path) > SHARE_RETENTION_DAYS * 86400


def cleanup_shares() -> int:
    """Delete expired snapshots. Called at startup and on every new share."""
    removed = 0
    try:
        names = os.listdir(SHARES_DIR)
    except OSError:
        return 0
    for name in names:
        path = os.path.join(SHARES_DIR, name)
        try:
            if name.endswith(".db") and _expired(path):
                os.remove(path)
                removed += 1
        except OSError:
            continue
    if removed:
        print(f"🟡 Retention: purged {removed} expired share link(s)")
    return removed


def create_snapshot(state: AppState) -> dict:
    """Freeze the session into SHARES_DIR/<token>.db (atomic write). Shared with the MCP tool."""
    if not state.files:
        raise HTTPException(status_code=400, detail="Nothing to share: load some data first")
    cleanup_shares()
    token = secrets.token_urlsafe(16)
    path = _path(token)
    tmp = path + ".tmp"
    try:
        save_to_sqlite(build_data_pool(state), tmp)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    expires = (date.today() + timedelta(days=SHARE_RETENTION_DAYS)).isoformat() if SHARE_RETENTION_DAYS > 0 else None
    print(f"✅ Share created [{state.sid}]: {len(state.files)} file(s), expires {expires}")
    return {"token": token, "expires": expires, "files": len(state.files)}


def share_url(token: str) -> str:
    """Absolute link if PUBLIC_URL is configured, else the query string to append to Plotter's URL."""
    return f"{PUBLIC_URL.rstrip('/')}/?share={token}" if PUBLIC_URL else f"?share={token}"


@router.post("/share")
def create_share(req: PoolSaveRequest = PoolSaveRequest(), state: AppState = Depends(get_session)):
    """Snapshot the caller's session (same payload as /pool/export) and return its token."""
    _sync_state(req, state)
    manager.persist(state.sid)
    return create_snapshot(state)


@router.get("/share/{token}")
def open_share(token: str, state: AppState = Depends(get_session)):
    """Copy a snapshot into the caller's session and return it (same shape as /pool/load)."""
    path = _path(token)
    if not os.path.isfile(path) or _expired(path):
        raise HTTPException(status_code=404, detail="Unknown or expired link")
    restore_from_data_pool(state, load_from_sqlite(path))
    manager.persist(state.sid)
    payload = _session_payload(state)
    payload["shared_on"] = date.fromtimestamp(os.path.getmtime(path)).isoformat()
    print(f"✅ Share opened [{state.sid}]: {len(state.files)} file(s)")
    return payload
