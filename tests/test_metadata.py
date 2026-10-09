"""Tests for experiment metadata (core/metadata.py, vocab/, docs/METADATA.md)."""

import copy
import hashlib
from pathlib import Path

import pytest
from core import metadata

DEMO = Path(__file__).resolve().parent.parent / "examples" / "demo-data"
DEMO_METAS = sorted(DEMO.glob("*_meta.json"))


def peoscillo_v2() -> dict:
    """Shape of a PEOscillo schema-2 file (scope/experiment.py, scope/series.py)."""
    return {
        "schema": 2,
        "experiment_id": "PEO_2026-10-06_01",
        "uuid": "0123456789abcdef0123456789abcdef",
        "station": "BENCH-PC",
        "utilisateur_windows": "operator",
        "dates": {"armee": "2026-10-06T10:00:00+02:00", "debut": "2026-10-06T10:00:05+02:00", "fin": None},
        "acquisition": {"voies": {"C2": {"name": "U", "unit": "V", "factor": 100.0}}, "scope": {}},
        "fiche": {
            "operateur": "A. Operator",
            "objectif": "PEO on Al 6061",
            "echantillon": {"id": "S-001", "materiau": "Al 6061", "surface_cm2": "4", "preparation": "polished"},
            "bain": {"composition": "KOH + Na2SiO3", "concentration": "2 g/L", "temperature_C": "20",
                     "pH": "12", "reference": "B12"},
            "consigne": {"mode": "current", "valeur": "10", "unite": "A/dm2", "frequence_Hz": "100",
                         "rapport_cyclique": "0.2", "polarite": "bipolar", "duree_prevue": "20 min"},
            "tags": [], "notes": "",
        },
        "captures": [], "resultats": [], "pieces_jointes": [], "analyses": [], "historique": [],
        "empreintes": {"PEO_2026-10-06_01_0001.csv": "a" * 64},
    }


@pytest.mark.parametrize("path", DEMO_METAS, ids=lambda p: p.name)
def test_demo_metadata_is_valid(path):
    assert metadata.issues(metadata.load(path)) == []


@pytest.mark.parametrize("path", DEMO_METAS, ids=lambda p: p.name)
def test_demo_checksums_match_files(path):
    """Fails if git rewrote line endings (see .gitattributes) or the data changed."""
    for name, digest in metadata.load(path)["empreintes"].items():
        assert hashlib.sha256((DEMO / name).read_bytes()).hexdigest() == digest, name


def test_every_demo_data_file_has_its_metadata():
    for csv in sorted(DEMO.glob("*.csv")):
        found = metadata.find_for(csv)
        assert found is not None, csv.name
        assert csv.name in metadata.data_files(metadata.load(found))


def test_peoscillo_schema2_is_accepted_and_defaults_to_internal():
    meta = peoscillo_v2()
    assert metadata.issues(meta) == []
    assert metadata.level(meta) == "internal"


def test_peoscillo_files_are_found_by_experiment_id_prefix(tmp_path):
    (tmp_path / "PEO_2026-10-06_01_meta.json").write_text('{"experiment_id": "PEO_2026-10-06_01"}')
    data = tmp_path / "PEO_2026-10-06_01_0002.csv"
    data.write_text("t,U\n0,1\n")
    assert metadata.find_for(data).name == "PEO_2026-10-06_01_meta.json"


def test_empty_mandatory_field_is_reported():
    meta = peoscillo_v2()
    meta["fiche"]["echantillon"]["id"] = ""  # PEOscillo stores empty strings for unfilled fields
    assert any("fiche.echantillon.id" in p for p in metadata.issues(meta))


def test_schema3_requires_project_and_confidentiality():
    meta = peoscillo_v2()
    meta["schema"] = 3
    problems = " ".join(metadata.issues(meta))
    assert "confidentialite" in problems and "projet" in problems


def test_confidential_requires_a_client():
    meta = metadata.load(DEMO_METAS[0])
    meta["confidentialite"] = {"niveau": "confidential", "client": None}
    assert any("confidentialite.client" in p for p in metadata.issues(meta))
    meta["confidentialite"]["client"] = "ACME Coatings"
    assert metadata.issues(meta) == []


def test_unknown_level_is_rejected():
    meta = metadata.load(DEMO_METAS[0])
    meta["confidentialite"]["niveau"] = "secret"
    assert any("confidentialite.niveau" in p for p in metadata.issues(meta))


def test_units_and_quantities_come_from_the_vocabulary():
    meta = metadata.load(DEMO_METAS[0])
    cols = next(iter(meta["donnees"].values()))["colonnes"]
    cols = copy.deepcopy(cols)
    cols["Stress (MPa)"]["unite"] = "ksi"              # not in vocab/units.json
    cols["Time (min)"]["unite"] = "MPa"                # exists, but not a time unit
    cols["Thickness (µm)"]["grandeur"] = "thickness"   # not in vocab/quantities.json
    next(iter(meta["donnees"].values()))["colonnes"] = cols
    problems = " ".join(metadata.issues(meta))
    assert "unknown unit 'ksi'" in problems
    assert "does not fit quantity 'temps'" in problems
    assert "unknown quantity 'thickness'" in problems


def test_package_takes_the_most_restrictive_level():
    assert metadata.most_restrictive(["public", "internal", "consortium"]) == "internal"
    assert metadata.most_restrictive(["public", "confidential"]) == "confidential"
    assert metadata.most_restrictive([]) == "internal"


def test_vocabulary_never_invents_emmo_iris():
    """EMMO terms are added only once checked (vocab/README.md): null or a w3id EMMO IRI."""
    for key, q in metadata.quantities().items():
        assert q["emmo"] is None or q["emmo"].startswith("https://w3id.org/emmo"), key
        assert set(q["units"]) <= set(metadata.units()), key
