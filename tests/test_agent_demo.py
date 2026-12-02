"""Synthetic material of the AI-agent demo (examples/peo-agent-demo, docs/AGENT_DEMO.md)."""

import hashlib
import importlib.util
import sqlite3
from pathlib import Path

import pytest
from core import metadata
from core.data_loader import load_file
from core.extraction import compute_extraction

DEMO = Path(__file__).resolve().parent.parent / "examples" / "peo-agent-demo"
METAS = sorted((DEMO / "data").glob("*_meta.json"))

spec = importlib.util.spec_from_file_location("make_demo", DEMO / "make_demo.py")
make_demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_demo)


def test_committed_files_are_what_the_script_generates(tmp_path):
    make_demo.make_runs(tmp_path)
    generated = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert generated == {p.name: p.read_bytes() for p in (DEMO / "data").iterdir()}
    assert len(METAS) == len(make_demo.RUNS) == 6


@pytest.mark.parametrize("path", METAS, ids=lambda p: p.name)
def test_metadata_is_valid_public_and_matches_the_data(path):
    meta = metadata.load(path)
    assert metadata.issues(meta) == [] and metadata.level(meta) == "public"
    assert meta["historique"] == [] and "synthetic" in meta["fiche"]["tags"]
    for name, digest in meta["empreintes"].items():
        assert hashlib.sha256((path.parent / name).read_bytes()).hexdigest() == digest


def test_aged_bath_has_a_lower_plateau_and_uses_less_energy():
    plateau, energy = {}, {}
    for path in sorted((DEMO / "data").glob("*_plateaux.csv")):
        df = load_file(str(path))["data"]
        day = path.name.split("_")[1]
        plateau.setdefault(day, []).append(compute_extraction(df, "U_med_pos", "Mean", x_column="t_s", x_min=600))
        energy.setdefault(day, []).append(compute_extraction(df, "P_mean_W", "Integral", x_column="t_s"))
    for values in (plateau, energy):
        fresh, aged = values["2026-01-12"], values["2026-01-26"]
        assert len(fresh) == len(aged) == 3 and min(fresh) > max(aged)
    assert all(1.0e6 < e < 1.5e6 for day in energy.values() for e in day)  # joules


def test_inventory_is_fictitious_and_searchable(tmp_path):
    db = tmp_path / "demo.sqlite"
    n = make_demo.make_inventory(db)
    conn = sqlite3.connect(db)
    rows = conn.execute("SELECT cas_numbers, place, code_produit, data_quality FROM inventory").fetchall()
    found = conn.execute("SELECT COUNT(*) FROM inventory_fts WHERE inventory_fts MATCH 'silicate'").fetchone()[0]
    conn.close()
    assert len(rows) == n and len(make_demo.PRODUCTS) == 20 and found == 2
    for cas, place, code, quality in rows:
        digits = cas.replace("-", "")
        check = sum(i * int(d) for i, d in enumerate(reversed(digits[:-1]), 1)) % 10
        assert check == int(digits[-1]), cas
        assert place.startswith("Demo lab/") and code.startswith("DEMO-") and quality == "fictitious"
    with pytest.raises(SystemExit):
        make_demo.make_inventory(db)  # never overwrites
