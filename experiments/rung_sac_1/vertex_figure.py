"""Rung Sac demo 1: every Voronoi (order-three GVD) vertex on image R, next to a zoomed window.

Left: the whole image R strip with all raw vertices and the database vertices, the zoom window in red.
Right: the zoom window with canopy hull outlines, raw vertices, database vertices and their disks R.
Reads a database run of `rung_sac_1.build_database` and its raw-vertex cache; writes into that run's
`figures/` folder (new files only).
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection, PatchCollection
from matplotlib.patches import Circle, Rectangle
import numpy as np

from core.common import read_json
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, read_reference
from experiments.rung_sac.river_bank_vertices import canopy_and_hulls
from experiments.rung_sac_1.build_database import RUNS_ROOT, usable_mask

RAW, DB, BOX = '#00e5ff', '#ffd400', '#ff2d2d'


def raw_rows(summary):
    """Raw vertices of the cache entry matching this run's image hash and threshold."""
    for path in sorted((RUNS_ROOT / 'raw_vertices').glob('*.json')):
        saved = read_json(path)
        key = saved['key']
        if key['source_sha256'] == summary['source_sha256'] and \
                abs(key.get('veg_threshold', -1) - summary['candidates']['otsu_used']) < 1e-9:
            return saved['checked']
    raise ValueError('No raw-vertex cache for this run')


def best_window(db_xy, valid, size):
    """Upper-left corner of the size x size window with the most database vertices, mostly valid."""
    h, w = valid.shape
    best, corner = -1, (0, 0)
    for y in range(0, h - size, size // 8):
        for x in range(0, w - size, size // 8):
            if valid[y:y + size, x:x + size].mean() < .97:
                continue
            n = np.count_nonzero((db_xy[:, 0] >= x) & (db_xy[:, 0] < x + size) &
                                 (db_xy[:, 1] >= y) & (db_xy[:, 1] < y + size))
            if n > best:
                best, corner = n, (x, y)
    return corner


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--reference', required=True, type=lambda p: Path(p).resolve())
    parser.add_argument('--run', type=lambda p: Path(p).resolve(), default=RUNS_ROOT / 'run')
    parser.add_argument('--pair', default='tau_s_20px_R_80px')
    parser.add_argument('--window', type=int, default=400, help='zoom window side in working pixels')
    parser.add_argument('--corner', type=int, nargs=2, help='zoom window upper-left (column row); default: densest')
    args = parser.parse_args()

    summary = read_json(args.run / 'summary.json')
    settings = summary['settings']
    grid, rgb, alpha_valid = read_reference(args.reference)
    valid, _ = usable_mask(rgb, alpha_valid, settings['white_min_rgb'])
    h, w = valid.shape
    _, hulls = canopy_and_hulls(rgb, valid, summary['candidates']['otsu_used'])

    raw = np.array([[r['x_m'], r['y_m']] for r in raw_rows(summary)]) / ANALYSIS_GSD_M
    raw[:, 1] = h - raw[:, 1]
    pair = read_json(args.run / args.pair / 'summary.json')
    radius = pair['config']['radius_px']
    db = np.load(args.run / args.pair / 'database' / 'reference_descriptors.npz')['centers_px'].copy()
    db[:, 1] = h - db[:, 1]
    inside = (raw[:, 0] >= 0) & (raw[:, 0] < w) & (raw[:, 1] >= 0) & (raw[:, 1] < h)
    on_valid = np.zeros(len(raw), bool)
    on_valid[inside] = valid[raw[inside, 1].astype(int), raw[inside, 0].astype(int)]

    size = args.window
    x0, y0 = args.corner or best_window(db, valid, size)
    shown = np.where(valid[..., None], rgb, 255).astype(np.uint8)

    fig = plt.figure(figsize=(17, 13.5), layout='constrained')
    left, right = fig.subfigures(1, 2, width_ratios=[1, 2.15])
    a = left.subplots()
    a.imshow(shown)
    a.scatter(*raw[on_valid].T, s=1.2, c=RAW, lw=0, label=f'Voronoi vertices on image R: {on_valid.sum():,}')
    a.scatter(*db.T, s=9, c=DB, ec='black', lw=.3, label=f'database vertices: {len(db)}')
    a.add_patch(Rectangle((x0, y0), size, size, fill=False, ec=BOX, lw=1.8))
    a.set(xlim=(0, w), ylim=(h, 0), title='Whole image R', xlabel='column (px, 0.20 m)', ylabel='row (px)')
    a.legend(loc='upper right', fontsize=8, markerscale=3, framealpha=.92)

    b = right.subplots()
    b.imshow(shown)
    segments = [np.c_[np.asarray(g.exterior.xy[0]) / ANALYSIS_GSD_M, h - np.asarray(g.exterior.xy[1]) / ANALYSIS_GSD_M]
                for g in hulls.values() if g.geom_type == 'Polygon']
    b.add_collection(LineCollection(segments, colors='white', lw=.6, alpha=.75))
    zoom_db = db[(db[:, 0] > x0 - radius) & (db[:, 0] < x0 + size + radius) &
                 (db[:, 1] > y0 - radius) & (db[:, 1] < y0 + size + radius)]
    b.add_collection(PatchCollection([Circle(p, radius) for p in zoom_db], facecolor='none',
                                     edgecolor=DB, lw=1, ls='--', alpha=.9))
    b.scatter(*raw[on_valid].T, s=16, c=RAW, ec='black', lw=.3, label='Voronoi vertex (order-three GVD)')
    b.scatter(*db.T, s=110, c=DB, ec='black', lw=1, marker='*', zorder=3,
              label=f'database vertex (CC medoid, tau_s = {pair["config"]["tau_s_px"]} px)')
    b.plot([], [], c='white', lw=.8, label='canopy convex hull')
    b.plot([], [], c=DB, ls='--', lw=1, label=f'descriptor disk R = {radius} px ({radius * ANALYSIS_GSD_M:g} m)')
    b.set(xlim=(x0, x0 + size), ylim=(y0 + size, y0), xlabel='column (px)', ylabel='row (px)',
          title=f'Zoom: {size} x {size} px ({size * ANALYSIS_GSD_M:g} x {size * ANALYSIS_GSD_M:g} m) '
                f'at column {x0}, row {y0}')
    b.legend(loc='lower left', fontsize=10, framealpha=.92)
    fig.suptitle(f'Rung Sac demo 1 image R: Voronoi vertices and database ({args.pair}); '
                 f'canopy Otsu {summary["candidates"]["otsu_used"]:.2f} on non-white valid pixels',
                 fontweight='bold')
    out = args.run / 'figures' / f'voronoi_vertices_zoom_{args.pair}_c{x0}_r{y0}.png'
    if out.exists():
        raise FileExistsError(out)
    fig.savefig(out, dpi=130)
    plt.close(fig)
    print(out)


if __name__ == '__main__':
    main()
