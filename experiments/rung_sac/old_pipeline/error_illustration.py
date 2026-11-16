"""Illustrate rank-1 vertex error and footprint-center error on one real query."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.patches import Circle
import numpy as np
from PIL import Image

from experiments.rung_sac.build_database import create_run
from experiments.rung_sac.old_pipeline.evaluate_localization import local_distance_m
from experiments.rung_sac.reference_grid import read_reference


def row_for(path, image, tau, key='image'):
    with open(path, encoding='utf-8') as stream:
        rows = csv.DictReader(stream) if path.suffix == '.csv' else map(json.loads, stream)
        row, = [r for r in rows if r[key] == image and int(r['tau_s_px']) == tau]
    return row


def to_work_ll(lon_lat, grid, height):
    u, v = grid.lon_lat_to_native(np.asarray(lon_lat)) * (np.asarray(grid.analysis_size_wh) / grid.native_size_wh)
    return np.array([u, height - v])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path, help='Frozen localization run (contains inference/)')
    parser.add_argument('--footprints', required=True, type=Path, help='Footprint run with footprints.jsonl')
    parser.add_argument('--reference', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path, help='Parent folder; a fresh run_* is created')
    parser.add_argument('--image', default='DJI_0303.JPG')
    parser.add_argument('--tau', type=int, default=20)
    args = parser.parse_args()

    stem, tau = Path(args.image).stem, args.tau
    folder = args.run / 'inference/per_query' / stem
    prediction = json.loads((folder / f'tau_{tau}px/prediction.json').read_text(encoding='utf-8'))
    pair, radius = prediction['best_pair'], prediction['radius_px']
    angle = pair['angle_ccw_deg']
    with open(folder / f'tau_{tau}px/candidates.csv', encoding='utf-8') as stream:
        cand, = [c for c in csv.DictReader(stream)
                 if int(c['angle_ccw_deg']) == angle and int(c['candidate_id']) == pair['query_id']]
    q = np.array([float(cand['x_work_ll_px']), float(cand['y_work_ll_px'])])
    query = np.rot90(np.asarray(Image.open(folder / 'prepared_rgb.png').convert('RGB')), angle // 90)
    qh, qw = query.shape[:2]
    c = np.array([qw, qh]) / 2

    grid, reference, _ = read_reference(args.reference)
    h, w = reference.shape[:2]
    foot = row_for(args.footprints / 'footprints.jsonl', args.image, tau)
    errors = row_for(args.footprints / 'center_errors.csv', args.image, tau)
    vertex = row_for(args.run / 'evaluation/run/per_query.csv', args.image, tau)
    r = np.array(prediction['predicted_candidate_position']['work_ll_px'])
    center = np.array(foot['center_work_ll_px'])
    gps_ll = np.array([float(errors['gps_lon_deg']), float(errors['gps_lat_deg'])])
    gps = to_work_ll(gps_ll, grid, h)
    e_vertex = local_distance_m(np.array(prediction['predicted_candidate_position']['wgs84_lon_lat']), gps_ll, grid)
    e_center = local_distance_m(np.array(foot['center_lon_lat']), gps_ll, grid)
    # Self-check: recomputed errors and footprint geometry match the frozen outputs.
    assert np.isclose(e_vertex, float(vertex['proxy_error_m']), atol=1e-6), (e_vertex, vertex['proxy_error_m'])
    assert np.isclose(e_center, float(errors['center_gps_error_m']), atol=1e-6)
    assert np.allclose(center, r + (c - q), atol=1e-6)

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 6.4), layout='constrained', width_ratios=[1, 1.25])
    a1.imshow(query, extent=(0, qw, 0, qh))
    a1.add_patch(Circle(q, radius, fill=False, ec='#ff4d4d', lw=1.5, ls='--'))
    a1.annotate('', c, q, arrowprops=dict(arrowstyle='->', color='#1e88ff', lw=2))
    a1.scatter(*q, s=90, c='#ff4d4d', ec='white', zorder=4, label=f'q* (đỉnh query hạng 1), đĩa R = {radius:g} px')
    a1.scatter(*c, s=120, marker='X', c='#1e88ff', ec='white', zorder=4, label='c = tâm ảnh query')
    a1.set(title=f'(1) Query {args.image}, xoay {angle}° CCW, 0,20 m/px', xlim=(0, qw), ylim=(0, qh))
    a1.legend(loc='upper center', bbox_to_anchor=(0.5, -0.08), frameon=False)

    corners = np.array(foot['corners_work_ll_px'])
    lo, hi = np.min([*corners, gps], axis=0) - 90, np.max([*corners, gps], axis=0) + 90
    c0, c1, r0, r1 = max(0, int(lo[0])), min(w, int(hi[0]) + 1), max(0, int(h - hi[1])), min(h, int(h - lo[1]) + 1)
    a2.imshow(reference[r0:r1, c0:c1], extent=(c0, c1, h - r1, h - r0))
    a2.plot(*np.vstack([corners, corners[:1]]).T, c='#ffce36', lw=2, label='Khung query đặt sao cho q* ≡ r*')
    a2.add_patch(Circle(r, radius, fill=False, ec='#ff4d4d', lw=1.5, ls='--'))
    a2.annotate('', center, r, arrowprops=dict(arrowstyle='->', color='#1e88ff', lw=1.5, ls='--'))
    a2.plot(*np.stack([r, gps]).T, c='#ff4d4d', lw=2.2, label=f'e_đỉnh = ‖r* − GPS‖ = {e_vertex:.2f} m')
    a2.plot(*np.stack([center, gps]).T, c='#1e88ff', lw=2.2, label=f'e_tâm = ‖ĉ − GPS‖ = {e_center:.2f} m')
    a2.scatter(*r, s=90, c='#ff4d4d', ec='white', zorder=4, label=f'r* (đỉnh tham chiếu hạng 1, ID {pair["reference_id"]})')
    a2.scatter(*center, s=120, marker='X', c='#1e88ff', ec='white', zorder=4, label='ĉ = r* + (c − q*)')
    a2.scatter(*gps, s=260, marker='*', c='#ffd400', ec='black', zorder=5, label='GPS camera')
    a2.set(title=f'(2) Orthomosaic, τ_s = {tau} px, R = {radius:g} px, d = {pair["distance"]:.1f}',
           xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]), aspect='equal')
    a2.legend(loc='upper center', bbox_to_anchor=(0.5, -0.08), ncols=2, frameon=False)
    for ax in (a1, a2):
        ax.set(xlabel='x (px)', ylabel='y (px)')

    out = create_run(args.output)
    path = out / f'{stem}_tau_{tau}px_error_definitions.png'
    fig.savefig(path, dpi=130)
    print(f'{path}  e_vertex={e_vertex:.2f} m  e_center={e_center:.2f} m')


if __name__ == '__main__':
    main()
