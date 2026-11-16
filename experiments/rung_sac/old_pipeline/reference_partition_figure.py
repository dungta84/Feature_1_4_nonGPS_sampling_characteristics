"""Draw the Rừng Sác reference crown hulls, hull-Voronoi cells and GVD vertices (whole strip + zoom)."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Circle, Rectangle
import numpy as np

from core.geometry import to_regions
from core.hull_distance import nearest_hull_labels
from gvd_uav.canopy_regions import find_canopy_regions
from gvd_uav.image_io import SegmentationParams, segment_rgb
from experiments.rung_sac.build_database import GRID_STEPS_PX, create_run, gvd, selection, support_rejection
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M as GSD, read_reference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', required=True, type=Path)
    parser.add_argument('--database', required=True, type=Path, help='Build run with summary.json')
    parser.add_argument('--output', required=True, type=Path, help='Parent folder; a fresh run_* is created')
    parser.add_argument('--highlight', type=int, default=341, help='Reference candidate ID to mark (r*)')
    parser.add_argument('--zoom', type=int, default=300, help='Half-width of the zoom window (px)')
    args = parser.parse_args()
    summary = json.loads((args.database / 'summary.json').read_text(encoding='utf-8'))
    tau, edges = summary['config']['tau_s_px'], summary['config']['ring_edges_px']

    # Same steps as build_database.build, repeated only to recover geometry for drawing.
    grid, rgb, valid = read_reference(args.reference)
    seg = segment_rgb(rgb.astype(float) / 255, GSD, SegmentationParams(veg_feature='lab', region_mode='crowns'))
    seg.raster.labels[~valid] = 0
    hulls = {i: g.convex_hull for i, g in find_canopy_regions(seg.raster).geoms.items()}
    extent = seg.raster.extent()
    raw, _, _ = gvd.union_candidates(hulls, extent, GSD, GRID_STEPS_PX)
    checked = selection.revalidate(raw, hulls, extent, 0.001 * GSD)
    supported = [r for r in checked if support_rejection((r['x_m'] / GSD, r['y_m'] / GSD), valid, edges) is None]
    _, kept = selection.cluster_candidates(supported, tau, GSD)
    kept = [r for r in kept if r['retained']]
    got = (len(hulls), len(raw), len(supported), len(kept))
    want = tuple(summary[k] for k in ('canopy_hull_count', 'raw_vertex_count', 'supported_vertex_count', 'descriptor_count'))
    assert got == want, f'Rebuilt geometry {got} differs from the database {want}'

    h, w = rgb.shape[:2]
    xy = lambda rows: np.array([[r['x_m'], r['y_m']] for r in rows]).reshape(-1, 2) / GSD
    shown = np.where(valid[..., None], rgb, 255).astype(np.uint8)
    star = xy([r for r in kept if r['index'] == args.highlight])
    cx, cy = star[0] if len(star) else (w / 2, h / 2)
    x0, x1, y0, y1 = cx - args.zoom, cx + args.zoom, cy - args.zoom, cy + args.zoom
    # Voronoi labels only inside the zoom window: whole-strip sampling is slow and unreadable at this scale.
    near = {i: g for i, g in hulls.items() if g.intersects(__import__('shapely').box(x0 * GSD, y0 * GSD, x1 * GSD, y1 * GSD).buffer(30 * GSD))}
    labels, xs, ys = nearest_hull_labels(near, (x0 * GSD, x1 * GSD, y0 * GSD, y1 * GSD), GSD, 1.0)
    edge = (np.diff(labels, axis=0, prepend=labels[:1]) != 0) | (np.diff(labels, axis=1, prepend=labels[:, :1]) != 0)
    hull_lines = [np.vstack([r, r[0]]) / GSD for reg in to_regions(hulls) for r in reg.rings]

    fig, (a, b) = plt.subplots(1, 2, figsize=(15, 11), layout='constrained', width_ratios=[0.6, 1])
    a.imshow(shown, extent=(0, w, 0, h))
    a.add_collection(LineCollection(hull_lines, colors='yellow', linewidths=.25))
    a.scatter(*xy(raw).T, s=3, c='#bbbbbb', label=f'Đỉnh GVD thô ({len(raw)})')
    a.scatter(*xy(supported).T, s=5, c='#16c768', label=f'Đủ đĩa R, không chạm NoData ({len(supported)})')
    a.scatter(*xy(kept).T, s=9, c='#1e88ff', label=f'CC medoid τ_s = {tau:g} px ({len(kept)})')
    a.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec='red', lw=1.5))
    a.set(xlim=(0, w), ylim=(0, h), aspect='equal', title=f'(1) Toàn bản đồ: {len(hulls)} hull', xlabel='x (px)', ylabel='y (px)')
    a.legend(loc='upper center', bbox_to_anchor=(.5, -.04), frameon=False, markerscale=3)

    b.imshow(shown, extent=(0, w, 0, h))
    b.imshow(np.ma.masked_where(~edge, edge), extent=(xs[0], xs[-1], ys[0], ys[-1]), origin='lower', cmap='autumn',
             interpolation='nearest')
    b.add_collection(LineCollection(hull_lines, colors='yellow', linewidths=.6))
    b.scatter(*xy(raw).T, s=14, c='#bbbbbb', ec='black', lw=.3)
    b.scatter(*xy(supported).T, s=20, c='#16c768', ec='white', lw=.4)
    b.scatter(*xy(kept).T, s=40, c='#1e88ff', ec='white', lw=.6)
    if len(star):
        b.add_patch(Circle(star[0], edges[-1], fill=False, ec='#ff4d4d', lw=2, ls='--'))
        b.scatter(*star.T, s=120, c='#ff4d4d', ec='white', zorder=4, label=f'r* (ID {args.highlight}, hạng 1 của DJI_0303)')
        b.legend(loc='upper center', bbox_to_anchor=(.5, -.04), frameon=False)
    b.set(xlim=(x0, x1), ylim=(y0, y1), aspect='equal', xlabel='x (px)', ylabel='y (px)',
          title=f'(2) Phóng to {2 * args.zoom} × {2 * args.zoom} px: ô Voronoi của hull (biên đỏ)')
    fig.suptitle(f'Rừng Sác — phân hoạch bản đồ tham chiếu · lưới 0,20 m/px ({w} × {h} px) · R = {edges[-1]:g} px',
                 fontweight='bold')

    path = create_run(args.output) / f'reference_tau_{tau:g}px_partition.png'
    fig.savefig(path, dpi=140)
    print(path, dict(zip(('hulls', 'raw', 'supported', 'kept'), got)))


if __name__ == '__main__':
    main()
