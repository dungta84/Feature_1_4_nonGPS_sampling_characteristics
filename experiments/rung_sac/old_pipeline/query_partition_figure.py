"""Draw one Rừng Sác query's crown hulls, hull-Voronoi cells, GVD vertices and kept descriptors."""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Circle
import numpy as np

from core.geometry import to_regions
from core.hull_distance import nearest_hull_labels
from gvd_uav.canopy_regions import find_canopy_regions
from gvd_uav.image_io import SegmentationParams, segment_rgb
from experiments.rung_sac.audit_query_support import RADIUS_PX, prepare_query, read_metadata
from experiments.rung_sac.build_database import create_run, selection
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M as GSD


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--queries', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path, help='Parent folder; a fresh run_* is created')
    parser.add_argument('--image', default='DJI_0303.JPG')
    parser.add_argument('--tau', type=int, default=20)
    parser.add_argument('--highlight', type=int, default=183, help='Query candidate ID to mark (rank-1 q*)')
    args = parser.parse_args()

    row, = [r for r in read_metadata(args.queries) if Path(r['SourceFile']).name == args.image]
    rgb, supported, counts = prepare_query(row, RADIUS_PX)
    # Same segmentation as prepare_query, repeated here only to recover hulls and raw vertices for drawing.
    segmented = segment_rgb(rgb.astype(float) / 255, GSD, SegmentationParams(veg_feature='lab', region_mode='crowns'))
    hulls = {i: g.convex_hull for i, g in find_canopy_regions(segmented.raster).geoms.items()}
    assert len(hulls) == counts['canopy_hulls'], 'Hull count differs from prepare_query'
    _, kept = selection.cluster_candidates(supported, args.tau, GSD)
    kept = [r for r in kept if r['retained']]
    labels, xs, ys = nearest_hull_labels(hulls, segmented.raster.extent(), GSD, 1.0)

    h, w = rgb.shape[:2]
    xy = lambda rows: np.array([[r['x_m'], r['y_m']] for r in rows]).reshape(-1, 2) / GSD
    hull_lines = [np.vstack([r, r[0]]) / GSD for reg in to_regions(hulls) for r in reg.rings]
    edge = (np.diff(labels, axis=0, prepend=labels[:1]) != 0) | (np.diff(labels, axis=1, prepend=labels[:, :1]) != 0)
    ext = (xs[0], xs[-1], ys[0], ys[-1])
    star = [r for r in kept if r['index'] == args.highlight]

    fig, axes = plt.subplots(1, 3, figsize=(19, 5.6), layout='constrained')
    a, b, c = axes
    a.imshow(rgb, extent=(0, w, 0, h))
    a.add_collection(LineCollection(hull_lines, colors='yellow', linewidths=.7))
    a.set_title(f'(1) Tách tán Lab/Otsu → {len(hulls)} convex hull')

    b.imshow(rgb, extent=(0, w, 0, h), alpha=.45)
    b.imshow(np.ma.masked_where(~edge, edge), extent=ext, origin='lower', cmap='autumn', interpolation='nearest')
    b.add_collection(LineCollection(hull_lines, colors='yellow', linewidths=.5))
    b.scatter(*xy(supported).T, s=10, c='#16c768', ec='none', label=f'Đỉnh GVD đủ đĩa R ({len(supported)})')
    b.set_title(f'(2) Ô Voronoi của hull (biên đỏ) · {counts["raw_vertices"]} đỉnh GVD thô')
    b.legend(loc='upper center', bbox_to_anchor=(.5, -.08), frameon=False)

    c.imshow(rgb, extent=(0, w, 0, h))
    c.add_patch(plt.Rectangle((RADIUS_PX, RADIUS_PX), w - 2 * RADIUS_PX, h - 2 * RADIUS_PX,
                              fill=False, ec='white', ls=':', lw=1.2))
    for p in xy(kept):
        c.add_patch(Circle(p, RADIUS_PX, fill=False, ec='#1e88ff', lw=.4, alpha=.6))
    c.scatter(*xy(kept).T, s=28, c='#1e88ff', ec='white', lw=.6, label=f'CC medoid τ_s = {args.tau} px ({len(kept)})')
    if star:
        c.add_patch(Circle(xy(star)[0], RADIUS_PX, fill=False, ec='#ff4d4d', lw=2, ls='--'))
        c.scatter(*xy(star).T, s=110, c='#ff4d4d', ec='white', zorder=4, label=f'q* (ID {args.highlight}, hạng 1)')
    c.set_title(f'(3) Đỉnh giữ lại → descriptor 128D, đĩa R = {RADIUS_PX} px')
    c.legend(loc='upper center', bbox_to_anchor=(.5, -.08), ncols=2, frameon=False)
    for ax in axes:
        ax.set(xlim=(0, w), ylim=(0, h), aspect='equal', xlabel='x (px)', ylabel='y (px)')
    fig.suptitle(f'{args.image} · lưới 0,20 m/px ({w} × {h} px) · xoay 0°', fontweight='bold')

    path = create_run(args.output) / f'{Path(args.image).stem}_tau_{args.tau}px_partition.png'
    fig.savefig(path, dpi=130)
    print(path, counts, f'kept={len(kept)}')


if __name__ == '__main__':
    main()
