"""Generate the SYNTHETIC material of the AI-agent demo (docs/AGENT_DEMO.md).

Nothing here is measured, and nothing comes from a real stock or a real project.

1. data/ : six plasma electrolytic oxidation (PEO) runs in one silicate-phosphate bath, three when
   it is fresh (12 January) and three after it has aged (26 January). Per run:
   - <id>_plateaux.csv : one row per oscilloscope capture, with the columns of the summary table
     PEOscillo writes at the end of a series, plus P_mean_W (mean electric power);
   - <id>_meta.json    : its experiment record, with the checksum of the table.
   Scenario: the voltage rises for about two minutes until the current limit (8 A) is reached, then
   stays on a slowly rising plateau. As the bath ages, the plateau voltage drops, hence the energy.
   The size of the effect is invented.

2. A fictitious chemical inventory (SQLite) for the inventory server
   (github.com/bdv89/inventaire-chimique): made-up quantities, places and product codes; the CAS
   numbers are the real public identifiers. Hazard fields are left empty on purpose.

    python make_demo.py                              # data/ only
    python make_demo.py --inventory inventory.sqlite # and the inventory (refuses to overwrite)
"""

import argparse
import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

OUT = Path(__file__).parent / "data"
TZ = timezone(timedelta(hours=1))
PREFIX = "PEODEMO"
# (start, age of the bath in A.h/L)
RUNS = [
    (datetime(2026, 1, 12, 9, 0, tzinfo=TZ), 0.0),
    (datetime(2026, 1, 12, 11, 0, tzinfo=TZ), 0.4),
    (datetime(2026, 1, 12, 14, 0, tzinfo=TZ), 0.8),
    (datetime(2026, 1, 26, 9, 0, tzinfo=TZ), 8.0),
    (datetime(2026, 1, 26, 11, 0, tzinfo=TZ), 8.4),
    (datetime(2026, 1, 26, 14, 0, tzinfo=TZ), 8.8),
]
N_CAPTURES, PERIOD_S = 41, 30.0          # 20 min
FREQ_HZ, DUTY, I_LIMIT_A = 150.0, 0.31, 8.0
RAMP_S = 120.0                            # voltage-controlled start

COLUMNS = ["index", "t_s", "flag", "ref", "mode", "mode_score", "freq_Hz", "freq_fft_Hz", "t_on_ms",
           "duty", "n_pulses_pos", "n_pulses_neg"]
for _s in ("pos", "neg"):
    COLUMNS += [f"{q}_{_s}" for q in ("U_med", "U_mean", "U_std", "I_med", "I_mean", "I_std")]
COLUMNS.append("P_mean_W")

DESCRIBED = {
    "t_s": ("temps", "s"),
    "U_med_pos": ("tension", "V"),
    "I_med_pos": ("courant", "A"),
    "freq_Hz": ("frequence", "Hz"),
    "duty": ("fraction", "1"),
    "P_mean_W": ("puissance", "W"),
}

# name, formula, CAS, (mass g) or None, (volume L) or None, number of identical bottles
PRODUCTS = [
    ("Sodium silicate solution", "Na2O(SiO2)x·xH2O", "1344-09-8", None, 2.5, 2),
    ("Sodium metasilicate pentahydrate", "Na2SiO3·5H2O", "10213-79-3", 1000, None, 1),
    ("Potassium hydroxide, pellets", "KOH", "1310-58-3", 1000, None, 2),
    ("Sodium hydroxide, pellets", "NaOH", "1310-73-2", 1000, None, 1),
    ("Trisodium phosphate dodecahydrate", "Na3PO4·12H2O", "10101-89-0", 250, None, 1),
    ("Disodium hydrogen phosphate", "Na2HPO4", "7558-79-4", 500, None, 1),
    ("Sodium hexametaphosphate", "(NaPO3)6", "10124-56-8", 500, None, 1),
    ("Tetrasodium pyrophosphate", "Na4P2O7", "7722-88-5", 250, None, 1),
    ("Sodium aluminate", "NaAlO2", "11138-49-1", 500, None, 1),
    ("Sodium tungstate dihydrate", "Na2WO4·2H2O", "10213-10-2", 100, None, 1),
    ("Potassium fluoride", "KF", "7789-23-3", 250, None, 1),
    ("Disodium EDTA dihydrate", "C10H14N2Na2O8·2H2O", "6381-92-6", 250, None, 1),
    ("Sodium citrate dihydrate", "C6H5Na3O7·2H2O", "6132-04-3", 500, None, 1),
    ("Glycerol", "C3H8O3", "56-81-5", None, 1.0, 1),
    ("Triethanolamine", "C6H15NO3", "102-71-6", None, 0.5, 1),
    ("Phosphoric acid 85 %", "H3PO4", "7664-38-2", None, 1.0, 1),
    ("Nitric acid 65 %", "HNO3", "7697-37-2", None, 1.0, 1),
    ("Ethanol 96 %", "C2H6O", "64-17-5", None, 2.5, 2),
    ("Acetone", "C3H6O", "67-64-1", None, 2.5, 1),
    ("Zirconium dioxide, powder", "ZrO2", "1314-23-4", 100, None, 1),
]


def run_table(age: float, rng) -> list[dict]:
    """One PEO run: one row per capture."""
    plateau = 440.0 - 4.5 * age + rng.normal(0, 1.5)
    rows = []
    for k in range(N_CAPTURES):
        t = k * PERIOD_S
        if t < RAMP_S:                                   # voltage-controlled: the current is erratic
            mode, u, i = "tension contrôlée", 220.0 + (plateau - 235.0) * t / RAMP_S, rng.uniform(4.0, 7.0)
        else:                                            # current limit reached: slow rise of U
            mode, i = "courant contrôlé", I_LIMIT_A + rng.normal(0, 0.03)
            u = plateau - 15.0 * np.exp(-(t - RAMP_S) / 150.0) + 0.006 * (t - 600.0)
        u += rng.normal(0, 1.5)
        rows.append({
            "index": k + 1, "t_s": t, "flag": "ok", "ref": "I", "mode": mode,
            "mode_score": 1.5 if mode == "courant contrôlé" else -1.5,
            "freq_Hz": FREQ_HZ + rng.normal(0, 0.05), "freq_fft_Hz": FREQ_HZ, "t_on_ms": 1e3 * DUTY / FREQ_HZ,
            "duty": DUTY, "n_pulses_pos": 4, "n_pulses_neg": 0,
            "U_med_pos": u, "U_mean_pos": u - 0.5, "U_std_pos": 2.5,
            "I_med_pos": i, "I_mean_pos": i, "I_std_pos": 0.1, "P_mean_W": DUTY * u * i,
        })
    return rows


def to_csv(rows: list[dict]) -> bytes:
    """Same writing as PEOscillo: UTF-8 with BOM, 4 significant digits, empty cells when absent."""
    def cell(v):
        return "" if v is None else f"{v:.4g}" if isinstance(v, float) else str(v)
    lines = [",".join(COLUMNS)] + [",".join(cell(r.get(c)) for c in COLUMNS) for r in rows]
    return b"\xef\xbb\xbf" + ("\n".join(lines) + "\n").encode("utf-8")


def meta(exp_id: str, n: int, start: datetime, age: float, name: str, payload: bytes) -> dict:
    end = start + timedelta(seconds=PERIOD_S * (N_CAPTURES - 1))
    return {
        "schema": 3,
        "experiment_id": exp_id,
        "uuid": uuid.uuid5(uuid.NAMESPACE_URL, f"plotter-agent-demo:{exp_id}").hex,
        "dates": {"debut": start.isoformat(), "fin": end.isoformat()},
        "fiche": {
            "operateur": "Demo operator",
            "objectif": "Effect of bath ageing on the plateau voltage (synthetic demo)",
            "projet": "DEMO",
            "procede": "PEO",
            "echantillon": {"id": f"DEMO-PEO-{n:02d}", "materiau": "Aluminium alloy", "surface_cm2": 50,
                            "preparation": "Degreasing, rinsing"},
            "instrument": {"modele": "Synthetic generator", "numero_serie": None,
                           "logiciel": "examples/peo-agent-demo/make_demo.py", "version": "1"},
            "bain": {"composition": "Sodium silicate / trisodium phosphate / potassium hydroxide",
                     "concentration": "10 / 8 / 2 g/L", "temperature_C": 20, "pH": 12.5,
                     "reference": "DEMO-BATH-PEO", "age_Ah_L": age},
            "consigne": {"mode": "courant", "valeur": I_LIMIT_A, "unite": "A", "frequence_Hz": FREQ_HZ,
                         "rapport_cyclique": DUTY, "polarite": "unipolaire", "duree_prevue": "20 min"},
            "tags": ["synthetic", "demo"],
            "notes": "Synthetic data generated for documentation; not measured.",
        },
        "confidentialite": {"niveau": "public", "client": None, "fin_embargo": None, "licence": "CC-BY-4.0"},
        "donnees": {name: {"format": "text/csv", "separateur": ",", "decimale": ".", "colonnes": {
            c: {"grandeur": q, "unite": u} for c, (q, u) in DESCRIBED.items()}}},
        "empreintes": {name: hashlib.sha256(payload).hexdigest()},
        "analyses": [{"date": end.isoformat(), "utilisateur": "demo", "origine": "generator",
                      "algo_version": "synthetic-1", "parametres": {"I_LIMIT_A": I_LIMIT_A, "RAMP_S": RAMP_S}}],
        "historique": [],
    }


def make_runs(out: Path) -> None:
    rng = np.random.default_rng(2027)
    out.mkdir(parents=True, exist_ok=True)
    per_day: dict[str, int] = {}
    for n, (start, age) in enumerate(RUNS, 1):
        day = start.date().isoformat()
        per_day[day] = per_day.get(day, 0) + 1
        exp_id = f"{PREFIX}_{day}_{per_day[day]:02d}"
        name = f"{exp_id}_plateaux.csv"
        payload = to_csv(run_table(age, rng))
        # Bytes, not text: the checksum must match the file exactly (no newline translation).
        (out / name).write_bytes(payload)
        text = json.dumps(meta(exp_id, n, start, age, name, payload), indent=2, ensure_ascii=False) + "\n"
        (out / f"{exp_id}_meta.json").write_bytes(text.encode("utf-8"))


def make_inventory(path: Path) -> int:
    """The inventory server's tables, filled with PRODUCTS. Never overwrites an existing file."""
    if path.exists():
        raise SystemExit(f"{path} already exists: not overwritten")
    fts = ["cas_numbers", "product_name_complete", "chemical_name", "iupac_name", "place", "hazard_statements",
           "hazard_statements_text", "precautionary_statements", "precautionary_statements_text",
           "signal_words", "pictograms", "other identifiers", "code_produit"]
    others = ["unique_id", "molecular_formula", "molecular_weight", "purity_grade", "mass (g)", "volume (l)",
              "sds_path", "processed_at", "data_quality", "hint", "storage", "reference_person",
              "project_name", "location_id"]
    q = lambda cols: ", ".join(f'"{c}"' for c in cols)  # noqa: E731
    conn = sqlite3.connect(path)
    conn.execute(f"CREATE TABLE inventory ({', '.join(f'{chr(34)}{c}{chr(34)} TEXT' for c in others + fts)}, "
                 "version INTEGER DEFAULT 1, deleted_at TEXT)")
    conn.execute(f"CREATE VIRTUAL TABLE inventory_fts USING fts5({q(fts)}, content='inventory', content_rowid='rowid')")
    conn.execute("CREATE TABLE edit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, inventory_rowid INTEGER NOT NULL, "
                 "action TEXT NOT NULL, field_changes TEXT, user_ip TEXT, timestamp TEXT DEFAULT (datetime('now')))")
    conn.execute("CREATE TABLE locations (id TEXT PRIMARY KEY, label TEXT NOT NULL, created_at TEXT)")
    n = 0
    for name, formula, cas, mass, volume, count in PRODUCTS:
        for _ in range(count):
            n += 1
            row = {"unique_id": f"DEMO-{n:04d}", "cas_numbers": cas, "product_name_complete": name,
                   "chemical_name": name, "molecular_formula": formula, "code_produit": f"DEMO-{n:04d}",
                   "mass (g)": str(mass) if mass else "", "volume (l)": str(volume) if volume else "",
                   "place": f"Demo lab/Cabinet {'A' if mass else 'B'}", "data_quality": "fictitious"}
            conn.execute(f"INSERT INTO inventory ({q(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))
    conn.execute(f"INSERT INTO inventory_fts(rowid, {q(fts)}) SELECT rowid, {q(fts)} FROM inventory")
    conn.commit()
    conn.close()
    return n


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--inventory", type=Path, help="also create the fictitious inventory at this path")
    args = parser.parse_args()
    make_runs(OUT)
    print(f"OK: {len(RUNS)} runs in {OUT}")
    if args.inventory:
        print(f"OK: {make_inventory(args.inventory)} bottles of {len(PRODUCTS)} products in {args.inventory}")
