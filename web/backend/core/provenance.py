"""Provenance of an analysis: which bytes were analysed, from which experiment, and when.

Written into every pool (core/db_schema.py: `file_provenance`, `action_log`) so that a figure can
be traced back to its source files and to the actions that produced it. See docs/PROVENANCE.md.
"""

import hashlib
import json
from datetime import datetime

from core import metadata


def now() -> str:
    """Local time with its UTC offset, e.g. 2026-12-02T14:03:21+01:00."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def of_bytes(content: bytes) -> dict:
    """Provenance of a file as loaded: checksum of the exact bytes that were parsed."""
    return {
        "sha256": hashlib.sha256(content).hexdigest(),
        "size_bytes": len(content),
        "loaded_at": now(),
    }


def read_experiment(data_path, sha256: str) -> dict | None:
    """What the <experiment_id>_meta.json next to a data file says about it, or None.

    `integrity` compares the checksum recorded by the acquisition software with the file loaded:
    "match", "mismatch" (the file changed since the experiment) or "not_declared". Never raises:
    a missing or broken metadata file must not prevent the data from being loaded.
    """
    try:
        meta_path = metadata.find_for(data_path)
        if meta_path is None:
            return None
        raw = meta_path.read_bytes()
        meta = json.loads(raw.decode("utf-8"))
        declared = (meta.get("empreintes") or {}).get(data_path.name)
        fiche = meta.get("fiche") or {}
        if not declared:
            integrity = "not_declared"
        else:
            integrity = "match" if declared.lower() == sha256 else "mismatch"
        return {
            "meta_file": meta_path.name,
            "meta_sha256": hashlib.sha256(raw).hexdigest(),
            "schema": meta.get("schema"),
            "experiment_id": meta.get("experiment_id"),
            "uuid": meta.get("uuid"),
            "sample_id": (fiche.get("echantillon") or {}).get("id"),
            "dates": meta.get("dates"),
            "confidentiality": metadata.level(meta),
            "declared_sha256": declared,
            "checksums_info": meta.get("empreintes_info"),
            "integrity": integrity,
            # Each analysis pass: date, algorithm version and parameters. Its numerical summary
            # stays in the metadata file (it can be large, and it is not provenance).
            "analyses": [
                {k: v for k, v in a.items() if k != "synthese"} for a in meta.get("analyses") or []
            ],
            "history": meta.get("historique") or [],
        }
    except Exception as exc:
        print(f"⚠️ Metadata of {data_path} ignored: {exc}")
        return None
