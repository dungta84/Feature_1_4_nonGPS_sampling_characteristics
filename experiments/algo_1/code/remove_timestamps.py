
from pathlib import Path
import argparse
import re

ROOT = Path(__file__).resolve().parents[1]

# Match timestamps: YYYYMMDD_HHMMSS_microseconds
TIMESTAMP = re.compile(r"(?<=run_)\d{8}_\d{6}_\d{6}_?")


def remove_timestamps(apply=False):
    items = sorted(
        (
            p for p in ROOT.rglob("*")
            if p.name.startswith("run_") and TIMESTAMP.search(p.name)
        ),
        key=lambda p: len(p.parts),
        reverse=True,
    )

    renamed = 0
    skipped = 0

    for item in items:
        new_name = TIMESTAMP.sub("", item.name)
        target = item.with_name(new_name)

        if target.exists():
            print(f"[SKIP] Target exists: {target}")
            skipped += 1
            continue

        print(f"[RENAME] {item.relative_to(ROOT)}")
        print(f"      -> {target.relative_to(ROOT)}")

        if apply:
            try:
                item.rename(target)
                renamed += 1
            except OSError as exc:
                print(f"[ERROR] {exc}")
                skipped += 1

    print(f"\nFound: {len(items)} | Renamed: {renamed} | Skipped: {skipped}")

    if not apply:
        print("Preview only. Use --apply to rename.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    remove_timestamps(apply=args.apply)
