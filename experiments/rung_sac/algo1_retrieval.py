"""Algorithm 1 on Rung Sac: every query vertex against every vertex of the image R database.

Top-1 is the database vertex of the pair with the smallest D_W (steps 8-9 of the
manuscript). Lower ranks order the database vertices by their smallest D_W to any query
vertex; `distinct` also skips vertices within DISTINCT_PX of one already ranked.
The rankings are frozen by SHA-256 before the registered footprints are read. A ranked
vertex is correct when a query-sized frame centred on it has IoU >= 0.5 with the query's
registered footprint.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path
from time import perf_counter

import numpy as np
from shapely.geometry import Point

from core.common import read_json, write_json
from experiments.rung_sac.audit_query_support import load_query, read_metadata
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.crop_gallery import describe_image
from experiments.rung_sac.crop_retrieval import BLOCKS, TAU, distances
from experiments.rung_sac.evaluate_retrieval import KS, THRESHOLDS, chance_metrics, iou, ranking_metrics, rectangle
from experiments.rung_sac.localize_queries import (LAMBDA_A, LAMBDA_G, QUERY_COUNT, RUNS_ROOT, load_reference,
                                                   read_csv, verify_freeze, write_csv)
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M

DISTINCT_PX = 100  # 20 m: a new rank must be a different place, not a neighbour of a higher one
ORDERS = ('algo1', 'distinct')
LABELS = dict(algo1='Algorithm 1 (all database vertices)', distinct=f'Algorithm 1, ranks >= {DISTINCT_PX * ANALYSIS_GSD_M:g} m apart',
              chance='Chance (expected)', ceiling='Ceiling (ranked by true IoU)')


def rank(distance):
    """Database columns by their smallest D_W to any query vertex, and the top-1 query vertex."""
    if not distance.size:
        return None, None
    best = distance.min(axis=0)
    order = np.argsort(best, kind='stable')
    return order, int(distance[:, order[0]].argmin())


def distinct_order(order, centers, gap=DISTINCT_PX):
    """`order` with each vertex within `gap` of a higher-ranked kept vertex moved behind the kept ones."""
    kept = []
    for column in order:
        if all(np.linalg.norm(centers[column] - centers[k]) >= gap for k in kept):
            kept.append(column)
    return np.concatenate([kept, [c for c in order if c not in set(kept)]]).astype(int)


def describe(row, calibration, config, cache_root):
    rgb, valid, _, _ = load_query(row, calibration)
    return describe_image(rgb, valid, config, cache_root)


def infer(args, names, metadata, calibration, image_hash):
    (reference, config, _), summary = load_reference(args.database, TAU, image_hash)
    with ProcessPoolExecutor(max_workers=4) as pool:
        queries = list(pool.map(describe, metadata, repeat(calibration), repeat(config),
                                repeat(RUNS_ROOT / 'crop_retrieval' / 'raw_vertices')))
    count = len(reference['candidate_ids'])
    orders = {name: np.tile(np.arange(count), (len(names), 1)) for name in ORDERS}
    rows = []
    for number, (name, query) in enumerate(zip(names, queries)):
        pick = query['medoid']
        order, vertex = rank(distances({k: query[k][pick] for k in BLOCKS}, reference, config))
        if order is not None:
            orders['algo1'][number] = order
            orders['distinct'][number] = distinct_order(order, reference['centers_px'])
        rows.append(dict(image=name, medoids=int(pick.sum()), failure=query['failure'],
                         top_query_x_px=query['xy'][pick][vertex][0] if order is not None else '',
                         top_query_y_px=query['xy'][pick][vertex][1] if order is not None else ''))
    return reference, config, summary, orders, rows


def run(args):
    started = perf_counter()
    calibration = read_json(args.calibration)
    image_hash = sha256(args.reference)
    if calibration['reference_sha256'] != image_hash:
        raise ValueError('Calibration was made on another reference image')
    metadata = read_metadata(args.queries)
    names = [Path(row['SourceFile']).name for row in metadata]
    if len(set(names)) != QUERY_COUNT:
        raise ValueError(f'Expected {QUERY_COUNT} distinct queries')
    reference, config, summary, orders, rows = infer(args, names, metadata, calibration, image_hash)

    output = create_run(RUNS_ROOT / 'algo1_retrieval')
    inference = output / 'inference'
    inference.mkdir()
    np.savez_compressed(inference / 'rankings.npz', candidate_ids=reference['candidate_ids'], **orders)
    write_csv(inference / 'queries.csv', rows, list(rows[0]))
    write_json(inference / 'config.json', dict(
        weights=[LAMBDA_G, LAMBDA_A], descriptor=config, calibration=calibration, reference_sha256=image_hash,
        database=str(args.database), database_artifact_sha256=summary['artifact_sha256'],
        database_veg_threshold=summary.get('veg_threshold'), distinct_px=DISTINCT_PX))
    write_json(output / 'prediction_manifest.json', dict(
        query_count=QUERY_COUNT, gps_position_read=False, inference_wall_seconds=perf_counter() - started,
        artifacts={p.relative_to(inference).as_posix(): sha256(p) for p in sorted(inference.rglob('*')) if p.is_file()}))
    verify_freeze(output)

    # Ground truth is read only after the rankings are frozen.
    truth = read_csv(args.registration)
    if [row['image'] for row in truth] != names or read_json(args.registration.with_name('calibration.json')) != calibration:
        raise ValueError('Registration does not belong to these queries and calibration')
    centers = np.array([[float(r['center_x_work_px']), float(r['center_y_work_px'])] for r in truth])
    footprints = [rectangle(c, float(r['width_px']), float(r['length_px']), float(r['angle_ccw_deg']))
                  for c, r in zip(centers, truth)]
    width = calibration['px_per_native_px'] * calibration['native_size_wh'][0]
    length = calibration['px_per_native_px'] * calibration['native_size_wh'][1]
    vertices = reference['centers_px']
    frames = [rectangle(v, width, length, calibration['angle_ccw_deg']) for v in vertices]
    overlap = np.array([[iou(f, frame) for frame in frames] for f in footprints])
    distance = np.linalg.norm(centers[:, None] - vertices[None], axis=2) * ANALYSIS_GSD_M
    all_orders = dict(orders, ceiling=np.argsort(-overlap, axis=1, kind='stable'))
    held_out = np.array([n not in calibration['calibration_images'] for n in names])
    metrics = {}
    for label, keep in (('all', np.ones(len(names), dtype=bool)), ('held_out', held_out)):
        metrics[label] = {k: ranking_metrics(o[keep], overlap[keep], distance[keep]) for k, o in all_orders.items()}
        metrics[label]['chance'] = chance_metrics(overlap[keep], distance[keep])

    # Error at x*: the matched database vertex against the true map place of the matched query vertex.
    # The query centre implied by the top-1 pair uses only the calibration, never the registration.
    per_query, errors, inside, centre_iou = [], [], 0, []
    for number, (row, t) in enumerate(zip(rows, truth)):
        top = int(orders['algo1'][number][0])
        if row['failure'] or row['top_query_x_px'] == '':
            errors.append(np.inf)
            continue
        angle = np.radians(float(t['angle_ccw_deg']) - calibration['angle_ccw_deg'])
        turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
        place = centers[number] + float(t['scale']) / calibration['scale'] * turn @ [row['top_query_x_px'], row['top_query_y_px']]
        errors.append(float(np.linalg.norm(vertices[top] - place)) * ANALYSIS_GSD_M)
        inside += footprints[number].contains(Point(vertices[top]))
        implied = vertices[top] - [row['top_query_x_px'], row['top_query_y_px']]
        centre_iou.append(iou(footprints[number], rectangle(implied, width, length, calibration['angle_ccw_deg'])))
        relevant = np.flatnonzero(overlap[number, orders['algo1'][number]] >= THRESHOLDS[0])
        per_query.append(dict(image=names[number], calibration_image=not held_out[number],
                              top_vertex_id=int(reference['candidate_ids'][top]), iou_at_1=float(overlap[number, top]),
                              centre_distance_m_at_1=float(distance[number, top]), error_at_x_star_m=errors[-1],
                              implied_centre_iou=centre_iou[-1],
                              first_relevant_rank=int(relevant[0]) + 1 if len(relevant) else ''))
    errors = np.array(errors)
    finite = errors[np.isfinite(errors)]
    x_star = dict(queries=len(finite), mean_m=float(finite.mean()), median_m=float(np.median(finite)),
                  rmse_m=float(np.sqrt((finite ** 2).mean())), top1_inside_footprint=int(inside),
                  implied_centre_iou_mean=float(np.mean(centre_iou)),
                  implied_centre_correct=int((np.array(centre_iou) >= THRESHOLDS[0]).sum()),
                  **{f'within_{t}_m': int((finite <= t).sum()) for t in (5, 10, 20, 50)})

    evaluation = output / 'evaluation'
    evaluation.mkdir()
    write_csv(evaluation / 'per_query.csv', per_query, list(per_query[0]))
    positives = (overlap >= THRESHOLDS[0]).sum(axis=1)
    write_json(evaluation / 'metrics.json', dict(
        metrics=metrics, error_at_x_star=x_star, database_vertices=len(vertices), query_count=len(names),
        relevant_vertices_per_query=dict(min=int(positives.min()), median=float(np.median(positives)), max=int(positives.max())),
        registration_sha256=sha256(args.registration)))
    main = str(THRESHOLDS[0])

    def table(m):
        lines = ['| Method | R(1) | R(5) | R(10) | SDM(1) | SDM(5) | Top-1 IoU | Top-1 without overlap |',
                 '|---|---:|---:|---:|---:|---:|---:|---:|']
        for k in (*ORDERS, 'chance', 'ceiling'):
            r = m[k]
            lines.append(f'| {LABELS[k]} | ' + ' | '.join(f'{100 * r["recall"][main][i]:.1f}' for i in (1, 5, 10))
                         + f' | {100 * r["sdm"][1]:.1f} | {100 * r["sdm"][5]:.1f} | {r["iou_at_1"]:.2f} | {r["disjoint_at_1"]:.3g} |')
        return lines

    lines = [
        '# Rung Sac: Algorithm 1 against the image R database', '',
        f'{len(names)} query images, {len(vertices)} database vertices (database `{args.database.name}` in '
        f'`{args.database.parent.name}`, Otsu threshold {summary.get("veg_threshold") or "whole image"}), '
        f'tau_s = {TAU} px, R = {config["radius_px"]:g} px, weights {LAMBDA_G:g} / {LAMBDA_A:g}. '
        f'A ranked vertex is correct when a query-sized frame centred on it has IoU >= {THRESHOLDS[0]} with the '
        f'registered footprint; each query has {int(positives.min())} to {int(positives.max())} such vertices '
        f'(median {np.median(positives):g}). R and SDM are percentages.', '',
        f'## All {len(names)} query images', '', *table(metrics['all']), '',
        f'## The {int(held_out.sum())} query images not used for calibration', '', *table(metrics['held_out']), '',
        '## Error at x*', '',
        f'Distance from the top-1 database vertex to the true map place of the matched query vertex, over '
        f'{x_star["queries"]} query images: mean {x_star["mean_m"]:.1f} m, median {x_star["median_m"]:.1f} m, '
        f'RMSE {x_star["rmse_m"]:.1f} m; within 5 / 10 / 20 / 50 m: {x_star["within_5_m"]} / {x_star["within_10_m"]} / '
        f'{x_star["within_20_m"]} / {x_star["within_50_m"]}. The top-1 vertex lies inside the true footprint for '
        f'{x_star["top1_inside_footprint"]} query images.', '',
        '## Query frame implied by the top-1 pair', '',
        'The query centre is placed at the top-1 database vertex minus the offset of the matched query vertex from '
        'the query centre (calibrated frame, no registration used). Its frame has IoU >= '
        f'{THRESHOLDS[0]} with the true footprint for {x_star["implied_centre_correct"]}/{len(names)} query images '
        f'(mean IoU {x_star["implied_centre_iou_mean"]:.2f}). This is top-1 only.', '']
    (evaluation / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    verify_freeze(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('queries', 'reference', 'database', 'calibration', 'registration'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    try:
        print(f'Algorithm 1 retrieval: {run(parser.parse_args())}')
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f'Algorithm 1 retrieval failed: {exc}\n')


if __name__ == '__main__':
    main()
