"""Rank the north-up tiles of image R for every Rung Sac query, freeze the scores, then score them.

The query is calibrated (scale and angle) and described like a tile. Six vertex methods from
`crop_retrieval` give a query x tile similarity matrix: best_pair (Algorithm 1), top5_mean
and vote against the tiles' CC medoids, and the same three against all tile vertices (*_raw).
The matrices are frozen with SHA-256 before the registered query footprints are read. A tile
is relevant when its IoU with the true footprint reaches a threshold.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path
import subprocess
from time import perf_counter

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
from shapely.geometry import box

from core.common import read_json, write_json
from experiments.rung_sac.audit_query_support import load_query, read_metadata
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.common import LAMBDA_A, LAMBDA_G, QUERY_COUNT, RUNS_ROOT, read_csv, verify_freeze, write_csv
from experiments.rung_sac.crop_gallery import describe_image, load_gallery
from experiments.rung_sac.crop_retrieval import BLOCKS, vertex_scores
from experiments.rung_sac.evaluate_retrieval import KS, LABELS, THRESHOLDS, chance_metrics, iou, ranking_metrics, rectangle
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M
from experiments.rung_sac.register_queries import PROTOCOL

METHODS = ('best_pair', 'top5_mean', 'vote', 'best_pair_raw', 'top5_mean_raw', 'vote_raw')
ROWS = (*METHODS, 'chance', 'ceiling')
NAMES = LABELS | {key: LABELS[key].replace('crop', 'tile') for key in METHODS}


def describe_query(row, calibration, config, cache_root):
    rgb, valid, _, _ = load_query(row, calibration)
    return describe_image(rgb, valid, config, cache_root)


def infer(args, gallery, summary):
    started = perf_counter()
    calibration, config = summary['calibration'], summary['config']
    if sha256(args.reference) != summary['reference_sha256']:
        raise ValueError('Tile gallery was cut from another reference image')
    metadata = read_metadata(args.queries)
    names = [Path(row['SourceFile']).name for row in metadata]
    if len(set(names)) != QUERY_COUNT:
        raise ValueError(f'Expected {QUERY_COUNT} distinct queries')
    root = RUNS_ROOT / 'tile_retrieval'
    with ProcessPoolExecutor(max_workers=4) as pool:
        queries = list(pool.map(describe_query, metadata, repeat(calibration), repeat(config),
                                repeat(root / 'raw_vertices')))
    scores = np.stack([vertex_scores(query, gallery, config) for query in queries], axis=1)  # (6, queries, tiles)

    run = create_run(root)
    inference = run / 'inference'
    inference.mkdir()
    np.savez_compressed(inference / 'similarity.npz', tile_ids=gallery['crop_ids'], **dict(zip(METHODS, scores)))
    np.savez_compressed(
        inference / 'queries.npz', vertex_query=np.repeat(np.arange(len(names)), [len(q['xy']) for q in queries]),
        **{key: np.concatenate([q[key] for q in queries]) for key in ('xy', 'medoid', *BLOCKS)})
    write_csv(inference / 'queries.csv', [
        dict(image=name, otsu_threshold=q['threshold'], canopy_hulls=q['hulls'], supported_vertices=len(q['xy']),
             medoids=int(q['medoid'].sum()), failure=q['failure']) for name, q in zip(names, queries)],
        ['image', 'otsu_threshold', 'canopy_hulls', 'supported_vertices', 'medoids', 'failure'])
    write_json(inference / 'config.json', dict(
        protocol=PROTOCOL, weights=[LAMBDA_G, LAMBDA_A], methods=METHODS, calibration=calibration, descriptor=config,
        reference_sha256=summary['reference_sha256'], tile_wh_px=summary['tile_wh_px'],
        gallery_artifact_sha256=summary['artifact_sha256']))
    artifacts = {path.relative_to(inference).as_posix(): sha256(path)
                 for path in sorted(inference.rglob('*')) if path.is_file()}
    write_json(run / 'prediction_manifest.json', dict(
        query_count=QUERY_COUNT, gps_position_read=False, inference_wall_seconds=perf_counter() - started,
        artifacts=artifacts))
    verify_freeze(run)
    return run


def evaluate(run, gallery, summary, registration):
    verify_freeze(run)  # the rankings are fixed before any true footprint is read
    inference = run / 'inference'
    config = read_json(inference / 'config.json')
    if config['gallery_artifact_sha256'] != summary['artifact_sha256']:
        raise ValueError('Tile gallery differs from the one that was ranked')
    names = [row['image'] for row in read_csv(inference / 'queries.csv')]
    truth = {row['image']: row for row in read_csv(registration)}
    calibration_images = set(summary['calibration']['calibration_images'])
    tw, th = summary['tile_wh_px']
    centers = gallery['crop_centers_px']
    tiles = [box(x - tw / 2, y - th / 2, x + tw / 2, y + th / 2) for x, y in centers]
    overlap = np.empty((len(names), len(tiles)))
    distance = np.empty_like(overlap)
    for number, name in enumerate(names):
        row = truth[name]
        center = np.array([float(row['center_x_work_px']), float(row['center_y_work_px'])])
        shape = rectangle(center, float(row['width_px']), float(row['length_px']), float(row['angle_ccw_deg']))
        overlap[number] = [iou(shape, tile) for tile in tiles]
        distance[number] = np.linalg.norm(centers - center, axis=1) * ANALYSIS_GSD_M
    with np.load(inference / 'similarity.npz') as data:
        scores = {method: data[method] for method in METHODS}

    held_out = np.array([name not in calibration_images for name in names])
    metrics, per_query = {}, []
    for subset, pick in (('all', slice(None)), ('held_out', held_out)):
        part = {}
        for method in METHODS:
            part[method] = ranking_metrics(np.argsort(-scores[method][pick], axis=1, kind='stable'),
                                           overlap[pick], distance[pick])
        part['chance'] = chance_metrics(overlap[pick], distance[pick])
        part['ceiling'] = ranking_metrics(np.argsort(-overlap[pick], axis=1, kind='stable'), overlap[pick], distance[pick])
        metrics[subset] = part
    for method in METHODS:
        order = np.argsort(-scores[method], axis=1, kind='stable')
        for number, name in enumerate(names):
            relevant = np.flatnonzero(overlap[number][order[number]] >= THRESHOLDS[0])
            per_query.append(dict(method=method, image=name, calibration_image=name in calibration_images,
                                  top_tile=int(order[number, 0]), iou_at_1=overlap[number, order[number, 0]],
                                  distance_m_at_1=distance[number, order[number, 0]],
                                  best_tile=int(overlap[number].argmax()), best_iou=overlap[number].max(),
                                  first_relevant_rank=int(relevant[0]) + 1 if len(relevant) else None))

    output = create_run(run / 'evaluation')
    write_json(output / 'metrics.json', dict(thresholds=THRESHOLDS, ks=KS, tiles=len(tiles), metrics=metrics))
    write_csv(output / 'per_query.csv', per_query, list(per_query[0]))
    main = str(THRESHOLDS[0])
    lines = [f'# Rung Sac: {len(names)} queries against {len(tiles)} north-up tiles of image R', '',
             f'Tiles of {tw} x {th} px ({tw * ANALYSIS_GSD_M:.1f} x {th * ANALYSIS_GSD_M:.1f} m), one per row, '
             f'{summary["stride_px"]} px between rows; tau_s = {summary["config"]["tau_s_px"]:g} px, '
             f'R = {summary["config"]["radius_px"]:g} px, weights {LAMBDA_G:g} / {LAMBDA_A:g}. '
             f'A tile is relevant when its IoU with the registered query footprint is at least {main}. '
             'R and SDM are percentages.']
    for subset, title in (('all', f'All {len(names)} queries'),
                          ('held_out', f'The {int(held_out.sum())} queries not used for calibration')):
        lines += ['', f'## {title}', '',
                  '| Matching method | R(1) | R(3) | R(5) | SDM(1) | SDM(3) | SDM(5) | Top-1 IoU | Top-1 without overlap | Median top-1 distance (m) |',
                  '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for name in ROWS:
            row = metrics[subset][name]
            cells = [f'{100 * row["recall"][main][k]:.1f}' for k in (1, 3, 5)] + [f'{100 * row["sdm"][k]:.1f}' for k in (1, 3, 5)]
            median = 'n/a' if row['median_m_at_1'] is None else f'{row["median_m_at_1"]:.1f}'
            lines.append(f'| {NAMES[name]} | ' + ' | '.join(cells) + f' | {row["iou_at_1"]:.2f} | '
                         f'{row["disjoint_at_1"]:.3g} | {median} |')
    (output / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), layout='constrained')
    for name in ROWS:
        style = dict(ls='--', color='gray') if name in ('chance', 'ceiling') else dict(marker='o')
        axes[0].plot(KS, [100 * metrics['all'][name]['recall'][main][k] for k in KS], label=NAMES[name], **style)
        axes[1].plot(KS, [100 * metrics['all'][name]['sdm'][k] for k in KS], **style)
    axes[0].set(xlabel='K', ylabel='R(K) (%)', title=f'R(K), relevant tile: IoU >= {main}', xticks=KS)
    axes[1].set(xlabel='K', ylabel='SDM(K) (%)', title=f'SDM(K), scale = {PROTOCOL["sdm_scale_m"]:g} m', xticks=KS)
    fig.legend(loc='outside lower center', ncols=3, frameon=False, fontsize=8)
    fig.savefig(output / 'curves.png', dpi=140)
    plt.close(fig)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('queries', 'reference', 'gallery', 'registration'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    args = parser.parse_args()
    try:
        gallery, summary = load_gallery(args.gallery)
        run = infer(args, gallery, summary)
        print(f'Frozen tile rankings: {run}')
        print(f'Evaluation: {evaluate(run, gallery, summary, args.registration)}')
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Tile retrieval failed: {exc}\n')


if __name__ == '__main__':
    main()
