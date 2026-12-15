"""Rank the crop gallery for every Rung Sac query; freeze the scores before any GPS read.

Each method gives a query x crop similarity matrix, larger is better:
  legacy       the first Rung Sac pipeline: EXIF scale, four rotations, one database vertex per crop
  best_pair    Algorithm 1: minus the smallest D_W over all vertex pairs
  top5_mean    minus the mean of the five smallest nearest-neighbour distances of the query vertices
  vote         query vertices whose nearest crop vertices agree on one translation
  *_raw        the same three scores against the crop's raw vertices, without CC medoids
  dense        query vertices slid over the dense map field and compared at the same place
The query side always uses its CC medoids.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
import json
from pathlib import Path
import subprocess
from time import perf_counter

import numpy as np
from scipy.spatial import cKDTree

from core.common import read_json, write_json
from core.matching import weighted_distances
from experiments.rung_sac.audit_query_support import load_query, prepare_query, read_metadata
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.crop_gallery import describe_image, load_gallery
from experiments.rung_sac.common import LAMBDA_A, LAMBDA_G, QUERY_COUNT, RUNS_ROOT, load_reference, verify_freeze, write_csv
# The `legacy` row reproduces the first pipeline, so it reuses that pipeline's query description.
from experiments.rung_sac.old_pipeline.localize_queries import describe_orientations
from experiments.rung_sac.register_queries import PROTOCOL

TAU = PROTOCOL['tau_s_px']
METHODS = ('legacy', 'best_pair', 'top5_mean', 'vote', 'best_pair_raw', 'top5_mean_raw', 'vote_raw', 'dense')
BLOCKS = ('W_geom', 'W_app')


def distances(query, reference, config):
    """weighted_distances one query vertex at a time, which bounds memory on large references."""
    rows = [weighted_distances({k: query[k][i:i + 1] for k in BLOCKS}, reference, lambda_g=LAMBDA_G,
                               lambda_a=LAMBDA_A, query_config=config, reference_config=config)
            for i in range(len(query['W_geom']))]
    return np.concatenate(rows) if rows else np.empty((0, len(reference['W_geom'])))


def set_scores(distance, query_xy, crop_xy):
    """Best pair, mean of the smallest nearest distances, and translation votes for one crop."""
    if not distance.size:
        return -np.inf, -np.inf, -np.inf
    nearest = np.sort(distance.min(axis=1))
    top_mean = nearest[:PROTOCOL['top_mean']].mean()
    k = min(PROTOCOL['vote_neighbours'], distance.shape[1])
    neighbours = np.argsort(distance, axis=1, kind='stable')[:, :k]
    shifts = (query_xy[:, None, :] - crop_xy[neighbours]).reshape(-1, 2)
    agree = np.linalg.norm(shifts[:, None] - shifts[None], axis=2) <= PROTOCOL['vote_tolerance_px']
    votes = agree.reshape(len(shifts), len(query_xy), k).any(axis=2).sum(axis=1).max()
    # Equal vote counts are ordered by the mean distance, which stays far below one vote.
    return -nearest[0], -top_mean, votes - top_mean / 1e5


def vertex_scores(query, gallery, config):
    """(6, crops): the three set scores against crop medoids, then against raw crop vertices."""
    count = len(gallery['crop_ids'])
    out = np.full((6, count), -np.inf)
    xy = query['xy'][query['medoid']]
    if not len(xy):
        return out
    distance = distances({k: query[k][query['medoid']] for k in BLOCKS}, gallery, config)
    bounds = np.searchsorted(gallery['vertex_crop'], np.arange(count + 1))
    for crop in range(count):
        cols = slice(bounds[crop], bounds[crop + 1])
        keep = gallery['medoid'][cols]
        out[:3, crop] = set_scores(distance[:, cols][:, keep], xy, gallery['xy'][cols][keep])
        out[3:, crop] = set_scores(distance[:, cols], xy, gallery['xy'][cols])
    return out


def shifted(grid, dy, dx):
    """grid[j + dy, i + dx] at every (j, i); NaN where that falls outside."""
    out = np.full(grid.shape, np.nan)
    h, w = grid.shape
    rows, cols = slice(max(0, -dy), min(h, h - dy)), slice(max(0, -dx), min(w, w - dx))
    if rows.start < rows.stop and cols.start < cols.stop:
        out[rows, cols] = grid[rows.start + dy:rows.stop + dy, cols.start + dx:cols.stop + dx]
    return out


def dense_index(gallery, stride, margin=60):
    """Grid lookups for the dense field: node row per (j, i), and the nearest crop per grid position.

    The grid extends `margin` steps past the nodes, enough for a query centre whose
    vertices reach the outermost nodes. x = (origin_i + i) * stride, likewise y with j.
    """
    ij = np.rint(gallery['dense_xy'] / stride).astype(int)
    origin = ij.min(axis=0) - margin
    width, height = ij.max(axis=0) - origin + 1 + margin
    lookup = np.full((height, width), -1)
    lookup[ij[:, 1] - origin[1], ij[:, 0] - origin[0]] = np.arange(len(ij))
    jj, ii = np.indices(lookup.shape)
    positions = (np.column_stack([ii.ravel(), jj.ravel()]) + origin) * stride
    cell = cKDTree(gallery['crop_centers_px']).query(positions)[1].reshape(lookup.shape)
    return lookup, cell, origin


def dense_scores(query, gallery, index, config):
    """Per crop, minus the lowest co-located cost in its cell; and the best query-centre hypothesis.

    A hypothesis puts the query centre on a grid position. Its cost is the mean D_W between
    each query vertex and the map node at that vertex's place, over vertices that land on a
    node; at least half of the vertices (five when available) must land. Every position
    belongs to the crop with the nearest centre.
    """
    # shortcut: one crop per position, so ranks after the first are not ordered by place;
    # give neighbouring crops overlapping cells if this row's SDM(K > 1) has to be compared.
    lookup, cell, origin = index
    stride = PROTOCOL['dense_stride_px']
    count = len(gallery['crop_ids'])
    xy = query['xy'][query['medoid']]
    if not len(xy):
        return np.full(count, -np.inf), None
    distance = distances({k: query[k][query['medoid']] for k in BLOCKS},
                         {k: gallery[f'dense_{k}'] for k in BLOCKS}, config)
    at_node = np.full((len(xy), *lookup.shape), np.nan)
    at_node[:, lookup >= 0] = distance[:, lookup[lookup >= 0]]
    steps = np.rint(xy / stride).astype(int)
    stack = np.stack([shifted(layer, dy, dx) for layer, (dx, dy) in zip(at_node, steps)])
    landed = np.isfinite(stack).sum(axis=0)
    need = min(len(xy), max(5, -(-len(xy) // 2)))
    cost = np.where(landed >= need, np.nansum(stack, axis=0) / np.maximum(landed, 1), np.inf)
    best = np.full(count, np.inf)
    np.minimum.at(best, cell.ravel(), cost.ravel())
    if not np.isfinite(cost).any():
        return -best, None
    j, i = np.unravel_index(cost.argmin(), cost.shape)
    return -best, (*((origin + [i, j]) * stride).tolist(), float(cost[j, i]))


def query_sets(row, calibration, config, reference, cache_root):
    """Calibrated vertices of one query, and its first-pipeline score against every database vertex."""
    rgb, valid, _, _ = load_query(row, calibration)
    described = describe_image(rgb, valid, config, cache_root)
    rgb, supported, _ = prepare_query(row)
    legacy = np.full(len(reference['candidate_ids']), np.inf)
    for arrays in describe_orientations(rgb, supported, {TAU: (None, config, None)})[TAU].values():
        if len(arrays['candidate_ids']):
            legacy = np.minimum(legacy, distances(arrays, reference, config).min(axis=0))
    return described, -legacy


def check_baseline(path, names, crop_ids, scores):
    """The `legacy` row must retrieve the reference vertex that the frozen first run matched."""
    frozen = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        if row['tau_s_px'] == TAU:
            frozen[row['image']] = row['best_pair']['reference_id']
    found = dict(zip(names, crop_ids[scores.argmax(axis=1)].tolist()))
    if found != frozen:
        raise ValueError('The legacy row does not reproduce the frozen top-1 reference vertices')


def run(args):
    started = perf_counter()
    calibration = read_json(args.calibration)
    gallery, summary = load_gallery(args.gallery)
    image_hash = sha256(args.reference)
    (reference, config, _), _ = load_reference(args.database, TAU, image_hash)
    if (summary['calibration'] != calibration or summary['reference_sha256'] != image_hash
            or summary['config'] != config or reference['candidate_ids'].tolist() != gallery['crop_ids'].tolist()):
        raise ValueError('Gallery, calibration, database and reference do not belong together')
    metadata = read_metadata(args.queries)
    names = [Path(row['SourceFile']).name for row in metadata]
    if len(set(names)) != QUERY_COUNT:
        raise ValueError(f'Expected {QUERY_COUNT} distinct queries')

    root = RUNS_ROOT / 'crop_retrieval'
    with ProcessPoolExecutor(max_workers=4) as pool:
        prepared = list(pool.map(query_sets, metadata, repeat(calibration), repeat(config),
                                 repeat(reference), repeat(root / 'raw_vertices')))
    index = dense_index(gallery, PROTOCOL['dense_stride_px'])
    scores = {method: np.empty((len(names), len(gallery['crop_ids']))) for method in METHODS}
    rows = []
    for number, (name, (query, legacy)) in enumerate(zip(names, prepared)):
        scores['legacy'][number] = legacy
        for method, values in zip(METHODS[1:7], vertex_scores(query, gallery, config)):
            scores[method][number] = values
        scores['dense'][number], best = dense_scores(query, gallery, index, config)
        x, y, cost = best or (None, None, None)
        rows.append(dict(image=name, otsu_threshold=query['threshold'], canopy_hulls=query['hulls'],
                         supported_vertices=len(query['xy']), medoids=int(query['medoid'].sum()),
                         failure=query['failure'], dense_x_work_px=x, dense_y_work_px=y, dense_cost=cost))
    if args.baseline is not None:
        check_baseline(args.baseline, names, gallery['crop_ids'], scores['legacy'])

    run_folder = create_run(root)
    inference = run_folder / 'inference'
    inference.mkdir()
    np.savez_compressed(inference / 'similarity.npz', crop_ids=gallery['crop_ids'], **scores)
    np.savez_compressed(
        inference / 'queries.npz',
        vertex_query=np.repeat(np.arange(len(names)), [len(query['xy']) for query, _ in prepared]),
        **{key: np.concatenate([query[key] for query, _ in prepared]) for key in ('xy', 'medoid', *BLOCKS)})
    write_csv(inference / 'queries.csv', rows, list(rows[0]))
    write_json(inference / 'config.json', dict(
        protocol=PROTOCOL, weights=[LAMBDA_G, LAMBDA_A], methods=METHODS, calibration=calibration,
        descriptor=config, reference_sha256=image_hash, gallery_artifact_sha256=summary['artifact_sha256'],
        baseline_checked=args.baseline is not None))
    artifacts = {path.relative_to(inference).as_posix(): sha256(path)
                 for path in sorted(inference.rglob('*')) if path.is_file()}
    write_json(run_folder / 'prediction_manifest.json', dict(
        query_count=QUERY_COUNT, gps_position_read=False, inference_wall_seconds=perf_counter() - started,
        artifacts=artifacts))
    verify_freeze(run_folder)
    return run_folder


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('queries', 'reference', 'database', 'gallery', 'calibration'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    parser.add_argument('--baseline', type=lambda path: Path(path).resolve(),
                        help='predictions.jsonl of the first run, to check that the legacy row reproduces it')
    try:
        print(f'Frozen crop rankings: {run(parser.parse_args())}')
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Retrieval failed: {exc}\n')


if __name__ == '__main__':
    main()
