"""Localize the 48 Rung Sac queries with no GPS: compass yaw for the rotation, a scale search for the size.

Each query is rotated north-up by its own DJI FlightYawDegree and resampled at fixed multiples
of the EXIF footprint (altitude and FOV). At every multiple, Algorithm 1 compares its CC medoid
descriptors with the 275 image R vertices; the query keeps the (scale, query vertex, database
vertex) with the smallest D_W over all multiples. The scale range is fixed before any scoring.

Positions follow `vertex_localization`: the matched database vertex, and the estimated image
centre (database vertex minus the query vertex's offset from the query centre). Every
per-scale result is frozen with SHA-256 before GPS or registration is read, so the evaluation
also reports each multiple used alone, as a sensitivity curve.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path
import subprocess
from time import perf_counter

import numpy as np

from core.common import read_json, write_json
from experiments.rung_sac.audit_query_support import load_query, read_metadata
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.common import (LAMBDA_A, LAMBDA_G, QUERY_COUNT, RUNS_ROOT, gps_positions,
                                         load_reference, read_csv, verify_freeze, write_csv)
from experiments.rung_sac.crop_gallery import describe_image
from experiments.rung_sac.crop_retrieval import distances
from experiments.rung_sac.exif_calibration import north_up_angle, read_exif
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, ReferenceGrid
from experiments.rung_sac.vertex_localization import DEFAULT_DATABASE, TAU, statistics, to_work

MULTIPLES = np.round(np.arange(.65, 1.0001, .025), 3)  # times the EXIF footprint; fixed a priori
POSITIONS = ('vertex', 'center')
TRUTHS = ('gps', 'registered')


def search_one(row, yaw, exif_factor, reference, config, cache_root):
    """Best pair of one query at every multiple; positions in working lower-left pixels."""
    started = perf_counter()
    image = Path(row['SourceFile']).name
    geometry = dict(native_size_wh=[row['File:ImageWidth'], row['File:ImageHeight']],
                    angle_ccw_deg=north_up_angle(yaw))
    results = []
    for multiple in MULTIPLES:
        rgb, valid, _, _ = load_query(row, geometry | dict(px_per_native_px=float(multiple * exif_factor)))
        query = describe_image(rgb, valid, config, cache_root)
        out = dict(image=image, multiple=float(multiple), failure=query['failure'] or '',
                   medoids=int(query['medoid'].sum()))
        if out['medoids']:
            d = distances({key: query[key][query['medoid']] for key in ('W_geom', 'W_app')}, reference, config)
            q, r = np.unravel_index(d.argmin(), d.shape)
            offset = query['xy'][query['medoid']][q]
            out.update(distance=float(d[q, r]), reference=int(r),
                       offset_x_px=float(offset[0]), offset_y_px=float(offset[1]))
        results.append(out)
    return results, perf_counter() - started


def best_per_query(rows):
    """The row with the smallest D_W of each image; images with no match are left out."""
    best = {}
    for row in rows:
        if row.get('distance') not in (None, '') and (
                row['image'] not in best or float(row['distance']) < float(best[row['image']]['distance'])):
            best[row['image']] = row
    return best


def positions(row, centers):
    vertex = centers[int(row['reference'])]
    return dict(vertex=vertex, center=vertex - [float(row['offset_x_px']), float(row['offset_y_px'])])


def infer(args):
    started = perf_counter()
    image_hash = sha256(args.reference)
    (reference, config, _), summary = load_reference(args.database, TAU, image_hash)
    metadata = read_metadata(args.queries)
    exif = {row['FileName']: row for row in read_exif(args.queries)}
    names = [Path(row['SourceFile']).name for row in metadata]
    if len(set(names)) != QUERY_COUNT or set(names) != set(exif):
        raise ValueError(f'Expected the same {QUERY_COUNT} queries in both metadata reads')
    width = metadata[0]['File:ImageWidth']
    exif_width_m = float(np.median([2 * row['RelativeAltitude'] * np.tan(np.radians(row['FOV']) / 2)
                                    for row in exif.values()]))
    exif_factor = exif_width_m / ANALYSIS_GSD_M / width
    cache = RUNS_ROOT / 'scale_search' / 'raw_vertices'
    with ProcessPoolExecutor(max_workers=4) as pool:
        found = list(pool.map(search_one, metadata, [exif[n]['FlightYawDegree'] for n in names],
                              repeat(exif_factor), repeat(reference), repeat(config), repeat(cache)))
    rows = [row for result, _ in found for row in result]
    run = create_run(RUNS_ROOT / f'scale_search_{args.database.parent.name}')
    inference = run / 'inference'
    inference.mkdir()
    write_csv(inference / 'per_scale.csv', rows, sorted({k for row in rows for k in row},
                                                         key=lambda k: (k != 'image', k != 'multiple', k)))
    write_json(inference / 'config.json', dict(
        tau_s_px=TAU, weights=[LAMBDA_G, LAMBDA_A], descriptor=config, multiples=MULTIPLES.tolist(),
        exif_width_m=exif_width_m, exif_px_per_native_px=exif_factor, rotation='360 - FlightYawDegree per image',
        reference_sha256=image_hash, database=str(args.database), database_vertices=len(reference['centers_px']),
        database_artifact_sha256=summary['artifact_sha256'], grid=summary['grid'],
        query_seconds={Path(m['SourceFile']).name: s for m, (_, s) in zip(metadata, found)}))
    write_json(run / 'prediction_manifest.json', dict(
        query_count=QUERY_COUNT, gps_position_read=False, registration_read=False,
        inference_wall_seconds=perf_counter() - started,
        artifacts={path.relative_to(inference).as_posix(): sha256(path)
                   for path in sorted(inference.rglob('*')) if path.is_file()}))
    verify_freeze(run)
    return run


def score(chosen, truth, spacing):
    """Errors in metres for every image; an image with no match counts as infinite."""
    return {name: float(np.linalg.norm((chosen[name] - truth[name]) * spacing)) if name in chosen else float('inf')
            for name in truth}


def evaluate(run, args):
    verify_freeze(run)  # predictions are fixed before GPS and registration are read
    config = read_json(run / 'inference' / 'config.json')
    grid = ReferenceGrid(**config['grid'])
    spacing = np.asarray(grid.analysis_spacing_m)
    (reference, _, _), _ = load_reference(Path(config['database']), TAU, config['reference_sha256'])
    centers = reference['centers_px']
    rows = read_csv(run / 'inference' / 'per_scale.csv')
    names = {row['image'] for row in rows}
    gps = gps_positions(args.queries, names)
    registered = {row['image']: row for row in read_csv(args.registration)}
    calibration_images = set(read_json(args.calibration)['calibration_images'])
    truth = dict(gps={n: to_work(grid, gps[n]) for n in names},
                 registered={n: np.array([float(registered[n][k]) for k in ('center_x_work_px', 'center_y_work_px')])
                             for n in names})

    selections = {'search': best_per_query(rows)}
    for multiple in config['multiples']:
        selections[f'{multiple:.3f}'] = best_per_query([r for r in rows if float(r['multiple']) == multiple])
    errors = {}
    for label, best in selections.items():
        for position in POSITIONS:
            chosen = {name: positions(row, centers)[position] for name, row in best.items()}
            for target in TRUTHS:
                errors[label, position, target] = score(chosen, truth[target], spacing)

    per_query = []
    for name in sorted(names):
        best = selections['search'].get(name)
        out = dict(image=name, calibration_image=name in calibration_images,
                   chosen_multiple=float(best['multiple']) if best else float('nan'),
                   registered_multiple=float(registered[name]['scale']))
        for position in POSITIONS:
            for target in TRUTHS:
                out[f'search_{position}_vs_{target}_m'] = errors['search', position, target][name]
        per_query.append(out)

    metrics = {}
    for subset, pick in (('all', lambda n: True), ('held_out', lambda n: n not in calibration_images)):
        chosen_names = sorted(n for n in names if pick(n))
        metrics[subset] = {f'{label}|{position}|{target}': statistics([e[n] for n in chosen_names])
                           for (label, position, target), e in errors.items()}
    output = create_run(run / 'evaluation')
    write_csv(output / 'per_query.csv', per_query, list(per_query[0]))
    write_json(output / 'metrics.json', metrics)
    (output / 'report.md').write_text(report(metrics, per_query, config), encoding='utf-8')
    return output


def row_text(label, m):
    n = m['query_count']
    hits = ' | '.join(f'{m["success_at_m"][t]["count"]}/{n}' for t in ('10', '20', '50'))
    stats = ' | '.join('inf' if m['all_queries'][k] == 'inf' else f'{m["all_queries"][k]:.2f}'
                       for k in ('median_m', 'p90_m'))
    return f'| {label} | {hits} | {stats} |'


def report(metrics, per_query, config):
    head = '| {} | <= 10 m | <= 20 m | <= 50 m | Median (m) | P90 (m) |\n|---|---:|---:|---:|---:|---:|'
    chosen = np.array([r['chosen_multiple'] for r in per_query])
    true = np.array([r['registered_multiple'] for r in per_query])
    ok = np.isfinite(chosen)
    lines = ['# Rung Sac: 48 queries, compass yaw and a scale search, no GPS', '',
             f'Database `{config["database"]}`; tau_s = {TAU} px, R = 80 px, weights {LAMBDA_G:g} / {LAMBDA_A:g}. '
             f'Rotation: 360 - FlightYawDegree of each image. Scale multiples of the EXIF footprint '
             f'({config["exif_width_m"]:.2f} m wide): {", ".join(f"{m:g}" for m in config["multiples"])}. '
             'Errors are horizontal distances in metres.', '']
    for subset, title in (('all', 'All 48 queries'), ('held_out', 'Queries not used for calibration')):
        for position, place in (('center', 'estimated image centre'), ('vertex', 'matched vertex')):
            for target, against in (('gps', 'camera GPS'), ('registered', 'registered image centre')):
                lines += [f'## {title}: {place}, against {against}', '', head.format('Scale'),
                          row_text('**Search over all multiples (smallest D_W)**',
                                   metrics[subset][f'search|{position}|{target}'])]
                lines += [row_text(f'Fixed {float(m):.3f} (sensitivity only)', metrics[subset][f'{m:.3f}|{position}|{target}'])
                          for m in config['multiples']]
                lines.append('')
    lines += ['## Chosen multiple against the registered multiple', '',
              f'Queries with a match: {ok.sum()}/{len(per_query)}. '
              f'Median absolute difference: {np.median(np.abs(chosen[ok] - true[ok])):.3f}; '
              f'within 0.05: {(np.abs(chosen[ok] - true[ok]) <= .05).sum()}/{ok.sum()}. '
              f'Registered multiples range {true.min():.2f} - {true.max():.2f}.', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('queries', 'reference', 'registration', 'calibration'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    parser.add_argument('--database', type=lambda path: Path(path).resolve(), default=DEFAULT_DATABASE)
    parser.add_argument('--run', type=lambda path: Path(path).resolve(), help='score an existing frozen run')
    args = parser.parse_args()
    try:
        run = args.run or infer(args)
        print(f'Frozen predictions: {run}')
        print(f'Evaluation: {evaluate(run, args)}')
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Scale search failed: {exc}\n')


if __name__ == '__main__':
    main()
