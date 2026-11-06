"""Freeze Rừng Sác Feature 4 predictions without reading query GPS."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from importlib import import_module
from itertools import repeat
import json
from pathlib import Path
import subprocess
from time import perf_counter

import numpy as np
from PIL import Image

from experiments.algo_1.common import descriptor_config, paper_example_fields, read_json, write_json
from rung_sac.audit_query_support import RADIUS_PX, prepare_query, read_metadata
from rung_sac.build_database import KERNEL_ROOT, MODULES, ROOT, create_run, database, load_config, sha256
from rung_sac.build_database import descriptor, selection
from rung_sac.reference_grid import ANALYSIS_GSD_M, ReferenceGrid


PROTOCOL = read_json(Path(__file__).with_name('localization_R80.json'))
TAUS = tuple(PROTOCOL['taus_px'])
ANGLES = tuple(PROTOCOL['angles_ccw_deg'])
LAMBDA_G, LAMBDA_A, TOP_K = PROTOCOL['lambda_geom'], PROTOCOL['lambda_app'], PROTOCOL['top_k']
QUERY_COUNT = PROTOCOL['query_count']
if PROTOCOL['radius_px'] != RADIUS_PX:
    raise ValueError('Localization protocol radius differs from the query support radius')
RUNS_ROOT = ROOT / 'experiments/algo_1/testing/08_localization/runs/trials/rung_sac'
matching = import_module(f'{KERNEL_ROOT}.' + (
    '07_matching.code.weighted_matching' if '.' in MODULES[0] else 'matching'))
MATCH_FIELDS = ('rank', 'angle_ccw_deg', 'query_id', 'reference_id', 'distance', 'minimum_tie')
CANDIDATE_FIELDS = ('angle_ccw_deg', 'candidate_id', 'x_work_ll_px', 'y_work_ll_px', 'all_zero')


def write_csv(path, rows, fields):
    with path.open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def rotate_query(rgb, centers, angle):
    """Rotate RGB CCW and transform continuous lower-left pixel-edge coordinates."""
    if angle not in ANGLES:
        raise ValueError(f'Unsupported query rotation: {angle}')
    h, w = rgb.shape[:2]
    x, y = centers.T
    rotated_xy = {0: (x, y), 90: (h - y, x), 180: (w - x, h - y), 270: (y, w - x)}
    return np.rot90(rgb, angle // 90), np.column_stack(rotated_xy[angle])


def rank_orientations(orientations, reference, config):
    """Merge per-orientation rankings, retaining every exact minimum even beyond top K."""
    top, minima = [], []
    for angle, query in orientations.items():
        result = matching.rank_candidates(
            query, reference, query_ids=query['candidate_ids'], reference_ids=reference['candidate_ids'],
            lambda_g=LAMBDA_G, lambda_a=LAMBDA_A, query_config=config, reference_config=config, top_k=TOP_K)
        for source, target in ((result['pairs'][:TOP_K], top), (result['tied_minima'], minima)):
            target.extend(dict(angle_ccw_deg=angle, query_id=item['query_id'],
                               reference_id=item['reference_id'], distance=item['distance'])
                          for item in source)
    top.sort(key=lambda row: (row['distance'], row['angle_ccw_deg'], row['query_id'], row['reference_id']))
    if not top:
        return 'no_query_candidates', [], []
    tied = [row for row in minima if row['distance'] == top[0]['distance']]
    return ('matched' if len(tied) == 1 else 'ambiguous'), top[:TOP_K], tied


def describe_orientations(rgb, supported, refs):
    selected = {}
    for tau in refs:
        _, assignments = selection.cluster_candidates(supported, tau, ANALYSIS_GSD_M)
        selected[tau] = [row for row in assignments if row['retained']]
    unique = {row['index']: row for rows in selected.values() for row in rows}
    ids = sorted(unique)
    indices = {ident: idx for idx, ident in enumerate(ids)}
    centers = np.array([[unique[i]['x_m'], unique[i]['y_m']] for i in ids]).reshape(-1, 2) / ANALYSIS_GSD_M
    edges = next(iter(refs.values()))[1]['ring_edges_px']
    results = {tau: {} for tau in refs}
    for angle in ANGLES:
        rotated, xy = rotate_query(rgb, centers, angle)
        phi, appearance = paper_example_fields(rotated)
        geom = np.empty((len(ids), 64))
        app = np.empty_like(geom)
        for i, center in enumerate(xy):
            geom[i], app[i], _ = descriptor.compute_integral_descriptor(center, phi, appearance, edges)
        for tau, rows in selected.items():
            selected_ids = np.array([row['index'] for row in rows], dtype=int)
            take = np.array([indices[i] for i in selected_ids], dtype=int)
            results[tau][angle] = dict(candidate_ids=selected_ids, centers_px=xy[take],
                                       W_geom=geom[take], W_app=app[take])
    return results


def save_prediction(folder, base, tau, prep_seconds, oriented, ref, failure, geometry):
    folder.mkdir(parents=True)
    started = perf_counter()
    reference, config, geo = ref
    if failure:
        status, top, tied = 'processing_error', [], []
    else:
        status, top, tied = rank_orientations(oriented, reference, config)
    match_seconds = perf_counter() - started
    matched = top[0] if status == 'matched' else None
    prediction = dict(**base, tau_s_px=tau, radius_px=config['radius_px'], status=status,
                      best_pair=top[0] if top else None, exact_minimum_tie_count=len(tied),
                      predicted_candidate_position=geo[matched['reference_id']] if matched else None,
                      estimated_query_center=None, processing_error=failure)
    candidates = [
        dict(angle_ccw_deg=angle, candidate_id=int(ident), x_work_ll_px=float(x), y_work_ll_px=float(y),
             all_zero=bool(not np.any(block)))
        for angle, arrays in oriented.items()
        for ident, (x, y), block in zip(arrays['candidate_ids'], arrays['centers_px'], arrays['W_geom'])
    ]
    tie_count = len(tied)
    matches = [dict(rank=rank, **row, minimum_tie=rank <= tie_count)
               for rank, row in enumerate(top, 1)]
    matches.extend(dict(rank='', **row, minimum_tie=True) for row in tied if row not in top)
    write_csv(folder / 'matches.csv', matches, MATCH_FIELDS)
    write_csv(folder / 'candidates.csv', candidates, CANDIDATE_FIELDS)
    write_json(folder / 'prediction.json', prediction)
    write_json(folder / 'diagnostics.json', dict(
        query_preprocessing_seconds=prep_seconds, matching_seconds=match_seconds,
        reference_count=len(reference['candidate_ids']), angle_zero_count=len(oriented.get(0, {}).get('candidate_ids', [])),
        angle_zero_nonzero=sum(row['angle_ccw_deg'] == 0 and not row['all_zero'] for row in candidates),
        exact_minimum_tie_count=tie_count, query_geometry=geometry))
    return prediction


def check_query_audit(counts, results, audit, radius):
    image = counts['image']
    if any(counts[key] != int(audit[key]) for key in ('canopy_hulls', 'raw_vertices')):
        raise ValueError(f'Query geometry differs from prior audit: {image}')
    prior_support = int(audit['full_radius_vertices'])
    current_support = counts['full_radius_vertices']
    if radius != RADIUS_PX:
        if (radius - RADIUS_PX) * (current_support - prior_support) > 0:
            raise ValueError(f'Query support is inconsistent with the change in radius: {image}')
        return
    if current_support != prior_support:
        raise ValueError(f'Query support differs from prior audit: {image}')
    for tau, angles in results.items():
        if f'medoids_tau_{tau}' not in audit:
            continue
        blocks = angles[0]['W_geom']
        if (len(blocks) != int(audit[f'medoids_tau_{tau}'])
                or np.any(blocks != 0, axis=1).sum() != int(audit[f'nonzero_tau_{tau}'])):
            raise ValueError(f'Query descriptor counts differ from prior audit: {image}, tau={tau}')


def process_query(metadata, refs, folder, audit):
    image = Path(metadata['SourceFile'])
    target = folder / 'per_query' / image.stem
    base = dict(image=image.name, source_sha256=sha256(image))
    start = perf_counter()
    failure = None
    counts = None
    radius = next(iter(refs.values()))[1]['radius_px']
    try:
        rgb, supported, counts = prepare_query(metadata, radius)
    except (KeyError, OSError, ValueError) as exc:
        failure = str(exc)
        results = {tau: {} for tau in refs}
    else:
        results = describe_orientations(rgb, supported, refs)
        check_query_audit(counts, results, audit, radius)
        target.mkdir(parents=True)
        Image.fromarray(rgb).save(target / 'prepared_rgb.png')
    if sha256(image) != base['source_sha256']:
        raise ValueError(f'Query changed during inference: {image.name}')
    elapsed = perf_counter() - start
    return [save_prediction(target / f'tau_{tau}px', base, tau, elapsed, results[tau], refs[tau], failure, counts)
            for tau in refs]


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


def infer(args):
    image_hash = sha256(args.reference)
    if args.profile is not None:
        if args.database is None or args.db20 is not None or args.db40 is not None:
            raise ValueError('Use --profile with --database only')
        profile, name = load_config(args.profile)
        radius = profile['radius_px']
        sources = {int(profile['tau_s_px']): args.database}
        runs_root = RUNS_ROOT / name
    else:
        if args.db20 is None or args.db40 is None or args.database is not None:
            raise ValueError('Use --db20 and --db40 for the original paired protocol')
        radius = RADIUS_PX
        sources = dict(zip(TAUS, (args.db20, args.db40)))
        runs_root = RUNS_ROOT
    refs, summaries = {}, {}
    for tau, path in sources.items():
        refs[tau], summaries[tau] = load_reference(path, tau, image_hash, radius)
    if args.profile is None and [s['descriptor_count'] for s in summaries.values()] != [217, 124]:
        raise ValueError('Expected the two original reference databases for the paired protocol')
    grid = next(iter(summaries.values()))['grid']
    if any(s['grid'] != grid for s in summaries.values()):
        raise ValueError('Reference grids differ')
    metadata = read_metadata(args.queries)
    audited = {row['image']: row for row in read_csv(args.audit)}
    names = [Path(row['SourceFile']).name for row in metadata]
    if len(names) != QUERY_COUNT or len(set(names)) != QUERY_COUNT or set(names) != audited.keys():
        raise ValueError('Expected the same 48 distinct query images as the prior audit')
    run = create_run(runs_root)
    inference = run / 'inference'
    inference.mkdir()
    write_json(inference / 'config.json', dict(reference_sha256=image_hash, angles_ccw_deg=ANGLES,
        weights=[LAMBDA_G, LAMBDA_A], top_k=TOP_K, taus_px=list(sources), radius_px=radius,
        reference_grid=grid, audit_sha256=sha256(args.audit),
        reference_artifact_sha256={tau: s['artifact_sha256'] for tau, s in summaries.items()}))
    predictions = []
    start = perf_counter()
    with ProcessPoolExecutor(max_workers=4) as pool:
        for index, pair in enumerate(pool.map(process_query, metadata, repeat(refs), repeat(inference),
                                              (audited[name] for name in names)), 1):
            predictions.extend(pair)
            if index % 8 == 0:
                print(f'Processed {index}/{QUERY_COUNT} queries', flush=True)
    if {(r['image'], r['tau_s_px']) for r in predictions} != {(n, t) for n in names for t in sources}:
        raise ValueError('Predictions do not cover the expected query/configuration pairs')
    with (inference / 'predictions.jsonl').open('x', encoding='utf-8') as stream:
        for row in predictions:
            stream.write(json.dumps(row, allow_nan=False) + '\n')
    flat = [row | {k: json.dumps(row[k]) for k in ('best_pair', 'predicted_candidate_position')}
            for row in predictions]
    write_csv(inference / 'predictions.csv', flat, list(flat[0]))
    artifacts = {p.relative_to(inference).as_posix(): sha256(p)
                 for p in sorted(inference.rglob('*')) if p.is_file()}
    write_json(run / 'prediction_manifest.json', dict(query_count=QUERY_COUNT, prediction_count=len(predictions),
               gps_position_read=False, inference_wall_seconds=perf_counter() - start, artifacts=artifacts))
    verify_freeze(run)
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('queries', 'reference', 'audit'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    for key in ('db20', 'db40', 'profile', 'database'):
        parser.add_argument(f'--{key}', type=lambda path: Path(path).resolve())
    try:
        print(f'Frozen predictions: {infer(parser.parse_args())}')
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Inference failed: {exc}\n')


if __name__ == '__main__':
    main()
