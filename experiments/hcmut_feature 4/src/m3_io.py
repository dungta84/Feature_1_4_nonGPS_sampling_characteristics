"""M3 immutable predictions/evaluation helpers; no query GT reads here."""
from __future__ import annotations

import json
import os
from pathlib import Path
from uuid import uuid4

from .common import PROJECT, REPOSITORY, contained, read_json, sha, write_json
from . import m2_io

# HCMUT_M3_PROTOCOL selects an ablation protocol; worker processes inherit it.
PROTOCOL = contained(PROJECT/os.environ.get('HCMUT_M3_PROTOCOL', 'configs/m3_protocol.json'))


def fresh(stage):
    if stage not in ('m3_benchmark','m3_evaluation','m3_tests'):
        raise ValueError('Unsupported M3 stage')
    folder = contained(PROJECT/'outputs'/stage/('run_'+uuid4().hex[:10]))
    folder.mkdir(parents=True, exist_ok=False)
    return folder


def sources():
    result = m2_io.source_hashes()
    paths = [PROTOCOL, *sorted((PROJECT/'src').glob('m3_*.py')),
             PROJECT/'scripts/milestone3.py', PROJECT/'scripts/run_m3.ps1']
    result.update({p.relative_to(REPOSITORY).as_posix():sha(p) for p in paths})
    return result


def jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]


def verify_artifacts(folder, filename='manifest.json'):
    folder = contained(folder)
    manifest = read_json(folder/filename)
    if manifest.get('complete') is not True:
        raise ValueError('Incomplete M3 bundle')
    for name, digest in manifest['artifacts'].items():
        path = (folder/name).resolve()
        if not path.is_relative_to(folder) or sha(path) != digest:
            raise ValueError(f'Changed/unsafe artifact: {name}')
    return manifest


def freeze_manifest(folder, filename, **metadata):
    artifacts = {p.relative_to(folder).as_posix():sha(p) for p in sorted(folder.rglob('*'))
                 if p.is_file() and p.name != filename}
    write_json(folder/filename,dict(complete=True,artifacts=artifacts,**metadata))


def require_prediction_freeze(folder):
    frozen = verify_artifacts(folder,'prediction_manifest.json')
    if (frozen.get('query_count') != 112 or frozen.get('ground_truth_read') is not False
            or len(set(frozen['query_keys'])) != 112):
        raise ValueError('A position-free, complete 112-query freeze is required before GT access')
    rows = jsonl(Path(folder)/'frozen_predictions/predictions.jsonl')
    if len(rows) != 112 or {r['query_id'] for r in rows} != set(frozen['query_keys']):
        raise ValueError('Prediction identities do not match frozen manifest')
    return frozen, rows
