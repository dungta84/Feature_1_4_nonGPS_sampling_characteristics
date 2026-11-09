"""Locate renamed filter outputs without rewriting frozen bundles or their hashes."""
from __future__ import annotations

from pathlib import Path

from .common import PROJECT, read_json, relocate

NAMES = PROJECT/'configs/reference_filter_run_names.json'
RUNS = PROJECT/'outputs/reference_candidate_filter'


def resolve_filter_path(path: str | Path) -> Path:
    """Resolve an old run or descendant path only inside the filter output root."""
    path = relocate(path)
    try:
        relative = path.relative_to(RUNS.resolve())
    except ValueError:
        return path
    if relative.parts and not path.exists():
        renamed = read_json(NAMES).get(relative.parts[0])
        if renamed is not None:
            destination = (RUNS/renamed/Path(*relative.parts[1:])).resolve()
            if not destination.is_relative_to(RUNS.resolve()):
                raise ValueError('Renamed filter path escapes output root')
            return destination
    return path
