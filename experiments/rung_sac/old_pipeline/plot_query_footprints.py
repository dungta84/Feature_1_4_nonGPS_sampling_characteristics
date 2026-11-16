"""Draw query footprints from frozen top-1 pairs and score their centers."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import subprocess

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
from PIL import Image

from core.common import write_json
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.old_pipeline.evaluate_localization import gps_positions, local_distance_m, prediction_rows, statistics
from experiments.rung_sac.old_pipeline.localize_queries import ANGLES, read_csv, write_csv
from experiments.rung_sac.reference_grid import read_reference


def place_footprint(size_wh, angle, query_anchor, reference_anchor):
    """Translate the rotated query rectangle in working pixels (lower-left origin)."""
    if angle not in ANGLES:
        raise ValueError(f'Unsupported rotation: {angle}')
    w, h = size_wh[::-1] if angle in (90, 270) else size_wh
    offset = np.asarray(reference_anchor) - query_anchor
    corners = np.array([[0, 0], [w, 0], [w, h], [0, h]]) + offset
    center = offset + np.array([w, h]) / 2
    return corners, center


def project(run, prediction, grid):
    row = {k: prediction[k] for k in ('image', 'tau_s_px', 'radius_px', 'status')}
    if prediction['status'] != 'matched':
        return dict(**row, angle_ccw_deg=None, center_work_ll_px=None, corners_work_ll_px=None,
                    center_lon_lat=None, center_ortho_ul_px=None, corners_ortho_ul_px=None)
    pair = prediction['best_pair']
    folder = run / 'inference/per_query' / Path(row['image']).stem
    profile = folder / f'tau_{row["tau_s_px"]}px'
    angle = pair['angle_ccw_deg']
    candidate, = [c for c in read_csv(profile / 'candidates.csv')
                  if int(c['angle_ccw_deg']) == angle and int(c['candidate_id']) == pair['query_id']]
    query_anchor = [float(candidate[k]) for k in ('x_work_ll_px', 'y_work_ll_px')]
    reference_anchor = prediction['predicted_candidate_position']['work_ll_px']
    with Image.open(folder / 'prepared_rgb.png') as image:
        corners, center = place_footprint(image.size, angle, query_anchor, reference_anchor)
    native_center = grid.analysis_to_native(center)
    return dict(**row, angle_ccw_deg=angle, center_work_ll_px=center.tolist(),
                corners_work_ll_px=corners.tolist(), center_ortho_ul_px=native_center.tolist(),
                corners_ortho_ul_px=grid.analysis_to_native(corners).tolist(),
                center_lon_lat=grid.native_to_lon_lat(native_center).tolist())


def draw(output, row, reference, grid, gps, error):
    h, w = reference.shape[:2]
    native = grid.lon_lat_to_native(gps)
    u, v = native * (np.asarray(grid.analysis_size_wh) / grid.native_size_wh)
    actual = np.array([u, h - v])
    corners = row['corners_work_ll_px']
    points = [actual, *corners] if corners is not None else [actual]
    min_xy = np.min(points, axis=0) - 85
    max_xy = np.max(points, axis=0) + 85
    c0, c1 = max(0, int(min_xy[0])), min(w, int(max_xy[0]) + 1)
    r0, r1 = max(0, int(h - max_xy[1])), min(h, int(h - min_xy[1]) + 1)
    fig, ax = plt.subplots(figsize=(8.3, 6.3), layout='constrained')
    if c0 < c1 and r0 < r1:
        ax.imshow(reference[r0:r1, c0:c1], extent=(c0, c1, h - r1, h - r0), origin='upper')
    if corners is not None:
        outline = np.array([*corners, corners[0]])
        ax.plot(*outline.T, color='#ffce36', lw=2, label='Khung query dự đoán')
        center = np.array(row['center_work_ll_px'])
        ax.plot(*np.stack([center, actual]).T, color='white', linestyle='--', lw=1.3)
        ax.scatter(*center, color='#ffce36', edgecolor='#251b06', s=80, zorder=4, label='Tâm khung dự đoán')
    ax.scatter(*actual, color='#1689e8', edgecolor='white', s=70, zorder=4, label='GPS camera')
    ax.set(xlim=(min_xy[0], max_xy[0]), ylim=(min_xy[1], max_xy[1]), aspect='equal',
           xlabel='x bản đồ làm việc (px)', ylabel='y bản đồ làm việc (px)')
    subtitle = f'Xoay {row["angle_ccw_deg"]}° CCW · Sai số tâm so với GPS {error:.2f} m' if corners is not None else 'Không có khung dự đoán'
    ax.set_title(f'{row["image"]} · τₛ = {row["tau_s_px"]} px · R = {row["radius_px"]:g} px\n{subtitle}',
                 fontweight='bold')
    fig.legend(loc='outside lower center', ncols=3, frameon=False)
    fig.savefig(output, dpi=120)
    plt.close(fig)


def run_footprints(args):
    predictions, _, config = prediction_rows(args.run, args.queries, args.reference)
    grid, reference, _ = read_reference(args.reference)
    if json.loads(json.dumps(asdict(grid))) != config['reference_grid']:
        raise ValueError('Reference grid differs from the frozen run')
    output = create_run(args.run / 'footprints')
    footprints = [project(args.run, prediction, grid) for prediction in predictions]
    footprint_file = output / 'footprints.jsonl'
    with footprint_file.open('x', encoding='utf-8') as stream:
        for row in footprints:
            stream.write(json.dumps(row, allow_nan=False) + '\n')
    footprint_hash = sha256(footprint_file)
    write_json(output / 'footprint_manifest.json', dict(count=len(footprints), footprint_sha256=footprint_hash,
        prediction_manifest_sha256=sha256(args.run / 'prediction_manifest.json')))
    if footprint_hash != sha256(footprint_file):
        raise ValueError('Footprint coordinates changed before evaluation')

    gps = gps_positions(args.queries, {row['image'] for row in footprints})
    figures = output / 'figures'
    figures.mkdir()
    scores = []
    for index, row in enumerate(footprints, 1):
        camera = gps[row['image']]
        center = row['center_lon_lat']
        error = local_distance_m(np.array(center), camera, grid) if center is not None else None
        scores.append(dict(image=row['image'], tau_s_px=row['tau_s_px'], status=row['status'],
            angle_ccw_deg=row['angle_ccw_deg'], center_lon_deg=center[0] if center else None,
            center_lat_deg=center[1] if center else None, gps_lon_deg=float(camera[0]),
            gps_lat_deg=float(camera[1]), center_gps_error_m=error if error is not None else 'inf'))
        draw(figures / f'{Path(row["image"]).stem}_tau_{row["tau_s_px"]}px.png', row, reference, grid, camera, error)
        if index % 24 == 0:
            print(f'Drew {index}/{len(footprints)} footprints', flush=True)
    write_csv(output / 'center_errors.csv', scores, list(scores[0]))
    metrics = {tau: statistics([float(row['center_gps_error_m']) for row in scores if row['tau_s_px'] == tau])
            for tau in config['taus_px']}
    write_json(output / 'metrics.json', metrics)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('run', 'queries', 'reference'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    try:
        print(f'Query footprint results: {run_footprints(parser.parse_args())}')
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Footprint evaluation failed: {exc}\n')


if __name__ == '__main__':
    main()
