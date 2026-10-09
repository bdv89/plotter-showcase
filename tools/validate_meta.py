"""Check experiment metadata files (<experiment_id>_meta.json) against docs/METADATA.md.

    python tools/validate_meta.py examples/demo-data            # every *_meta.json in a folder
    python tools/validate_meta.py path/to/X_meta.json ...        # given files

Prints one line per file (OK, or each problem) and the confidentiality level of the set.
Exit code 1 if any file has a problem, so it can guard a script or a CI job.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web" / "backend"))

from core import metadata  # noqa: E402


def collect(args: list[str]) -> list[Path]:
    paths = []
    for arg in args:
        p = Path(arg)
        paths += sorted(p.glob(f"*{metadata.META_SUFFIX}")) if p.is_dir() else [p]
    return paths


def main(args: list[str]) -> int:
    paths = collect(args or ["."])
    if not paths:
        print("No *_meta.json file found.")
        return 1
    bad, levels = 0, []
    for path in paths:
        try:
            meta = metadata.load(path)
        except (OSError, ValueError) as exc:
            print(f"FAIL {path}: unreadable ({exc})")
            bad += 1
            continue
        problems = metadata.issues(meta)
        levels.append(metadata.level(meta))
        if problems:
            bad += 1
            print(f"FAIL {path}")
            for p in problems:
                print(f"     - {p}")
        else:
            print(f"OK   {path}  [{metadata.level(meta)}]")
    print(f"\n{len(paths) - bad}/{len(paths)} valid; package level: {metadata.most_restrictive(levels)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
