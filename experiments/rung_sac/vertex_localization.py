"""Localize the 48 Rung Sac queries against the image R vertex database and score the errors in metres.

Algorithm 1 picks the closest (query vertex, database vertex) pair by D_W. Three ways to turn it
into a position, all frozen with SHA-256 before any GPS or registration is read:

  legacy_vertex       the first pipeline: EXIF scale, four rotations; position = matched database vertex
  calibrated_vertex   calibrated query (scale 0.775, angle 190.95 deg); position = matched database vertex
  calibrated_center   same pair; position = database vertex minus the query vertex's offset from the
                      image centre, i.e. an estimate of the query centre

Each position is scored against the camera GPS (the first pipeline's proxy) and against the
registered image centre. A vertex position is not the image centre, so the *_vertex rows carry
the vertex's distance from the centre (up to ~50 m) as error.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from itertools import repeat
from pathlib import Path
import subprocess
from time import perf_counter

import numpy as np

from core.common import read_json, write_json
from experiments.rung_sac.audit_query_support import load_query, prepare_query, read_metadata
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.common import (LAMBDA_A, LAMBDA_G, QUERY_COUNT, ROOT, RUNS_ROOT, gps_positions,
                                         load_reference, read_csv, verify_freeze, write_csv)
from experiments.rung_sac.crop_gallery import describe_image
from experiments.rung_sac.crop_retrieval import distances
from experiments.rung_sac.old_pipeline.localize_queries import describe_orientations
from experiments.rung_sac.reference_grid import ReferenceGrid

statistics = import_module('experiments.hcmut_feature 4.src.m3_metrics').statistics
TAU = 20
DEFAULT_DATABASE = ROOT / 'experiments/rung_sac/runs/database/tau_s_20px_R_80px_valid_otsu/run'
METHODS = ('legacy_vertex', 'calibrated_vertex', 'calibrated_center')
TRUTHS = ('gps', 'registered')
LABELS = dict(legacy_vertex='First pipeline (EXIF scale, 4 rotations), matched vertex',
              calibrated_vertex='Calibrated query, matched vertex',
              calibrated_center='Calibrated query, estimated image centre',
              gps='camera GPS', registered='registered image centre')


def localize(row, calibration, reference, config, cache_root):
    """Best pairs of one query; positions in working lower-left pixels."""
    started = perf_counter()
    rgb, supported, _ = prepare_query(row)
    legacy = (np.inf, None)
    for arrays in describe_orientations(rgb, supported, {TAU: (None, config, None)})[TAU].values():
        if len(arrays['candidate_ids']):
            d = distances(arrays, reference, config)
            if d.min() < legacy[0]:
                legacy = (float(d.min()), int(np.unravel_index(d.argmin(), d.shape)[1]))
    rgb, valid, _, _ = load_query(row, calibration)
    query = describe_image(rgb, valid, config, cache_root)
    medoid = {key: query[key][query['medoid']] for key in ('W_geom', 'W_app')}
    result = dict(image=Path(row['SourceFile']).name, failure=query['failure'], medoids=int(query['medoid'].sum()))
    if legacy[1] is not None:
        result.update(legacy_distance=legacy[0], legacy_reference=legacy[1])
    if len(medoid['W_geom']):
        d = distances(medoid, reference, config)
        q, r = np.unravel_index(d.argmin(), d.shape)
        offset = query['xy'][query['medoid']][q]
        result.update(calibrated_distance=float(d[q, r]), calibrated_reference=int(r),
                      query_offset_x_px=float(offset[0]), query_offset_y_px=float(offset[1]))
    return result | dict(seconds=perf_counter() - started)


def infer(args):
    started = perf_counter()
    calibration = read_json(args.calibration)
    image_hash = sha256(args.reference)
    if calibration['reference_sha256'] != image_hash:
        raise ValueError('Calibration was made on another reference image')
    (reference, config, _), summary = load_reference(args.database, TAU, image_hash)
    metadata = read_metadata(args.queries)
    if len({Path(row['SourceFile']).name for row in metadata}) != QUERY_COUNT:
        raise ValueError(f'Expected {QUERY_COUNT} distinct queries')
    root = RUNS_ROOT / f'vertex_localization_{args.database.parent.name}'
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(localize, metadata, repeat(calibration), repeat(reference), repeat(config),
                             repeat(RUNS_ROOT / 'tile_retrieval' / 'raw_vertices')))
    centers = reference['centers_px']
    for row in rows:  # positions only from the frozen pairs; no GPS or registration is read here
        for method, key in (('legacy_vertex', 'legacy_reference'), ('calibrated_vertex', 'calibrated_reference')):
            x, y = centers[row[key]] if key in row else (np.nan, np.nan)
            row.update({f'{method}_x_px': float(x), f'{method}_y_px': float(y)})
        if 'calibrated_reference' in row:
            row['calibrated_center_x_px'] = row['calibrated_vertex_x_px'] - row['query_offset_x_px']
            row['calibrated_center_y_px'] = row['calibrated_vertex_y_px'] - row['query_offset_y_px']
    run = create_run(root)
    inference = run / 'inference'
    inference.mkdir()
    fields = sorted({key for row in rows for key in row}, key=lambda k: (k != 'image', k))
    write_csv(inference / 'predictions.csv', rows, fields)
    write_json(inference / 'config.json', dict(
        tau_s_px=TAU, weights=[LAMBDA_G, LAMBDA_A], descriptor=config, calibration=calibration,
        reference_sha256=image_hash, database=str(args.database.relative_to(ROOT)),
        database_vertices=len(centers), database_artifact_sha256=summary['artifact_sha256'], grid=summary['grid']))
    write_json(run / 'prediction_manifest.json', dict(
        query_count=QUERY_COUNT, gps_position_read=False, inference_wall_seconds=perf_counter() - started,
        artifacts={path.relative_to(inference).as_posix(): sha256(path)
                   for path in sorted(inference.rglob('*')) if path.is_file()}))
    verify_freeze(run)
    return run


def to_work(grid, lon_lat):
    native = grid.lon_lat_to_native(lon_lat)
    work = native * np.asarray(grid.analysis_size_wh) / grid.native_size_wh
    return np.array([work[0], grid.analysis_size_wh[1] - work[1]])


def evaluate(run, args):
    verify_freeze(run)  # predictions are fixed before GPS and registration are read
    config = read_json(run / 'inference' / 'config.json')
    grid = ReferenceGrid(**config['grid'])
    spacing = np.asarray(grid.analysis_spacing_m)
    rows = read_csv(run / 'inference' / 'predictions.csv')
    names = {row['image'] for row in rows}
    gps = gps_positions(args.queries, names)
    registered = {row['image']: row for row in read_csv(args.registration)}
    calibration_images = set(config['calibration']['calibration_images'])
    per_query = []
    for row in rows:
        truth = dict(gps=to_work(grid, gps[row['image']]),
                     registered=np.array([float(registered[row['image']][k])
                                          for k in ('center_x_work_px', 'center_y_work_px')]))
        out = dict(image=row['image'], calibration_image=row['image'] in calibration_images)
        for method in METHODS:
            position = np.array([float(row[f'{method}_{axis}_px'] or 'nan') for axis in 'xy'])
            for name, target in truth.items():
                error = np.linalg.norm((position - target) * spacing)
                out[f'{method}_vs_{name}_m'] = float(error) if np.isfinite(error) else float('inf')
        out['gps_vs_registered_m'] = float(np.linalg.norm((truth['gps'] - truth['registered']) * spacing))
        per_query.append(out)

    metrics = {}
    for subset, pick in (('all', lambda r: True), ('held_out', lambda r: not r['calibration_image'])):
        chosen = [r for r in per_query if pick(r)]
        metrics[subset] = {f'{method}_vs_{name}': statistics([r[f'{method}_vs_{name}_m'] for r in chosen])
                           | dict(min_m=min(r[f'{method}_vs_{name}_m'] for r in chosen),
                                  min_image=min(chosen, key=lambda r: r[f'{method}_vs_{name}_m'])['image'],
                                  max_image=max(chosen, key=lambda r: r[f'{method}_vs_{name}_m'])['image'])
                           for method in METHODS for name in TRUTHS}
    output = create_run(run / 'evaluation')
    write_csv(output / 'per_query.csv', per_query, list(per_query[0]))
    write_json(output / 'metrics.json', metrics)
    lines = [f'# Rung Sac: 48 queries localized on {config["database_vertices"]} image R vertices', '',
             f'Database `{config["database"]}`; tau_s = {TAU} px, R = 80 px, weights {LAMBDA_G:g} / {LAMBDA_A:g}. '
             'Errors are horizontal distances in metres. Median offset between camera GPS and registered centre: '
             f'{np.median([r["gps_vs_registered_m"] for r in per_query]):.1f} m.']
    for subset, title in (('all', 'All 48 queries'), ('held_out', 'Queries not used for calibration')):
        lines += ['', f'## {title}', '', '| Position | Scored against | <= 10 m | <= 20 m | <= 50 m | Mean (m) | '
                  'Median (m) | P90 (m) | Min (m) | Max (m) |', '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for method in METHODS:
            for name in TRUTHS:
                m = metrics[subset][f'{method}_vs_{name}']
                n = m['query_count']
                hits = [f'{m["success_at_m"][t]["count"]}/{n}' for t in ('10', '20', '50')]
                stats = [m['all_queries'][k] for k in ('mean_m', 'median_m', 'p90_m')]
                lines.append(f'| {LABELS[method]} | {LABELS[name]} | ' + ' | '.join(hits) + ' | '
                             + ' | '.join('inf' if v == 'inf' else f'{v:.2f}' for v in stats)
                             + f' | {m["min_m"]:.1f} ({m["min_image"][:-4]}) | '
                             f'{m["all_queries"]["max_m"] if m["all_queries"]["max_m"] == "inf" else round(m["all_queries"]["max_m"], 1)}'
                             f' ({m["max_image"][:-4]}) |')
    (output / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('queries', 'reference', 'calibration', 'registration'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    parser.add_argument('--database', type=lambda path: Path(path).resolve(), default=DEFAULT_DATABASE)
    args = parser.parse_args()
    try:
        run = infer(args)
        print(f'Frozen predictions: {run}')
        print(f'Evaluation: {evaluate(run, args)}')
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Vertex localization failed: {exc}\n')


if __name__ == '__main__':
    main()
