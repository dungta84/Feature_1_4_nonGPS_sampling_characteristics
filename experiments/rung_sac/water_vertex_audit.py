"""Where do the image R Voronoi vertices fall relative to the river? A diagnostic, no algorithm change.

Builds the raw vertices of one image R exactly as `build_database --valid-otsu` does, takes water as
the valid non-canopy pixels, keeps only the wide river with `extract_main_river` (EDT core of
radius `--core-px`, shore band `--shore-px` kept as bank), and counts raw, supported and CC-medoid
vertices in the river interior, in the shore band and elsewhere. Writes a figure and counts to a
fresh run under runs/water_audit/.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np

from core.common import descriptor_config, write_json
from experiments.algo_1.river_tree_research.code.main_river import extract_main_river
from experiments.rung_sac.build_database import (RUNS_ROOT, create_run, raw_vertices, select, sha256,
                                                 valid_otsu)
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, read_reference
from gvd_uav.image_io import SegmentationParams, segment_rgb

ZONES = ('river', 'shore', 'land')


def zone_of(rows, zones, height):
    """Zone index of each vertex; x_m, y_m are metres from the lower-left corner of the grid."""
    out = []
    for row in rows:
        col = int(np.clip(row['x_m'] / ANALYSIS_GSD_M, 0, zones.shape[1] - 1))
        r = int(np.clip(height - row['y_m'] / ANALYSIS_GSD_M, 0, zones.shape[0] - 1))
        out.append(int(zones[r, col]))
    return np.array(out, dtype=int)


def run(args):
    grid, rgb, valid = read_reference(args.reference)
    threshold = valid_otsu(rgb, valid)
    checked, _, hull_count, _ = raw_vertices(sha256(args.reference), rgb, valid, RUNS_ROOT / 'raw_vertices', threshold)
    config = descriptor_config(args.tau, args.radius)
    supported, _, _, assignments = select(checked, valid, config)
    medoids = [row for row in assignments if row['retained']]

    canopy = segment_rgb(rgb.astype(float) / 255, ANALYSIS_GSD_M, SegmentationParams(
        veg_feature='lab', region_mode='crowns', veg_threshold=threshold)).raster.labels > 0
    water = valid & ~canopy
    river = extract_main_river(water, args.core_px, args.shore_px)[0]
    zones = np.full(valid.shape, 2)  # land
    zones[river['main_river_expanded']] = 1  # shore band of the wide river
    zones[river['excluded_main_river']] = 0  # river interior
    h = valid.shape[0]

    counts = {}
    for name, rows in (('raw', checked), ('supported', supported), ('medoid', medoids)):
        z = zone_of(rows, zones, h)
        counts[name] = {zone: int((z == i).sum()) for i, zone in enumerate(ZONES)} | dict(total=len(rows))

    output = create_run(RUNS_ROOT.parent / 'water_audit')
    write_json(output / 'counts.json', dict(
        reference=str(args.reference), analysis_size_wh=list(grid.analysis_size_wh), valid_px=int(valid.sum()),
        veg_threshold=threshold, hull_count=hull_count, tau_s_px=args.tau, radius_px=args.radius,
        core_px=args.core_px, shore_px=args.shore_px,
        river_px=int(river['excluded_main_river'].sum()), shore_band_px=int((zones == 1).sum()), counts=counts))

    shown = np.where(valid[..., None], rgb, 255).astype(np.uint8).copy()
    tint = shown.astype(float)
    tint[zones == 0] = .5 * tint[zones == 0] + .5 * np.array([0, 120, 255])
    tint[zones == 1] = .5 * tint[zones == 1] + .5 * np.array([255, 215, 0])
    fig, axes = plt.subplots(1, 2, figsize=(17, 7.5), layout='constrained')
    colours = ('#ff2d2d', '#ffd400', 'black')
    for ax, rows, title in ((axes[0], checked, 'raw order-three vertices'),
                            (axes[1], medoids, f'CC medoids after the R = {args.radius:g} px support check')):
        ax.imshow(tint.astype(np.uint8))
        z = zone_of(rows, zones, h)
        xy = np.array([[r['x_m'] / ANALYSIS_GSD_M, h - r['y_m'] / ANALYSIS_GSD_M] for r in rows]).reshape(-1, 2)
        for i, zone in enumerate(ZONES):
            pick = z == i
            ax.scatter(*xy[pick].T, s=10 if rows is checked else 28, c=colours[i], ec='white', lw=.4,
                       label=f'{zone}: {pick.sum()}')
        ax.set(title=f'{title} ({len(rows)})', xlabel='column (working-grid px)', ylabel='row (px)')
        ax.legend(loc='lower left', framealpha=.9)
    fig.suptitle(f'{Path(args.reference).name}: Voronoi vertices against the river (blue: interior, '
                 f'more than {args.shore_px * ANALYSIS_GSD_M:g} m from the bank; yellow: shore band); '
                 f'{hull_count} canopy hulls, valid-pixel Otsu {threshold:.2f}', fontweight='bold')
    fig.savefig(output / 'water_vertices.png', dpi=130)
    plt.close(fig)
    return output, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--reference', required=True, type=lambda p: Path(p).resolve())
    parser.add_argument('--tau', type=float, default=20)
    parser.add_argument('--radius', type=float, default=80)
    parser.add_argument('--core-px', type=float, default=20, help='river core clearance (20 px = 4 m)')
    parser.add_argument('--shore-px', type=float, default=10, help='shore band kept as bank (10 px = 2 m)')
    output, counts = run(parser.parse_args())
    print(output)
    print(counts)


if __name__ == '__main__':
    main()
