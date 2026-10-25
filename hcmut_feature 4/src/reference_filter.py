"""Post-M1 reference selection: unchanged CC/medoid kernel, before descriptor support.

Inputs are immutable M1 CSV and RGB uint8 HxWx3 / boolean HxW analysis arrays.
CSV u,v use upper-left pixel edges; kernel x,y use local lower-left metres.
No segmentation, GVD extraction, descriptors, queries or ground truth are read.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
from importlib import import_module
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import sys
import time
from uuid import uuid4

import numpy as np

from .common import OUTPUT, PROJECT, REPOSITORY, contained, read_json, sha, write_csv, write_json

CONFIG = PROJECT/'configs/reference_filter.json'
RUNS = PROJECT/'outputs/reference_candidate_filter'
KERNEL = 'experiments.algo_1.05_candidates.code.filter_candidates'
CATEGORIES = ('metadata', 'candidates', 'metrics', 'figures', 'logs', 'cache')


def new_run(purpose: str) -> Path:
    folder = contained(RUNS/('run_'+uuid4().hex[:10]))
    folder.mkdir(parents=True, exist_ok=False)
    for category in CATEGORIES:
        (folder/category).mkdir()
    write_json(folder/'metadata/purpose.json', dict(purpose=purpose,
        started_utc=datetime.now(timezone.utc).isoformat()))
    return folder


def configure_cache(folder: Path) -> None:
    """Configure process-local library caches; preserve TEMP/TMP and import paths."""
    folder = contained(folder)
    for key, name in (('MPLCONFIGDIR', 'matplotlib'), ('XDG_CACHE_HOME', 'xdg'),
                      ('NUMBA_CACHE_DIR', 'numba'), ('JOBLIB_TEMP_FOLDER', 'joblib'),
                      ('CPL_TMPDIR', 'gdal')):
        destination = folder/'cache'/name
        destination.mkdir(parents=True, exist_ok=False)
        os.environ[key] = str(destination)
    os.environ.update(PYTHONDONTWRITEBYTECODE='1', GDAL_PAM_ENABLED='NO', PROJ_NETWORK='OFF')


def load_inputs(config_path: Path = CONFIG):
    config_path = contained(config_path)
    cfg = read_json(config_path)
    if cfg.get('schema') != 'hcmut_reference_candidate_filter_v1':
        raise ValueError('Unsupported reference filter configuration')
    if not re.fullmatch(r'full_[0-9a-f]{10}', cfg.get('source_run', '')):
        raise ValueError('Unsafe M1 run ID')
    for key in ('tau_s_px', 'analysis_gsd_m'):
        value = cfg[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value) or value <= 0:
            raise ValueError(f'{key} must be finite and positive')
    count = cfg['expected_candidate_count']
    if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
        raise ValueError('Expected candidate count must be a positive integer')
    ident = cfg['source_run']
    manifest_path = contained(OUTPUT/'metadata'/ident/'manifest.json')
    manifest = read_json(manifest_path)
    if manifest.get('complete') is not True or manifest.get('run_id') != ident:
        raise ValueError('Completed matching M1 manifest required')
    paths = dict(snapshot=OUTPUT/'metadata'/ident/'config_snapshot.json',
                 verification=OUTPUT/'diagnostics'/ident/'verification.json',
                 vertices=OUTPUT/'vertices'/ident/'retained_vertices.csv')
    hashes = {str(config_path): sha(config_path), str(manifest_path): sha(manifest_path)}
    for path in paths.values():
        expected = manifest['artifacts'].get(path.relative_to(PROJECT).as_posix())
        if not expected or sha(contained(path)) != expected:
            raise ValueError(f'M1 checksum mismatch: {path.name}')
        hashes[str(path)] = expected
    snapshot, proof = read_json(paths['snapshot']), read_json(paths['verification'])
    frame = snapshot['frame']
    if (proof.get('status') != 'passed' or proof.get('stage') != 'full'
            or proof.get('retained_vertex_count') != count or proof.get('run_id') != ident
            or not proof.get('full_reference_spatial_coverage')
            or frame['gsd_m'] != cfg['analysis_gsd_m']
            or snapshot['roi_analysis_ul'] != [0, 0, *frame['size_wh']]):
        raise ValueError('M1 full-reference count/frame disagrees with configuration')
    # Anchor the recorded cache name to this checkout; do not change old paths.
    prepared = contained(OUTPUT/'cache'/Path(snapshot['prepared']).name)
    if read_json(prepared/'frame.json') != frame:
        raise ValueError('Prepared frame differs from immutable M1 snapshot')
    hashes[str(prepared/'frame.json')] = sha(prepared/'frame.json')
    for name, key in (('rgb.npy', 'image_sha256'), ('valid.npy', 'mask_sha256')):
        path = prepared/name
        if sha(path) != frame[key]:
            raise ValueError(f'Prepared checksum mismatch: {name}')
        hashes[str(path)] = frame[key]
    rgb = np.load(prepared/'rgb.npy', mmap_mode='r', allow_pickle=False)
    valid = np.load(prepared/'valid.npy', mmap_mode='r', allow_pickle=False)
    width, height = frame['size_wh']
    if rgb.shape != (height, width, 3) or rgb.dtype != np.uint8 or valid.shape != (height, width) or valid.dtype != bool:
        raise ValueError('Expected RGB uint8 HxWx3 and boolean HxW analysis arrays')
    with paths['vertices'].open(newline='', encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != count:
        raise ValueError('Candidate count differs from frozen M1 count')
    records = adapt_vertices(rows, frame, valid)
    return cfg, frame, rgb, valid, records, hashes


def adapt_vertices(rows: list[dict], frame: dict, valid: np.ndarray) -> list[dict]:
    """Preserve CSV fields verbatim; attach deterministic IDs and kernel metre fields."""
    ids = [r['vertex_id'] for r in rows]
    if any(not ident for ident in ids) or len(set(ids)) != len(ids):
        raise ValueError('Duplicate or empty vertex IDs')
    width, height = frame['size_wh']
    gsd = frame['gsd_m']
    a, b, c, d, e, f = frame['analysis_affine']
    if [a, b, d, e] != [gsd, 0, 0, -gsd] or valid.shape != (height, width):
        raise ValueError('Expected full-reference north-up analysis frame')
    records = []
    for index, row in enumerate(sorted(rows, key=lambda r: r['vertex_id'])):
        if (row['status'] != 'retained' or row['vertex_type'] != 'interior_order_three'
                or any(row[k] != 'True' for k in ('valid_mask_member', 'outside_union', 'interior'))
                or row['source_sha256'] != frame['source_sha256']):
            raise ValueError('Expected retained interior M1 vertices from the same source')
        u, v = float(row['analysis_global_u_px']), float(row['analysis_global_v_px'])
        if not np.isfinite([u, v]).all() or not (0 < u < width and 0 < v < height):
            raise ValueError('Nonfinite or out-of-frame candidate coordinates')
        # Use precisely M1's lower-left-to-array membership convention.
        rr, cc = int(np.floor(v)), int(np.floor(u))
        if not valid[rr, cc]:
            raise ValueError('Candidate lies outside the reviewed valid domain')
        en = [float(row['easting_m']), float(row['northing_m'])]
        if not np.isfinite(en).all() or not np.allclose(en, [a*u+c, e*v+f], rtol=0, atol=1e-6):
            raise ValueError('Exported UTM coordinates disagree with analysis frame')
        active = [int(row[k]) for k in ('site_i', 'site_j', 'site_k')]
        residual = float(row['tie_residual'])
        margin = float(row['active_fourth_margin']) if row['active_fourth_margin'] else float('inf')
        if (len(set(active)) != 3 or min(active) <= 0 or not np.isfinite(residual) or residual < 0
                or margin <= 0 or (row['active_fourth_margin'] and not np.isfinite(margin))):
            raise ValueError('Invalid active site IDs, residual or fourth-site margin')
        records.append(dict(row, index=index, x_m=u*gsd, y_m=(height-v)*gsd,
            active_region_ids=active, tie_residual_m=residual, fourth_site_margin_m=margin))
    return records


def filter_records(records: list[dict], tau: float, gsd: float):
    """Call the existing kernel and verify partition, identities and representatives."""
    clusters, assignments = import_module(KERNEL).cluster_candidates(records, tau, gsd)
    source = {r['index']: r for r in records}
    lookup = {r['index']: r for r in assignments}
    members = [i for group in clusters for i in group['member_indices']]
    if (len(source) != len(records) or len(assignments) != len(records) or set(lookup) != set(source)
            or len(members) != len(records) or set(members) != set(source)):
        raise ValueError('Clustering must account for every input exactly once')
    for row in assignments:
        if any(row[key] != value for key, value in source[row['index']].items()):
            raise ValueError('Clustering changed an original candidate field')
    for group in clusters:
        rep = group['representative_index']
        indices = group['member_indices']
        if rep not in indices or [i for i in indices if lookup[i]['retained']] != [rep]:
            raise ValueError('Exactly one original representative per component required')
        if any(lookup[i]['cluster_id'] != group['cluster_id'] or lookup[i]['representative_index'] != rep for i in indices):
            raise ValueError('Inconsistent cluster assignments')
        group['member_vertex_ids'] = [source[i]['vertex_id'] for i in indices]
        group['representative_vertex_id'] = source[rep]['vertex_id']
        for field in ('diameter', 'max_distance_to_representative', 'mean_distance_to_representative'):
            group[field+'_m'] = group[field+'_px']*gsd
    for row in assignments:
        row['representative_vertex_id'] = source[row['representative_index']]['vertex_id']
        row['distance_to_representative_m'] = row['distance_to_representative_px']*gsd
    return clusters, assignments


def summarize(clusters, assignments, tau, gsd):
    count = len(assignments)
    kept = sum(r['retained'] for r in assignments)
    return dict(input_count=count, retained_count=kept, removed_count=count-kept,
        reduction_percent=100*(count-kept)/count if count else 0., tau_s_px=tau, tau_s_m=tau*gsd,
        cluster_count=len(clusters), largest_cluster_size=max((c['size'] for c in clusters), default=0),
        chained_cluster_count=sum(c['chained_beyond_threshold'] for c in clusters),
        max_cluster_diameter_px=max((c['diameter_px'] for c in clusters), default=0.),
        max_cluster_diameter_m=max((c['diameter_m'] for c in clusters), default=0.),
        max_distance_to_medoid_px=max((r['distance_to_representative_px'] for r in assignments), default=0.),
        max_distance_to_medoid_m=max((r['distance_to_representative_m'] for r in assignments), default=0.))


def verify_hashes(hashes: dict) -> None:
    for name, expected in hashes.items():
        if sha(name) != expected:
            raise ValueError(f'Input or execution source changed: {name}')


def execute(config_path: Path, folder: Path) -> dict:
    started = time.perf_counter()
    folder = contained(folder)
    with (folder/'logs/progress.jsonl').open('x', encoding='utf-8') as log:
        def progress(message):
            log.write(json.dumps(dict(seconds=time.perf_counter()-started, message=message))+'\n')
            log.flush()
            print(message, flush=True)
        cfg, frame, rgb, valid, records, hashes = load_inputs(config_path)
        sources = [Path(__file__), PROJECT/'src/reference_filter_figures.py', PROJECT/'src/common.py',
                   PROJECT/'scripts/reference_filter.py', PROJECT/'scripts/run_reference_filter.ps1',
                   REPOSITORY/'experiments/algo_1/05_candidates/code/filter_candidates.py']
        source_hashes = {str(p): sha(p) for p in sources}
        write_json(folder/'metadata/config_snapshot.json', dict(config=cfg, frame=frame,
            selection_stage='after M1 geometry; before descriptor-support eligibility',
            method='strict-distance connected components + original medoid',
            tie_break='total distance, residual, descending fourth-site margin, vertex_id order',
            input_sha256=hashes, source_sha256=source_hashes, command=sys.argv, python=sys.version,
            versions={n: version(n) for n in ('numpy', 'scipy', 'matplotlib', 'Pillow')},
            platform=sys.platform, cpu_count=os.cpu_count(), randomness='none'))
        progress(f'Verified {len(records)} full-reference M1 vertices; tau_s={cfg["tau_s_px"]:g} px')
        tick = time.perf_counter()
        clusters, assignments = filter_records(records, cfg['tau_s_px'], frame['gsd_m'])
        elapsed = time.perf_counter()-tick
        kept = [r for r in assignments if r['retained']]
        fields = list(assignments[0]) if assignments else ['vertex_id', 'retained']
        write_csv(folder/'candidates/assignments.csv', assignments, fields)
        write_csv(folder/'candidates/retained_vertices.csv', kept, fields)
        write_json(folder/'candidates/clusters.json', clusters)
        summary = summarize(clusters, assignments, cfg['tau_s_px'], frame['gsd_m'])
        summary.update(source_run=cfg['source_run'], selection_stage='before descriptor support',
            filtering_and_accounting_seconds=elapsed, gvd_recomputed=False, descriptors_computed=False,
            queries_processed=False, ground_truth_read=False)
        progress(f'{len(records)} -> {len(kept)} candidates; {summary["chained_cluster_count"]} chained components')
        from .reference_filter_figures import render
        render(rgb, valid, records, assignments, clusters, frame['gsd_m'], cfg['tau_s_px'], folder/'figures')
        # Reload CSV outputs to check original IDs, coordinates and parent labels after serialization.
        for name, expected in (('assignments.csv', assignments), ('retained_vertices.csv', kept)):
            with (folder/'candidates'/name).open(newline='', encoding='utf-8') as stream:
                exported = list(csv.DictReader(stream))
            if len(exported) != len(expected) or any(
                    any(row[k] != original[k] for k in records[0] if isinstance(original[k], str))
                    for row, original in zip(exported, expected)):
                raise ValueError('CSV export changed original M1 fields')
        verify_hashes({**hashes, **source_hashes})
        summary.update(inputs_unchanged=True, selection_verified=True, csv_roundtrip_verified=True,
                       total_seconds=time.perf_counter()-started)
        write_json(folder/'metrics/summary.json', summary)
        report = ['# Reference candidate filtering', '',
            f'Source: `{cfg["source_run"]}`; tau_s={cfg["tau_s_px"]:g} analysis px = {cfg["tau_s_px"]*frame["gsd_m"]:g} m.',
            f'Candidates: **{len(records)} -> {len(kept)}**; reduction **{summary["reduction_percent"]:.3f}%**.',
            f'Largest component: {summary["largest_cluster_size"]} members; chained components: {summary["chained_cluster_count"]}.',
            f'Maximum component diameter: {summary["max_cluster_diameter_px"]:.3f} px / {summary["max_cluster_diameter_m"]:.3f} m.',
            f'Maximum distance to medoid: {summary["max_distance_to_medoid_px"]:.3f} px / {summary["max_distance_to_medoid_m"]:.3f} m.', '',
            'This selection precedes descriptor support checks. Original IDs/coordinates/sites are preserved.',
            'Connected components can chain beyond tau_s; the threshold does not bound component diameter.',
            'The input GVD is sampled numerical geometry at 0.20 m/px, not certified exhaustive/native-resolution geometry.',
            'No descriptors, matching, query processing or geographic accuracy evaluation were performed.', '',
            '[Before / after](../figures/before_after.png) | [Largest component](../figures/largest_component.png)', '']
        (folder/'metrics/report.md').write_text('\n'.join(report), encoding='utf-8')
        progress('Finished: all inputs and execution sources unchanged; exports verified')
    artifacts = {p.relative_to(folder).as_posix(): sha(p) for category in CATEGORIES if category != 'cache'
                 for p in sorted((folder/category).rglob('*')) if p.is_file()}
    write_json(folder/'metadata/manifest.json', dict(complete=True, artifacts=artifacts,
        input_sha256=hashes, source_sha256=source_hashes, cache_excluded=True,
        source_run=cfg['source_run'], query_ground_truth_read=False))
    return summary
