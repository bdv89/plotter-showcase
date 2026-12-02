"""Read-only view of a session's provenance (what docs/PROVENANCE.md describes in the pool)."""

from fastapi import APIRouter, Depends
from sessions import get_session
from state import AppState

router = APIRouter()


@router.get("/provenance")
def get_provenance(state: AppState = Depends(get_session)):
    """Checksums and experiment of each file, and the journal of the AI agent."""
    return {
        "session_started": state.session_started,
        "files": [
            {"filename": info["filename"], **(info.get("provenance") or {})} for info in state.files.values()
        ],
        "actions": state.action_log,
    }
