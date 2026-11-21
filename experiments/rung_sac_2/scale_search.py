"""Rung Sac demo 2: localize the 14 queries with the scale search of `rung_sac.scale_search`, no GPS.

Same method as the 48-query run (`rung_sac/SCALE_SEARCH.md`): each query is rotated north-up by its
own FlightYawDegree, resampled at the 15 fixed multiples (0.65-1.00) of the EXIF footprint, and at
every multiple Algorithm 1 compares its CC medoid descriptors with the image R database
(default tau_s = 20 px, R = 80 px; other pairs with --tau / --radius; weights 1 / 0.5). The query keeps the (multiple, query vertex, database
vertex) with the smallest D_W. Positions: the matched database vertex, and the estimated image
centre (database vertex minus the query vertex's offset from the query centre). The per-scale
results are frozen with SHA-256 before the camera GPS is read.

Differences from `rung_sac.scale_search`, none in the method: the query count comes from the folder
(14), outputs go under `rung_sac_2/runs/localization/`, and scoring is against the camera GPS only,
because demo 2 has no NCC registration or calibration.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from itertools import repeat
import json
from pathlib import Path
import subprocess
from time import perf_counter

import numpy as np

from core.common import read_json, write_json
from experiments.rung_sac.audit_query_support import read_metadata
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.common import LAMBDA_A, LAMBDA_G, gps_positions, load_reference, read_csv, write_csv
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, ReferenceGrid
from experiments.rung_sac.scale_search import MULTIPLES, POSITIONS, best_per_query, positions, search_one
from experiments.rung_sac.vertex_localization import to_work

statistics = import_module('experiments.hcmut_feature 4.src.m3_metrics').statistics

HERE = Path(__file__).resolve().parent
TAU, RADIUS = 20, 80  # Rung Sac default (AGENTS.md); other pairs with --tau / --radius
DATABASES = HERE / 'runs/database/run'
RUNS_ROOT = HERE / 'runs' / 'localization'
WORKERS = 8


def read_exif(folder):
    """Same exiftool read as `rung_sac.exif_calibration.read_exif`, without the fixed 48-image count."""
    result = subprocess.run(
        ['exiftool', '-j', '-n', '-ext', 'JPG', '-FileName', '-ImageWidth', '-ImageHeight', '-FOV',
         '-RelativeAltitude', '-GimbalYawDegree', '-FlightYawDegree', str(folder)],
        check=True, capture_output=True, encoding='utf-8')
    keys = ('FOV', 'RelativeAltitude', 'GimbalYawDegree', 'FlightYawDegree')
    return [row | {key: float(row[key]) for key in keys} for row in json.loads(result.stdout)]


def verify_freeze(run):
    manifest = read_json(run / 'prediction_manifest.json')
    inference = run / 'inference'
    artifacts = {path.relative_to(inference).as_posix(): sha256(path)
                 for path in inference.rglob('*') if path.is_file()}
    images = {row['image'] for row in read_csv(inference / 'per_scale.csv')}
    if manifest['artifacts'] != artifacts or manifest['query_count'] != len(images):
        raise ValueError('Frozen inference files or query count disagree with the manifest')
    return manifest


def infer(args):
    started = perf_counter()
    image_hash = sha256(args.reference)
    (reference, config, _), summary = load_reference(args.database, args.tau, image_hash, args.radius)
    metadata = read_metadata(args.queries)
    exif = {row['FileName']: row for row in read_exif(args.queries)}
    names = [Path(row['SourceFile']).name for row in metadata]
    if len(set(names)) != len(names) or set(names) != set(exif):
        raise ValueError('The two metadata reads disagree on the query images')
    width = metadata[0]['File:ImageWidth']
    exif_width_m = float(np.median([2 * row['RelativeAltitude'] * np.tan(np.radians(row['FOV']) / 2)
                                    for row in exif.values()]))
    exif_factor = exif_width_m / ANALYSIS_GSD_M / width
    cache = RUNS_ROOT / 'scale_search' / 'raw_vertices'
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        found = list(pool.map(search_one, metadata, [exif[n]['FlightYawDegree'] for n in names],
                              repeat(exif_factor), repeat(reference), repeat(config), repeat(cache)))
    rows = [row for result, _ in found for row in result]
    run = create_run(RUNS_ROOT / f'scale_search_{args.database.name}')
    inference = run / 'inference'
    inference.mkdir()
    write_csv(inference / 'per_scale.csv', rows, sorted({k for row in rows for k in row},
                                                         key=lambda k: (k != 'image', k != 'multiple', k)))
    write_json(inference / 'config.json', dict(
        tau_s_px=args.tau, radius_px=args.radius, weights=[LAMBDA_G, LAMBDA_A], descriptor=config,
        multiples=MULTIPLES.tolist(), exif_width_m=exif_width_m, exif_px_per_native_px=exif_factor,
        rotation='360 - FlightYawDegree per image', method='rung_sac.scale_search.search_one',
        reference_sha256=image_hash, database=str(args.database), database_vertices=len(reference['centers_px']),
        database_artifact_sha256=summary['artifact_sha256'], grid=summary['grid'],
        query_seconds={Path(m['SourceFile']).name: s for m, (_, s) in zip(metadata, found)}))
    write_json(run / 'prediction_manifest.json', dict(
        query_count=len(names), gps_position_read=False, registration_read=False,
        inference_wall_seconds=perf_counter() - started,
        artifacts={path.relative_to(inference).as_posix(): sha256(path)
                   for path in sorted(inference.rglob('*')) if path.is_file()}))
    verify_freeze(run)
    return run


def evaluate(run, args):
    verify_freeze(run)  # predictions are fixed before the GPS is read
    config = read_json(run / 'inference' / 'config.json')
    grid = ReferenceGrid(**config['grid'])
    spacing = np.asarray(grid.analysis_spacing_m)
    database = Path(config['database'])
    (reference, _, _), _ = load_reference(database, config['tau_s_px'], config['reference_sha256'], config['radius_px'])
    centers = reference['centers_px']
    types = {int(r['candidate_id']): r['candidate_type']
             for r in read_csv(database / 'database' / 'reference_candidates.csv')}
    ids = reference['candidate_ids'].tolist()
    rows = read_csv(run / 'inference' / 'per_scale.csv')
    names = sorted({row['image'] for row in rows})
    gps = gps_positions(args.queries, set(names))
    truth = {n: to_work(grid, gps[n]) for n in names}
    w, h = grid.analysis_size_wh

    selections = {'search': best_per_query(rows)}
    for multiple in config['multiples']:
        selections[f'{multiple:.3f}'] = best_per_query([r for r in rows if float(r['multiple']) == multiple])
    errors = {}
    for label, best in selections.items():
        for position in POSITIONS:
            errors[label, position] = {
                n: float(np.linalg.norm((positions(best[n], centers)[position] - truth[n]) * spacing))
                if n in best else float('inf') for n in names}

    per_query = []
    for n in names:
        best = selections['search'].get(n)
        medoids = {float(r['multiple']): int(r['medoids']) for r in rows if r['image'] == n}
        nearest = np.linalg.norm((centers - truth[n]) * spacing, axis=1)
        out = dict(image=n, gps_x_work_px=truth[n][0], gps_y_work_px=truth[n][1],
                   gps_inside_image_r=bool(0 <= truth[n][0] <= w and 0 <= truth[n][1] <= h),
                   nearest_database_vertex_m=float(nearest.min()),
                   medoids_min=min(medoids.values()), medoids_max=max(medoids.values()),
                   chosen_multiple=float(best['multiple']) if best else float('nan'),
                   distance=float(best['distance']) if best else float('nan'),
                   reference_id=ids[int(best['reference'])] if best else '',
                   reference_type=types[ids[int(best['reference'])]] if best else '')
        for position in POSITIONS:
            out[f'search_{position}_vs_gps_m'] = errors['search', position][n]
        per_query.append(out)

    metrics = {f'{label}|{position}': statistics([e[n] for n in names]) for (label, position), e in errors.items()}
    output = create_run(run / 'evaluation')
    write_csv(output / 'per_query.csv', per_query, list(per_query[0]))
    write_json(output / 'metrics.json', metrics)
    (output / 'report.md').write_text(report(metrics, per_query, config), encoding='utf-8')
    return output


def row_text(label, m):
    n = m['query_count']
    hits = ' | '.join(f'{m["success_at_m"][t]["count"]}/{n}' for t in ('10', '20', '50'))
    stats = ' | '.join('inf' if m['all_queries'][k] == 'inf' else f'{m["all_queries"][k]:.2f}'
                       for k in ('mean_m', 'median_m', 'p90_m', 'max_m'))
    return f'| {label} | {hits} | {stats} |'


def report(metrics, per_query, config):
    n = len(per_query)
    head = '| {} | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |\n|---|---:|---:|---:|---:|---:|---:|---:|'
    lines = [f'# Rung Sac demo 2: {n} queries, compass yaw and a scale search, no GPS', '',
             f'Database `{config["database"]}` ({config["database_vertices"]} vertices); tau_s = {config["tau_s_px"]} px, '
             f'R = {config["radius_px"]} px, weights {LAMBDA_G:g} / {LAMBDA_A:g}. Rotation: 360 - FlightYawDegree of each image. '
             f'Scale multiples of the EXIF footprint ({config["exif_width_m"]:.2f} m wide): '
             f'{", ".join(f"{m:g}" for m in config["multiples"])}. Errors are horizontal distances in metres '
             'against the camera GPS.', '']
    for position, place in (('center', 'Estimated image centre'), ('vertex', 'Matched database vertex')):
        lines += [f'## {place}', '', head.format('Scale'),
                  row_text('**Search over all multiples (smallest D_W)**', metrics[f'search|{position}'])]
        lines += [row_text(f'Fixed {float(m):.3f} (sensitivity only)', metrics[f'{m:.3f}|{position}'])
                  for m in config['multiples']]
        lines.append('')
    lines += ['## Per query', '', '| Image | Chosen multiple | D_W | Matched vertex (type) | Medoids (min-max) | '
              'Centre error (m) | Vertex error (m) | Nearest DB vertex to GPS (m) |',
              '|---|---:|---:|---|---:|---:|---:|---:|']
    for r in per_query:
        lines.append(f'| {r["image"]} | {r["chosen_multiple"]:.3f} | {r["distance"]:.4g} | '
                     f'{r["reference_id"]} ({r["reference_type"]}) | {r["medoids_min"]}-{r["medoids_max"]} | '
                     f'{r["search_center_vs_gps_m"]:.2f} | {r["search_vertex_vs_gps_m"]:.2f} | '
                     f'{r["nearest_database_vertex_m"]:.2f} |')
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('queries', 'reference'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    parser.add_argument('--tau', type=int, default=TAU, help='tau_s in working pixels')
    parser.add_argument('--radius', type=int, default=RADIUS, help='descriptor radius R in working pixels')
    parser.add_argument('--database', type=lambda path: Path(path).resolve(),
                        help='default: runs/database/run/tau_s_<tau>px_R_<radius>px')
    parser.add_argument('--run', type=lambda path: Path(path).resolve(), help='score an existing frozen run')
    args = parser.parse_args()
    args.database = args.database or DATABASES / f'tau_s_{args.tau}px_R_{args.radius}px'
    try:
        run = args.run or infer(args)
        print(f'Frozen predictions: {run}')
        print(f'Evaluation: {evaluate(run, args)}')
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Scale search failed: {exc}\n')


if __name__ == '__main__':
    main()
