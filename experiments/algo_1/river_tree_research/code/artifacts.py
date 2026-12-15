"""Local artifact paths; never modify shared TEMP/TMP or import paths."""
import hashlib
import json
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1]
ROOT = STUDY.parents[2]


def fresh_directory(parent: Path, name: str) -> Path:
    if Path(name).name != name or name in ("", ".", ".."):
        raise ValueError("Run name must be one path component")
    parent.mkdir(parents=True, exist_ok=True)
    number = 1
    while True:
        target = parent / (name if number == 1 else f"{name}_{number}")
        try:
            target.mkdir(exist_ok=False)
            return target
        except FileExistsError:
            number += 1


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def hashes_under(folder: Path, excluded=()) -> dict:
    return {p.relative_to(folder).as_posix(): file_hash(p)
            for p in sorted(folder.rglob("*")) if p.is_file()
            and p.relative_to(folder).as_posix() not in excluded}
