"""Draw the descriptor disc (radius R) around every vertex of one Rung Sac database on image R.

Left: the whole map with a blue zoom box. Right: the zoom window. Centres are black dots
with a white edge; discs are white circles.
"""

import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import EllipseCollection
import numpy as np

from core.common import read_json
from experiments.rung_sac.build_database import RUNS_ROOT, create_run
from experiments.rung_sac.reference_grid import read_reference

ZOOM = (330, 930, 1700, 2300)  # x0, x1, y0, y1 in working-grid pixels, row 0 at the top


def run(args):
    summary = read_json(args.database / 'summary.json')
    if summary['status'] != 'ready':
        raise ValueError('Database is not ready')
    tau, radius = summary['config']['tau_s_px'], summary['config']['radius_px']
    grid, rgb, valid = read_reference(args.reference)
    scale = np.asarray(grid.analysis_size_wh) / grid.native_size_wh
    with (args.database / 'candidate_coordinates.csv').open(encoding='utf-8') as stream:
        points = np.array([[float(r['native_col_px']), float(r['native_row_px'])] for r in csv.DictReader(stream)]) * scale
    if len(points) != summary['descriptor_count']:
        raise ValueError('Coordinate table and database disagree on the vertex count')
    h, w = valid.shape
    shown = np.where(valid[..., None], rgb, 255).astype(np.uint8)
    x0, x1, y0, y1 = ZOOM
    otsu = summary.get('veg_threshold')
    otsu_text = f'valid-pixel Otsu {otsu:.2f}' if otsu is not None else 'whole-image Otsu'

    fig, (a, b) = plt.subplots(1, 2, figsize=(15, 11), layout='constrained', width_ratios=[.42, 1])
    for ax, lw, size, edge in ((a, .6, 6, .5), (b, 1.4, 36, 1.2)):
        ax.imshow(shown)
        ax.add_collection(EllipseCollection(2 * radius, 2 * radius, 0, units='xy', offsets=points,
                                            offset_transform=ax.transData, facecolors='none',
                                            edgecolors='white', linewidths=lw))
        ax.scatter(*points.T, s=size, c='black', ec='white', lw=edge, zorder=3)
        ax.set(xlabel='column (working-grid px)', ylabel='row (px)', aspect='equal')
    a.set(xlim=(0, w), ylim=(h, 0), title=f'Whole map: {len(points)} vertices')
    a.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec='#0057ff', lw=2, zorder=4))
    b.set(xlim=(x0, x1), ylim=(y1, y0), title=f'Zoom 600 x 600 px (blue box): one disc of R = {radius:g} px per vertex')
    for spine in b.spines.values():
        spine.set(color='#0057ff', lw=2)
    fig.suptitle(f'Rung Sac: descriptor region of every reference vertex, tau_s = {tau:g} px, R = {radius:g} px, '
                 f'{otsu_text}, grid 0.20 m/px', fontweight='bold')
    output = create_run(RUNS_ROOT / 'reference_descriptor_regions')
    path = output / f'reference_descriptor_regions_tau_s_{tau:g}px_R_{radius:g}px.png'
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('database', 'reference'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    print(f'Descriptor regions: {run(parser.parse_args())}')


if __name__ == '__main__':
    main()
