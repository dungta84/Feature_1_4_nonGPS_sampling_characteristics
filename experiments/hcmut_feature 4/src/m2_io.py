"""Milestone 2 isolated, immutable runs; existing M1 sources stay untouched."""
from __future__ import annotations

import csv
import os
from pathlib import Path
import re
from uuid import uuid4

from .common import DATASET, PROJECT, REPOSITORY, contained, read_json, sha, write_json
from .reference_filter_paths import NAMES as FILTER_RUN_NAMES, resolve_filter_path

# HCMUT_M2_CONFIG selects an alternative (R, query tau_s) config; worker processes inherit it.
CONFIG = contained(PROJECT/os.environ.get('HCMUT_M2_CONFIG', 'configs/m2_descriptor.json'))


def source_file(name):
    path=REPOSITORY/name
    if path.is_file():
        return path
    if name=='experiments/hcmut_v2_feature4/preprocessing.py':
        archived=PROJECT/'src/compat/preprocessing.py'
        recorded=read_json(PROJECT/'src/compat/provenance.json')['preprocessing.py']
        if sha(archived)!=recorded['sha256']:
            raise ValueError('Archived preprocessing source changed')
        return archived
    return path


def config():
    return read_json(CONFIG)


def drop_zero(cfg):
    """True when all-zero 128D descriptors are excluded on both reference and query sides."""
    return cfg.get('zero_descriptor_policy') == 'drop'


def fresh(stage):
    if stage not in ('m2_reference_db', 'm2_queries', 'm2_tests', 'm2_verification'):
        raise ValueError('Unsupported M2 stage')
    folder = contained(PROJECT/'outputs'/stage/('run_'+uuid4().hex[:10]))
    folder.mkdir(parents=True, exist_ok=False)
    return folder


def rows(path):
    with Path(path).open(newline='', encoding='utf-8') as source:
        return list(csv.DictReader(source))


def source_hashes():
    paths = [CONFIG, *sorted((PROJECT/'src').glob('m2_*.py')),
             PROJECT/'scripts/milestone2.py', PROJECT/'scripts/run_m2.ps1',
             PROJECT/'src/reference_filter_paths.py', FILTER_RUN_NAMES]
    paths += sorted((PROJECT/'src/compat').glob('*'))
    paths += [REPOSITORY/p for p in (
        'core/common.py', 'core/run_pipeline.py',
        'core/run_candidates.py',
        'core/hull_distance.py',
        'core/filter.py',
        'core/geometry.py',
        'core/descriptor.py',
        'core/bins.py',
        'core/run_descriptor.py',
        'core/matching.py',
        'experiments/hcmut_v2_feature4/preprocessing.py',
        'python/gvd_uav/image_io.py', 'python/gvd_uav/canopy_regions.py',
        'python/gvd_uav/uav_localization.py')]
    return {p.relative_to(REPOSITORY).as_posix(): sha(source_file(p.relative_to(REPOSITORY).as_posix()))
            for p in paths if not p.is_dir()}


def manifest(folder, *, inputs, sources, extra=None):
    for name, digest in sources.items():
        if not source_ok(name, digest):
            raise ValueError(f'Execution source changed: {name}')
    for name, digest in inputs.items():
        if sha(name) != digest:
            raise ValueError(f'Input changed: {name}')
    write_json(folder/'manifest.json', dict(complete=True, input_sha256=inputs,
        source_sha256=sources, artifacts={p.relative_to(folder).as_posix(): sha(p)
            for p in sorted(folder.rglob('*')) if p.is_file()}, **(extra or {})))


def verify_manifest(folder, *, check_sources=True, allow_adapter_drift=False):
    folder = contained(folder)
    meta = read_json(folder/'manifest.json')
    if meta.get('complete') is not True:
        raise ValueError('Incomplete bundle')
    for name, digest in meta['artifacts'].items():
        path = (folder/name).resolve()
        if not path.is_relative_to(folder) or sha(path) != digest:
            raise ValueError(f'Changed/unsafe artifact: {name}')
    adapter_drift = {}
    if check_sources:
        for name, digest in meta.get('source_sha256', {}).items():
            if not source_ok(name, digest):
                path = current_source(name)
                current = sha(path)
                # Reuse immutable arrays after adapter-only fixes. All descriptor,
                # geometry, preprocessing kernels, config and M1 remain strict.
                allowed = {PROJECT/p for p in (
                    'src/m2_io.py', 'src/m2_query.py', 'src/m2_verification.py',
                    'scripts/milestone2.py', 'scripts/run_m2.ps1')}
                if not allow_adapter_drift or path not in allowed:
                    raise ValueError(f'Changed source: {name}')
                adapter_drift[name] = dict(creation_sha256=digest, current_sha256=current)
    return dict(meta, adapter_source_changes=adapter_drift)


RELOCATION = PROJECT/'configs/algo_1_relocation.json'


def relocation_record(name):
    return read_json(RELOCATION)['files'].get(name)


def current_source(name):
    """Current file for a recorded source name, following reviewed relocations."""
    record = relocation_record(name)
    return REPOSITORY/record['current'] if record else source_file(name)


def source_ok(name, digest):
    """Accept a source unchanged in place, or a reviewed relocation of those exact bytes."""
    path = source_file(name)
    if path.is_file() and sha(path) == digest:
        return True
    record = relocation_record(name)
    if not record:
        return False
    frozen = record['frozen_sha256']
    return (digest in (frozen if isinstance(frozen, list) else [frozen])
            and sha(REPOSITORY/record['current']) == record['current_sha256'])


def is_adapter(name):
    """HCMUT orchestration code; algorithm kernels and the archived preprocessing are not."""
    path = current_source(name)
    return path.is_relative_to(PROJECT) and not path.is_relative_to(PROJECT/'src/compat')


frozen_source_ok = source_ok


def m1_inputs(cfg):
    ident = cfg['m1_run_id']
    if not re.fullmatch(r'full_[0-9a-f]{10}', ident):
        raise ValueError('Invalid M1 identifier')
    root = PROJECT/'outputs/milestone_1'
    meta = root/'metadata'/ident
    frozen = read_json(meta/'manifest.json')
    if not frozen.get('complete'):
        raise ValueError('M1 is incomplete')
    for name, digest in frozen['artifacts'].items():
        if sha(contained(PROJECT/name)) != digest:
            raise ValueError(f'M1 artifact changed: {name}')
    for name, digest in frozen['source_hashes'].items():
        if not frozen_source_ok(name, digest):
            raise ValueError(f'M1 source changed: {name}')
    snapshot = read_json(meta/'config_snapshot.json')
    check = read_json(root/'diagnostics'/ident/'verification.json')
    if check['status'] != 'passed' or check['stage'] != 'full':
        raise ValueError('Passed full M1 required')
    prepared = contained(snapshot['prepared'])
    frame = snapshot['frame']
    for file, key in (('rgb.npy', 'image_sha256'), ('valid.npy', 'mask_sha256')):
        if sha(prepared/file) != frame[key]:
            raise ValueError('Preparation cache changed')
    original = DATASET/'BK_Dien_Hong_Merged/BKHCM_Dien_Hong.png'
    if sha(original) != frame['source_sha256']:
        raise ValueError('Original reference changed')
    return dict(snapshot=snapshot, frame=frame, prepared=prepared,
        vertices=root/'vertices'/ident/'retained_vertices.csv',
        sites=root/'compact_sets'/ident/'hull_sites_analysis_m.geojson',
        manifest=meta/'manifest.json', original=original)


def dataset_root(path=None):
    root = Path(path).resolve() if path else DATASET/'HCMUT_DenseUAV_Eval_V2'
    if any(not (root/name).is_dir() for name in ('gallery', 'queries', 'metadata')):
        raise FileNotFoundError('Existing dataset_root with gallery/, queries/, metadata/ required')
    return root


def filtered_m1_inputs(cfg, filter_run_path):
    """Like m1_inputs() but also validates a completed reference_candidate_filter run.

    Returns the same dict as m1_inputs() plus:
      filter_run          - resolved Path to the filter run directory
      filter_manifest     - parsed manifest dict
      filtered_vertices   - Path to the filter run's retained_vertices.csv
    """
    filter_run = contained(resolve_filter_path(filter_run_path))
    filter_manifest = read_json(filter_run/'metadata/manifest.json')
    if filter_manifest.get('complete') is not True:
        raise ValueError('reference_candidate_filter run is not complete')
    if filter_manifest.get('query_ground_truth_read'):
        raise ValueError('Filter run manifest has forbidden query_ground_truth_read flag')
    for name, digest in filter_manifest['artifacts'].items():
        path = (filter_run/name).resolve()
        if not path.is_relative_to(filter_run) or sha(path) != digest:
            raise ValueError(f'Filter run artifact changed or unsafe path: {name}')
    retained = filter_run/'candidates/retained_vertices.csv'
    if not retained.is_file():
        raise ValueError('Filter run retained_vertices.csv missing')
    upstream = m1_inputs(cfg)
    if filter_manifest.get('source_run') != cfg.get('m1_run_id'):
        raise ValueError('Filter run source_run does not match M2 config m1_run_id')
    return dict(upstream, filter_run=filter_run, filter_manifest=filter_manifest,
                filtered_vertices=retained)
