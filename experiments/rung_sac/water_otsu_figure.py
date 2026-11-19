"""Compare canopy segmentation with valid-pixel Otsu (river included) and Otsu without the river.

The river is found from the first threshold as in `river_bank_vertices` (non-canopy valid pixels,
`extract_main_river`, core 20 px, shore 10 px). Top row: histograms of the Lab feature (-a*) with
each threshold. Bottom row: the whole image R, its canopy mask and its canopy convex hulls under
each threshold. Writes to a fresh run under runs/water_otsu/.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
from scipy import ndimage as ndi
from skimage import color

from experiments.algo_1.river_tree_research.code.main_river import extract_main_river
from experiments.rung_sac.build_database import RUNS_ROOT, create_run, valid_otsu
from experiments.rung_sac.otsu_comparison_figure import segment
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, read_reference
from gvd_uav.image_io import SegmentationParams


def run(args):
    _, rgb, valid = read_reference(args.reference)
    feature = ndi.gaussian_filter(-color.rgb2lab(rgb.astype(float) / 255)[..., 1],
                                  SegmentationParams().feature_sigma_m / ANALYSIS_GSD_M)
    with_river = valid_otsu(rgb, valid)
    canopy, _, _ = segment(rgb, valid, with_river)
    river = extract_main_river(valid & ~canopy, args.core_px, args.shore_px)[0]['main_river_expanded']
    without_river = valid_otsu(rgb, valid & ~river)
    land = valid & ~river

    fig = plt.figure(figsize=(18, 11), layout='constrained')
    grid = fig.add_gridspec(2, 4, height_ratios=[1, 1.6])
    bins = np.linspace(feature[valid].min(), feature[valid].max(), 120)
    for start, values, title, threshold, colour in (
            (0, feature[valid], 'Valid pixels, river included', with_river, 'tab:red'),
            (2, feature[land], 'Valid pixels without the river', without_river, 'tab:blue')):
        ax = fig.add_subplot(grid[0, start:start + 2])
        ax.hist(values, bins=bins, color='0.55', label='pixels in the histogram')
        if start == 0:
            ax.hist(feature[river & valid], bins=bins, color='#4c9be8', alpha=.8, label='river pixels')
        ax.axvline(threshold, color=colour, lw=2, label=f'Otsu threshold = {threshold:.2f}')
        ax.set(title=f'{title}: {values.size:,} pixels; {100 * (feature[land] > threshold).mean():.1f}% of land '
                     f'pixels above the threshold', xlabel='Lab feature -a* (greener to the right)',
               ylabel='pixel count', yscale='log')
        ax.legend()

    shown = np.where(valid[..., None], rgb, 255).astype(np.uint8)
    h = valid.shape[0]
    for start, (threshold, label, colour) in zip((0, 2), ((with_river, 'River included', 'tab:red'),
                                                          (without_river, 'River excluded', 'tab:blue'))):
        canopy, hulls, _ = segment(rgb, valid, threshold)
        ax_mask, ax_hull = fig.add_subplot(grid[1, start]), fig.add_subplot(grid[1, start + 1])
        mask_rgb = np.full(canopy.shape + (3,), 255, np.uint8)  # white = NoData
        mask_rgb[valid] = (230, 200, 150)  # tan = gap between crowns
        mask_rgb[river & valid] = (110, 170, 230)  # blue = river
        mask_rgb[canopy] = (20, 110, 40)  # green = canopy
        ax_mask.imshow(mask_rgb)
        ax_mask.set_title(f'{label} ({threshold:.2f})\ncanopy: {100 * canopy[land].mean():.1f}% of land pixels',
                          color=colour)
        ax_hull.imshow(shown)
        for hull in hulls:  # hull coordinates are metres, y up from the lower edge of the grid
            x, y = np.asarray(hull.exterior.coords).T / ANALYSIS_GSD_M
            ax_hull.plot(x, h - y, color=colour, lw=.8)
        ax_hull.set_title(f'{label} ({threshold:.2f})\n{len(hulls)} canopy hulls', color=colour)
        for ax in (ax_mask, ax_hull):
            ax.axis('off')
    fig.suptitle(f'{Path(args.reference).name}: Otsu threshold with and without the river pixels\n'
                 'bottom row: green = canopy, tan = gap between crowns, blue = river, white = NoData',
                 fontweight='bold')
    output = create_run(RUNS_ROOT.parent / 'water_otsu')
    path = output / 'water_otsu_comparison.png'
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--reference', required=True, type=lambda p: Path(p).resolve())
    parser.add_argument('--core-px', type=float, default=20)
    parser.add_argument('--shore-px', type=float, default=10)
    print(run(parser.parse_args()))


if __name__ == '__main__':
    main()
