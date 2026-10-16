"""Record/compare file size and mtime outside this experiment (Windows long paths)."""
import argparse
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def snapshot():
    root = str(ROOT)
    if os.name == "nt":
        root = "\\\\?\\" + root
    found = {}
    for parent, dirs, files in os.walk(root):
        relative = os.path.relpath(parent, root).replace("\\", "/")
        if relative == "experiments":
            dirs[:] = [d for d in dirs if d != "overlap_resolution"]
        for name in files:
            path = os.path.join(parent, name)
            stat = os.stat(path)
            key = os.path.relpath(path, root).replace("\\", "/")
            found[key] = [stat.st_size, stat.st_mtime_ns]
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["before", "after"])
    args = parser.parse_args()
    current = snapshot()
    baseline = HERE / ".scope_before.json"
    if args.action == "before":
        if baseline.exists():
            raise FileExistsError("scope baseline already exists")
        baseline.write_text(json.dumps(current), encoding="utf-8")
        print(f"Baseline: {len(current)} files outside experiment")
        return
    before = json.loads(baseline.read_text(encoding="utf-8"))
    changes = sorted(k for k in before.keys() | current.keys() if before.get(k) != current.get(k))
    report = dict(outside_files_before=len(before), outside_files_after=len(current),
                  changed_outside_paths=changes, passed=not changes,
                  method="file path, size and nanosecond mtime; not a content-hash audit")
    (HERE / "scope_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if changes:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
