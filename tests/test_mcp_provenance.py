"""Traceability of what an AI agent does through MCP (mcp_server.py, core/provenance.py).

Everything goes through the real HTTP endpoint, with a Host header that is not localhost: this is
how a reverse proxy reaches the server (FastMCP's default protection answers 421 there).
"""

import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path

# Session storage must not land in the default /tmp location: set before importing config.
os.environ.setdefault("UPLOAD_DIR", tempfile.mkdtemp(prefix="plotter-test-"))

import main  # noqa: E402
import mcp_server  # noqa: E402
import pytest  # noqa: E402
from core.db_schema import load_from_sqlite  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from version import __version__  # noqa: E402

DEMO = Path(__file__).resolve().parent.parent / "examples" / "demo-data"
CSV = "NiP_pH4.5_r1.csv"
META = "NIP_2026-10-09_01_meta.json"
SMOOTH = {"smoothing_enabled": True, "smoothing_window": 7}


class Agent:
    """Minimal MCP client over HTTP (one connection = one Plotter session)."""

    def __init__(self, http: TestClient):
        self.http = http
        self.headers = {"Accept": "application/json, text/event-stream"}
        res = self._post("initialize", {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "test-agent", "version": "9.9"},
        })
        self.headers["mcp-session-id"] = res.headers["mcp-session-id"]
        self._post("notifications/initialized", None)

    def _post(self, method, params):
        body = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            body.update(id=1, params=params)
        res = self.http.post("/mcp/", json=body, headers=self.headers)
        assert res.status_code in (200, 202), (res.status_code, res.text)
        return res

    def request(self, method, params):
        line = next(x for x in self._post(method, params).text.splitlines() if x.startswith("data:"))
        return json.loads(line[5:])["result"]

    def call(self, tool, **args):
        content = self.request("tools/call", {"name": tool, "arguments": args})["content"]
        text = content[-1]["text"]
        return content if tool == "plot" else json.loads(text)


@pytest.fixture(scope="module")
def http():
    # The MCP session manager can only run once per process: one client for the whole module.
    with TestClient(main.app, base_url="http://plotter.example") as client:
        yield client


@pytest.fixture
def share(tmp_path, monkeypatch):
    for name in (CSV, "NiP_pH5.5_r1.csv", META):
        shutil.copyfile(DEMO / name, tmp_path / name)
    monkeypatch.setattr(mcp_server, "SHARE_PATH", str(tmp_path))
    return tmp_path


def rows(db, sql):
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute(sql)]
    finally:
        conn.close()


def test_reachable_behind_a_proxy_and_tools_unchanged(http):
    tools = {t["name"]: t for t in Agent(http).request("tools/list", {})["tools"]}
    assert set(tools) == {"list_share", "open_files", "session", "describe", "plot", "extract",
                          "stats", "save", "share"}
    # The journal must not leak into what the agent sees.
    assert all("ctx" not in t["inputSchema"].get("properties", {}) for t in tools.values())
    assert tools["plot"]["inputSchema"]["required"] == ["x_column", "y_columns"]


def test_pool_records_the_whole_analysis(http, share):
    agent = Agent(http)
    agent.call("list_share")
    opened = agent.call("open_files", names=[CSV, "NiP_pH5.5_r1.csv"])["loaded"]
    png = agent.call("plot", x_column="Time (min)", y_columns=["Stress (MPa)"], processing=SMOOTH)
    agent.call("extract", operation="max", column="Stress (MPa)", x_column="Time (min)", x_min=10,
               processing=SMOOTH)
    assert "error" in agent.call("extract", operation="no such thing", column="Stress (MPa)")
    agent.call("save", name="traced")
    db = share / "traced.db"

    settings = rows(db, "SELECT * FROM pool_settings")[0]
    assert settings["version"] == __version__ == main.app.version
    assert settings["session_started"] <= settings["timestamp"]
    assert json.loads(settings["processing_settings"]) == SMOOTH

    files = {r["filename"]: r for r in rows(
        db, "SELECT f.filename, p.* FROM files f JOIN file_provenance p ON p.file_id = f.id")}
    raw = (DEMO / CSV).read_bytes()
    assert files[CSV]["sha256"] == hashlib.sha256(raw).hexdigest() == opened[0]["sha256"]
    assert files[CSV]["size_bytes"] == len(raw)
    experiment = json.loads(files[CSV]["experiment"])
    assert experiment["experiment_id"] == "NIP_2026-10-09_01" and experiment["integrity"] == "match"
    assert opened[0]["integrity"] == "match"
    assert files["NiP_pH5.5_r1.csv"]["experiment"] is None  # its metadata file is not there

    value = rows(db, "SELECT * FROM extracted_columns")[0]
    recipe = json.loads(value["recipe"])
    assert value["operation"] == "Max" and recipe["x_min"] == 10 and recipe["processing"] == SMOOTH

    log = rows(db, "SELECT * FROM action_log ORDER BY id")
    assert [(r["tool"], r["ok"]) for r in log] == [
        ("list_share", 1), ("open_files", 1), ("plot", 1), ("extract", 1), ("extract", 0)]
    assert {(r["client_name"], r["client_version"], r["software_version"]) for r in log} == {
        ("test-agent", "9.9", __version__)}
    assert json.loads(log[2]["params"])["processing"] == SMOOTH
    # The picture the agent received is the one in the journal.
    import base64
    digest = hashlib.sha256(base64.b64decode(png[0]["data"])).hexdigest()
    assert digest in log[2]["result"]


def test_provenance_survives_reopening_and_continues(http, share):
    first = Agent(http)
    first.call("open_files", names=[CSV])
    first.call("save", name="step1")
    started = rows(share / "step1.db", "SELECT session_started FROM pool_settings")[0]

    second = Agent(http)
    second.call("open_files", names=["step1.db"])
    second.call("save", name="step2")
    assert rows(share / "step2.db", "SELECT session_started FROM pool_settings")[0] == started
    same = "SELECT sha256, loaded_at, experiment FROM file_provenance"
    assert rows(share / "step2.db", same) == rows(share / "step1.db", same)
    assert [json.loads(r["params"])["names"] for r in rows(share / "step2.db", "SELECT params FROM action_log")] == [
        [CSV], ["step1.db"]]


def test_plot_without_processing_clears_it_and_extract_does_not_override_the_figure(http, share):
    agent = Agent(http)
    agent.call("open_files", names=[CSV])
    agent.call("plot", x_column="Time (min)", y_columns=["Stress (MPa)"], processing=SMOOTH)
    agent.call("plot", x_column="Time (min)", y_columns=["Stress (MPa)"])
    agent.call("extract", operation="max", column="Stress (MPa)", processing=SMOOTH)
    agent.call("save", name="raw")
    assert rows(share / "raw.db", "SELECT processing_settings FROM pool_settings")[0] == {"processing_settings": "{}"}
    recipe = json.loads(rows(share / "raw.db", "SELECT recipe FROM extracted_columns")[0]["recipe"])
    assert recipe["processing"] == SMOOTH


def test_modified_data_is_reported_not_refused(http, share):
    with open(share / CSV, "ab") as handle:
        handle.write(b"60;1;1\n")
    loaded = Agent(http).call("open_files", names=[CSV])["loaded"][0]
    assert loaded["integrity"] == "mismatch" and loaded["rows"] > 0


def test_peoscillo_metadata_is_carried_over(http, share):
    """Schema 2, as written by PEOscillo: files found by prefix, analyses and history kept."""
    data = b"t,U\n0,1\n1,2\n"
    name = "PEO_2026-10-06_01_0001.csv"
    (share / name).write_bytes(data)
    analysis = {"date": "2026-10-06T10:30:00+02:00", "origine": "direct", "algo_version": "0123456789ab",
                "parametres": {"SEUIL": 3.0}, "synthese": {"big": list(range(50))}}
    change = {"date": "2026-10-06T11:00:00+02:00", "utilisateur": "op", "champ": "fiche.notes",
              "avant": "", "apres": "x"}
    (share / "PEO_2026-10-06_01_meta.json").write_text(json.dumps({
        "schema": 2, "experiment_id": "PEO_2026-10-06_01", "uuid": "0" * 32,
        "fiche": {"echantillon": {"id": "S-001"}}, "analyses": [analysis], "historique": [change],
        "empreintes": {name: hashlib.sha256(data).hexdigest()},
    }), encoding="utf-8")
    agent = Agent(http)
    agent.call("open_files", names=[name])
    agent.call("save", name="peo")
    exp = json.loads(rows(share / "peo.db", "SELECT experiment FROM file_provenance")[0]["experiment"])
    assert exp["integrity"] == "match" and exp["sample_id"] == "S-001"
    assert exp["confidentiality"] == "internal"  # not declared = never more open than internal
    assert exp["analyses"] == [{k: v for k, v in analysis.items() if k != "synthese"}]
    assert exp["history"] == [change]


@pytest.mark.parametrize("content", ["{broken", "[]", '{"fiche": "text", "empreintes": 3}'])
def test_broken_metadata_never_blocks_the_data(http, share, content):
    (share / META).write_text(content, encoding="utf-8")
    loaded = Agent(http).call("open_files", names=[CSV])["loaded"]
    assert len(loaded) == 1 and "integrity" not in loaded[0]


def test_pool_saved_before_provenance_still_opens(http, share):
    """Exact tables of v0.5.x: no file_provenance, action_log, recipe or session_started."""
    old = share / "old.db"
    conn = sqlite3.connect(old)
    conn.executescript("""
        CREATE TABLE files (id INTEGER PRIMARY KEY AUTOINCREMENT, filename TEXT NOT NULL UNIQUE, headers TEXT,
            units TEXT, is_checked BOOLEAN DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE file_data (file_id INTEGER PRIMARY KEY, csv_text TEXT NOT NULL, row_count INTEGER,
            column_count INTEGER);
        CREATE TABLE styles (file_id INTEGER PRIMARY KEY, line_color TEXT, line_color_y2 TEXT, line_style TEXT,
            legend_label TEXT);
        CREATE TABLE extracted_columns (id INTEGER PRIMARY KEY AUTOINCREMENT, file_id INTEGER NOT NULL,
            column_name TEXT NOT NULL, value REAL, operation TEXT, precision INTEGER DEFAULT 6);
        CREATE TABLE pool_settings (id INTEGER PRIMARY KEY CHECK (id = 1), x_column TEXT, y_columns TEXT,
            y2_columns TEXT, plot_style_settings TEXT, processing_settings TEXT, extracted_sort_state TEXT,
            version TEXT, timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE fit_results (id INTEGER PRIMARY KEY AUTOINCREMENT, file_id INTEGER NOT NULL, method TEXT,
            peak_data TEXT);
        INSERT INTO files (filename, headers, units, is_checked) VALUES ('a.csv', '["t","U"]', '{}', 1);
        INSERT INTO file_data VALUES (1, 't;U' || char(10) || '0;1' || char(10) || '1;2', 2, 2);
        INSERT INTO extracted_columns (file_id, column_name, value, operation) VALUES (1, 'Max(U)', 2, 'Unknown');
        INSERT INTO pool_settings VALUES (1, 't', '["U"]', '[]', '{}', '{}', '{}', 'web-0.1.0', NULL);
    """)
    conn.close()
    pool = load_from_sqlite(str(old))
    assert pool["metadata"] == {"version": "web-0.1.0", "timestamp": None, "session_started": None}

    agent = Agent(http)
    assert agent.call("open_files", names=["old.db"])["pools_loaded"] == ["old.db"]
    assert agent.call("session")["extracted"] == {"a.csv": {"Max(U)": 2}}
    agent.call("save", name="resaved")
    # The original file is unknown: no checksum is invented for it.
    assert rows(share / "resaved.db", "SELECT * FROM file_provenance") == []
    assert rows(share / "resaved.db", "SELECT version FROM pool_settings")[0]["version"] == __version__


def test_browser_upload_gets_a_checksum_and_the_recipe_stays_out_of_the_page(http):
    headers = {"X-Session-Id": "browser-provenance"}
    raw = (DEMO / CSV).read_bytes()
    info = http.post("/api/upload", files=[("files", (CSV, raw, "text/csv"))], headers=headers).json()[0]
    http.post("/api/extract", json={"file_id": info["file_id"], "column": "Stress (MPa)", "operation": "Max"},
              headers=headers)
    state = main.manager.get("browser-provenance")
    assert state.files[info["file_id"]]["provenance"]["sha256"] == hashlib.sha256(raw).hexdigest()
    cell = http.get("/api/session", headers=headers).json()["extracted"][info["file_id"]]["Max(Stress (MPa))"]
    assert set(cell) == {"value", "precision", "operation"}
    assert state.action_log == []  # only MCP calls are journalled


def test_browser_sees_the_provenance_of_a_shared_agent_session(http, share):
    agent = Agent(http)
    agent.call("open_files", names=[CSV])
    agent.call("plot", x_column="Time (min)", y_columns=["Stress (MPa)"])
    token = agent.call("share")["link"].split("share=")[1]
    headers = {"X-Session-Id": "reader-provenance"}
    http.get(f"/api/share/{token}", headers=headers)
    seen = http.get("/api/provenance", headers=headers).json()
    assert seen["files"][0]["sha256"] == hashlib.sha256((DEMO / CSV).read_bytes()).hexdigest()
    assert seen["files"][0]["experiment"]["integrity"] == "match"
    assert [(a["tool"], a["client_name"]) for a in seen["actions"]] == [("open_files", "test-agent"), ("plot", "test-agent")]
    empty = http.get("/api/provenance", headers={"X-Session-Id": "nobody"}).json()
    assert empty["files"] == [] and empty["actions"] == []


def test_integral_works_with_the_pinned_numpy(http, share):
    """np.trapz was removed from NumPy: every Integral failed with "Extraction returned no result"."""
    (share / "line.csv").write_bytes(b"t,y\n0,1\n1,1\n2,1\n")
    agent = Agent(http)
    agent.call("open_files", names=["line.csv"])
    assert agent.call("extract", operation="integral", column="y", x_column="t")["values"] == {"line.csv": 2}
