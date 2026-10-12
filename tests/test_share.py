"""Tests for share links (api/share.py): snapshot, open in another session, expiry, safety."""

import os
import tempfile
import time
from pathlib import Path

# Session storage must not land in the default /tmp location: set before importing config.
os.environ.setdefault("UPLOAD_DIR", tempfile.mkdtemp(prefix="plotter-test-"))

import pytest  # noqa: E402
from api import share  # noqa: E402
from api.extract import router as extract_router  # noqa: E402
from api.pool import router as pool_router  # noqa: E402
from api.upload import router as upload_router  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

DEMO = Path(__file__).resolve().parent.parent / "examples" / "demo-data"

app = FastAPI()
for r in (upload_router, extract_router, pool_router, share.router):
    app.include_router(r, prefix="/api")


@pytest.fixture(autouse=True)
def shares_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(share, "SHARES_DIR", str(tmp_path))
    return tmp_path


def client(sid: str) -> TestClient:
    c = TestClient(app)
    c.headers["X-Session-Id"] = sid
    return c


def sender_with_data(sid: str) -> TestClient:
    """A session with two demo files, an extraction and a figure setup."""
    a = client(sid)
    files = [("files", (n, (DEMO / n).read_bytes(), "text/csv")) for n in ("NiP_pH4.5_r1.csv", "NiP_pH5.5_r1.csv")]
    infos = a.post("/api/upload", files=files).json()
    for info in infos:
        res = a.post("/api/extract", json={"file_id": info["file_id"], "column": "Stress (MPa)",
                                           "operation": "Y at max(X)", "x_column": "Time (min)",
                                           "column_name": "Final stress (MPa)"})
        assert res.status_code == 200, res.text
    return a


SETUP = {"x_column": "Time (min)", "y_columns": ["Stress (MPa)"], "y2_columns": [],
         "plot_style": {"title_text": "Shared figure", "recipes": {"Final stress (MPa)": {"operation": "y_at_max_x"}}},
         "processing": {"denoise_enabled": True, "denoise_method": "savgol"}}


def test_share_opens_the_same_session_elsewhere(request):
    a = sender_with_data(f"a-{request.node.name}")
    created = a.post("/api/share", json=SETUP).json()
    assert created["files"] == 2 and created["expires"]

    b = client(f"b-{request.node.name}")
    opened = b.get(f"/api/share/{created['token']}").json()
    assert sorted(f["filename"] for f in opened["files"]) == ["NiP_pH4.5_r1.csv", "NiP_pH5.5_r1.csv"]
    assert opened["plot_settings"]["x_column"] == "Time (min)"
    assert opened["plot_settings"]["y_columns"] == ["Stress (MPa)"]
    assert opened["plot_style"]["title_text"] == "Shared figure"
    assert "Final stress (MPa)" in opened["plot_style"]["recipes"]
    assert opened["processing"]["denoise_enabled"] is True
    # One extracted value per file travels with the snapshot, under the name the user chose.
    values = [cols["Final stress (MPa)"]["value"] for cols in opened["extracted"].values()]
    assert len(values) == 2 and all(isinstance(v, (int, float)) for v in values)
    assert opened["shared_on"]

    # The recipient's session now holds the data (a reload of the tab finds it again).
    assert len(b.get("/api/session").json()["files"]) == 2


def test_opening_does_not_touch_the_sender(request):
    a = sender_with_data(f"a-{request.node.name}")
    token = a.post("/api/share", json=SETUP).json()["token"]
    before = a.get("/api/session").json()
    b = client(f"b-{request.node.name}")
    b.get(f"/api/share/{token}")
    b.delete("/api/files/" + b.get("/api/session").json()["files"][0]["file_id"])
    assert a.get("/api/session").json() == before


def test_snapshot_is_frozen(request):
    a = sender_with_data(f"a-{request.node.name}")
    token = a.post("/api/share", json=SETUP).json()["token"]
    a.delete("/api/files/" + a.get("/api/session").json()["files"][0]["file_id"])  # sender keeps working
    opened = client(f"b-{request.node.name}").get(f"/api/share/{token}").json()
    assert len(opened["files"]) == 2


def test_empty_session_cannot_be_shared(request):
    res = client(f"a-{request.node.name}").post("/api/share", json={})
    assert res.status_code == 400


@pytest.mark.parametrize("token", ["doesnotexist0000000000", "..%2F..%2Fsecret", "short", "a" * 65])
def test_unknown_or_malformed_token(token, request):
    res = client(f"b-{request.node.name}").get(f"/api/share/{token}")
    assert res.status_code == 404


def test_expired_link_is_refused_and_purged(request, shares_dir):
    a = sender_with_data(f"a-{request.node.name}")
    token = a.post("/api/share", json=SETUP).json()["token"]
    path = shares_dir / f"{token}.db"
    old = time.time() - (share.SHARE_RETENTION_DAYS + 1) * 86400
    os.utime(path, (old, old))
    assert client(f"b-{request.node.name}").get(f"/api/share/{token}").status_code == 404
    assert share.cleanup_shares() == 1 and not path.exists()


def test_share_url():
    assert share.share_url("abc") == "?share=abc" or share.share_url("abc").endswith("/?share=abc")


def test_extraction_without_name_keeps_the_old_naming(request):
    """MCP and old clients send no column_name: '<operation>(<column>)' as before."""
    a = client(f"a-{request.node.name}")
    info = a.post("/api/upload", files=[("files", ("x.csv", (DEMO / "NiP_pH5.5_r1.csv").read_bytes(), "text/csv"))]).json()[0]
    a.post("/api/extract", json={"file_id": info["file_id"], "column": "Stress (MPa)", "operation": "Max"})
    assert "Max(Stress (MPa))" in a.get("/api/session").json()["extracted"][info["file_id"]]
