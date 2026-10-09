"""Generate the SYNTHETIC demo dataset used for the README screenshots.

Scenario (illustrative only, not measured data): in-situ internal stress of
electroless Ni-P deposits at three bath pH values, three replicates each.
Low pH -> high phosphorus -> compressive stress; high pH -> tensile stress.

Two export styles are mixed on purpose, as with real instruments:
pH 4.5 files use ';' + decimal comma, the others ',' + decimal point.

Each data file gets its experiment metadata file, <experiment_id>_meta.json
(schema v0, docs/METADATA.md), with the column description and the SHA-256 of
the data. Check them with: python tools/validate_meta.py examples/demo-data

    python examples/make_demo_data.py
"""

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

OUT = Path(__file__).parent / "demo-data"
BATHS = {"pH4.5": -45.0, "pH5.0": 10.0, "pH5.5": 60.0}  # steady-state stress (MPa)
DAY = datetime(2026, 10, 9, 8, 0, tzinfo=timezone(timedelta(hours=2)))

COLUMNS = {
    "Time (min)": {"grandeur": "temps", "unite": "min"},
    "Thickness (µm)": {"grandeur": "epaisseur_depot", "unite": "um"},
    "Stress (MPa)": {"grandeur": "contrainte_interne", "unite": "MPa"},
}


def write_meta(n: int, bath: str, rep: int, name: str, payload: bytes, european: bool) -> None:
    exp_id = f"NIP_{DAY.date().isoformat()}_{n:02d}"
    start = DAY + timedelta(hours=n)
    meta = {
        "schema": 3,
        "experiment_id": exp_id,
        "uuid": uuid.uuid5(uuid.NAMESPACE_URL, f"plotter-demo:{exp_id}").hex,
        "dates": {"debut": start.isoformat(), "fin": (start + timedelta(minutes=60)).isoformat()},
        "fiche": {
            "operateur": "Demo operator",
            "objectif": "Effect of bath pH on the internal stress of electroless Ni-P (synthetic demo)",
            "projet": "DEMO",
            "procede": "electroless",
            "echantillon": {
                "id": f"DEMO-{n:04d}",
                "materiau": "Low-carbon steel",
                "surface_cm2": 10,
                "preparation": "Degreasing, acid pickling",
            },
            "instrument": {
                "modele": "Synthetic generator",
                "numero_serie": None,
                "logiciel": "examples/make_demo_data.py",
                "version": "1",
            },
            "bain": {
                "composition": "Nickel sulfate / sodium hypophosphite",
                "concentration": "6 g/L Ni",
                "temperature_C": 88,
                "pH": float(bath[2:]),
                "reference": "DEMO-BATH-1",
            },
            "tags": ["synthetic", "demo", bath, f"r{rep}"],
            "notes": "Synthetic data generated for documentation; not measured.",
        },
        "confidentialite": {"niveau": "public", "client": None, "fin_embargo": None, "licence": "CC-BY-4.0"},
        "donnees": {
            name: {
                "format": "text/csv",
                "separateur": ";" if european else ",",
                "decimale": "," if european else ".",
                "colonnes": COLUMNS,
            }
        },
        "empreintes": {name: hashlib.sha256(payload).hexdigest()},
        "historique": [],
    }
    text = json.dumps(meta, indent=2, ensure_ascii=False) + "\n"
    (OUT / f"{exp_id}_meta.json").write_text(text, encoding="utf-8")


rng = np.random.default_rng(42)
OUT.mkdir(exist_ok=True)
t = np.linspace(0, 60, 241)  # min

n = 0
for bath, s_inf in BATHS.items():
    for rep in (1, 2, 3):
        n += 1
        s_end = s_inf + rng.normal(0, 6)
        tau = rng.uniform(6, 10)
        stress = s_end + (35 - s_end) * np.exp(-t / tau) + rng.normal(0, 3, t.size)
        rate = {"pH4.5": 0.20, "pH5.0": 0.25, "pH5.5": 0.30}[bath] * rng.uniform(0.95, 1.05)
        thickness = np.clip(rate * t + rng.normal(0, 0.05, t.size), 0, None)
        rows = zip(t, thickness, stress)
        european = bath == "pH4.5"
        if european:
            lines = ["Time (min);Thickness (µm);Stress (MPa)"]
            lines += [f"{a:.2f};{b:.3f};{c:.2f}".replace(".", ",") for a, b, c in rows]
        else:
            lines = ["Time (min),Thickness (µm),Stress (MPa)"]
            lines += [f"{a:.2f},{b:.3f},{c:.2f}" for a, b, c in rows]
        name = f"NiP_{bath}_r{rep}.csv"
        payload = ("\n".join(lines) + "\n").encode("utf-8")
        # Bytes, not text: the checksum must match the file exactly (no newline translation).
        (OUT / name).write_bytes(payload)
        write_meta(n, bath, rep, name, payload, european)

print(f"OK: {len(list(OUT.glob('*.csv')))} data files + {len(list(OUT.glob('*_meta.json')))} metadata files in {OUT}")
