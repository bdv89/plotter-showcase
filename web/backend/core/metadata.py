"""Experiment metadata (<experiment_id>_meta.json) — checks and helpers (docs/METADATA.md).

The vocabulary lives in the repository's vocab/ folder (JSON Schema, quantities, units), so the
same rules apply to the CLI validator (tools/validate_meta.py), the tests and, later, Plotter's
Load/Watch. `issues()` never raises on a bad file: it returns readable messages, because Plotter
must show what is missing rather than refuse the data.
"""

import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

VOCAB = Path(__file__).resolve().parents[3] / "vocab"
META_SUFFIX = "_meta.json"

# Least to most restrictive: a package takes the most restrictive level of its members.
LEVELS = ("public", "consortium", "internal", "confidential")
DEFAULT_LEVEL = "internal"  # no declared level = internal (never more open than declared)


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    schema = json.loads((VOCAB / "meta.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=FormatChecker())


@lru_cache(maxsize=1)
def quantities() -> dict:
    data = json.loads((VOCAB / "quantities.json").read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


@lru_cache(maxsize=1)
def units() -> dict:
    data = json.loads((VOCAB / "units.json").read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def issues(meta: dict) -> list[str]:
    """Everything wrong or missing in one metadata dict; [] = valid."""
    found = []
    for err in sorted(_validator().iter_errors(meta), key=lambda e: list(e.absolute_path)):
        where = ".".join(str(p) for p in err.absolute_path) or "(root)"
        found.append(f"{where}: {err.message}")

    for fname, desc in (meta.get("donnees") or {}).items():
        for col, info in (desc.get("colonnes") or {}).items() if isinstance(desc, dict) else ():
            if not isinstance(info, dict):
                continue
            q, u = info.get("grandeur"), info.get("unite")
            where = f"donnees.{fname}.colonnes.{col}"
            if q not in quantities():
                found.append(f"{where}: unknown quantity '{q}' (add it to vocab/quantities.json)")
            if u not in units():
                found.append(f"{where}: unknown unit '{u}' (add it to vocab/units.json)")
            elif q in quantities() and u not in quantities()[q]["units"]:
                found.append(f"{where}: unit '{u}' does not fit quantity '{q}' "
                             f"(allowed: {', '.join(quantities()[q]['units'])})")
    return found


def level(meta: dict) -> str:
    """Declared confidentiality level, or the default when absent (PEOscillo schema 2)."""
    declared = (meta.get("confidentialite") or {}).get("niveau")
    return declared if declared in LEVELS else DEFAULT_LEVEL


def most_restrictive(levels) -> str:
    """Level of a package made of several experiments."""
    return max(levels, key=LEVELS.index, default=DEFAULT_LEVEL)


def data_files(meta: dict) -> set[str]:
    """Data files this metadata describes: listed in `donnees` or `empreintes`."""
    return set(meta.get("donnees") or {}) | set(meta.get("empreintes") or {})


def load(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def find_for(data_path) -> Path | None:
    """The _meta.json of the folder that lists this data file (by name), if any.

    Association rule (docs/METADATA.md §2): a data file belongs to the metadata file that
    lists it in `donnees` or `empreintes`; failing that, to the one whose experiment_id
    prefixes the file name (PEOscillo names its files <experiment_id>_...).
    """
    data_path = Path(data_path)
    candidates = sorted(data_path.parent.glob(f"*{META_SUFFIX}"))
    for meta_path in candidates:
        try:
            if data_path.name in data_files(load(meta_path)):
                return meta_path
        except (OSError, ValueError, AttributeError, TypeError):  # unreadable or not an object
            continue
    for meta_path in candidates:
        if data_path.name.startswith(meta_path.name[: -len(META_SUFFIX)] + "_"):
            return meta_path
    return None
