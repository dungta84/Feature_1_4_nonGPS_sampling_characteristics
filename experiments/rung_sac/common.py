"""Helpers shared by the Rung Sac scripts: CSV files, database loading, frozen runs and camera GPS.

Moved here on 2026-11-16 from `localize_queries.py` and `evaluate_localization.py`, which now
live in `old_pipeline/`. Only the `legacy` baseline row of `crop_retrieval.py` still imports that pipeline.
"""

import csv
import json
from pathlib import Path
import subprocess

import numpy as np

from core.common import descriptor_config, read_json
from experiments.rung_sac.audit_query_support import RADIUS_PX
from experiments.rung_sac.build_database import ROOT, database, sha256
from experiments.rung_sac.reference_grid import ReferenceGrid

LAMBDA_G, LAMBDA_A = 1.0, 0.5  # Rung Sac default weights (AGENTS.md)
QUERY_COUNT = 48
RUNS_ROOT = ROOT / 'experiments/rung_sac/runs/localization'


def write_csv(path, rows, fields):
    with path.open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def load_reference(run, tau, source_hash, radius=RADIUS_PX):
    summary = read_json(run / 'summary.json')
    config = descriptor_config(tau, radius)
    if (summary['status'] != 'ready' or summary['source_sha256'] != source_hash
            or summary['config'] != config
            or any(sha256(run / name) != value for name, value in summary['artifact_sha256'].items())):
        raise ValueError(f'Reference database does not match the verified tau={tau} run')
    arrays, meta = database.load_database(run / 'database', expected_config=config)
    if meta['count'] != summary['descriptor_count'] or meta['source_sha256'] != source_hash:
        raise ValueError(f'Reference database metadata disagrees with summary for tau={tau}')
    grid = ReferenceGrid(**summary['grid'])
    native = grid.analysis_to_native(arrays['centers_px'])
    lon_lat = grid.native_to_lon_lat(native)
    rows = read_csv(run / 'candidate_coordinates.csv')
    if ([int(row['candidate_id']) for row in rows] != arrays['candidate_ids'].tolist()
            or not np.array_equal(native, [[float(row[k]) for k in ('native_col_px', 'native_row_px')] for row in rows])
            or not np.array_equal(lon_lat, [[float(row[k]) for k in ('longitude_deg', 'latitude_deg')] for row in rows])):
        raise ValueError(f'Reference coordinate table disagrees with tau={tau} database')
    geo = {
        int(ident): dict(reference_id=int(ident), work_ll_px=center.tolist(),
                         orthomosaic_ul_px=xy.tolist(), wgs84_lon_lat=coord.tolist())
        for ident, center, xy, coord in zip(arrays['candidate_ids'], arrays['centers_px'], native, lon_lat)
    }
    return (arrays, config, geo), summary


def verify_freeze(run):
    manifest = read_json(run / 'prediction_manifest.json')
    inference = run / 'inference'
    artifacts = {path.relative_to(inference).as_posix(): sha256(path)
                 for path in inference.rglob('*') if path.is_file()}
    if manifest['artifacts'] != artifacts or manifest['query_count'] != QUERY_COUNT:
        raise ValueError('Frozen inference files or query count disagree with the manifest')
    return manifest


def gps_positions(folder, expected_names):
    result = subprocess.run(
        ['exiftool', '-j', '-n', '-G1', '-ext', 'JPG', '-Composite:GPSLongitude',
         '-Composite:GPSLatitude', str(folder)], check=True, capture_output=True, encoding='utf-8')
    rows = json.loads(result.stdout)
    positions = {Path(row['SourceFile']).name: np.array(
        [row['Composite:GPSLongitude'], row['Composite:GPSLatitude']], dtype=float) for row in rows}
    if (len(rows) != len(expected_names) or set(positions) != expected_names
            or any(not np.isfinite(p).all() or (np.abs(p) > [180, 90]).any() for p in positions.values())):
        raise ValueError('Expected one valid WGS 84 camera GPS position for every frozen query')
    return positions
