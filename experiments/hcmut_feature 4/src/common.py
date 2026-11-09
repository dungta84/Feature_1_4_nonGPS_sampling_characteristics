"""Exclusive artifacts, paths and bounded hashing inside the new workspace."""
from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

import numpy as np

PROJECT = Path(__file__).resolve().parents[1]
REPOSITORY = PROJECT.parents[1]
# Location before the 2026-11-09 move; frozen snapshots and plans store absolute paths under it.
LEGACY_PROJECT = REPOSITORY/'hcmut_feature 4'
DATASET = REPOSITORY.parent/'Dataset'
OUTPUT = PROJECT/'outputs/milestone_1'
CATEGORIES = ('metadata', 'segmentation', 'compact_sets', 'gvd', 'vertices', 'geo', 'figures', 'diagnostics', 'logs', 'cache', 'tmp')


def relocate(path):
    value = Path(path).resolve()
    return PROJECT/value.relative_to(LEGACY_PROJECT) if value.is_relative_to(LEGACY_PROJECT) else value


def contained(path):
    value = relocate(path)
    if not value.is_relative_to(PROJECT) or value == PROJECT:
        raise ValueError(f'Output escapes project: {value}')
    # Reject symlink/reparse redirection before writing.
    for parent in [value, *value.parents]:
        if parent == PROJECT.parent:
            break
        if parent.exists() and parent.is_symlink():
            raise ValueError('Symlink in output path')
    return value


def new_run(stage):
    ident = f'{stage}_{uuid4().hex[:10]}'
    paths = {name: contained(OUTPUT/name/ident) for name in CATEGORIES}
    for folder in paths.values():
        folder.mkdir(parents=True, exist_ok=False)
    return ident, paths


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as source:
        for part in iter(lambda: source.read(4*1024*1024), b''):
            digest.update(part)
    return digest.hexdigest()


def safe_json(value):
    if isinstance(value, dict):
        return {str(k): safe_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_json(v) for v in value]
    if isinstance(value, np.ndarray):
        return safe_json(value.tolist())
    if isinstance(value, np.generic):
        return safe_json(value.item())
    if isinstance(value, float) and not np.isfinite(value):
        return None
    return value


def write_json(path, value):
    path = contained(path)
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(safe_json(value), stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_csv(path, rows, fields):
    with contained(path).open('x', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in row.items() if k in fields})


def isolation():
    for key in ('TEMP', 'TMP', 'TMPDIR', 'PYTHONPYCACHEPREFIX', 'MPLCONFIGDIR', 'XDG_CACHE_HOME', 'CPL_TMPDIR'):
        if not os.environ.get(key) or not Path(os.environ[key]).resolve().is_relative_to(PROJECT):
            raise RuntimeError(f'Use scripts/run.ps1: {key} is not isolated')
    if os.environ.get('GDAL_PAM_ENABLED') != 'NO' or os.environ.get('PROJ_NETWORK') != 'OFF':
        raise RuntimeError('GDAL/PROJ isolation not configured')
