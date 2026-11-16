"""Compare canopy segmentation of image R with whole-image Otsu (NoData included) and valid-pixel Otsu.

Top row: histograms of the Lab feature (-a*) with both thresholds. Bottom row: one zoom
window of image R, its canopy mask and canopy convex hulls under each threshold.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
from scipy import ndimage as ndi
from skimage import color, filters

from gvd_uav.canopy_regions import find_canopy_regions
from gvd_uav.image_io import SegmentationParams, segment_rgb
from experiments.rung_sac.build_database import RUNS_ROOT, create_run, valid_otsu
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, read_reference

ZOOM = np.s_[1700:2300, 330:930]  # rows, columns of the working grid (row 0 at the top)


def segment(rgb, valid, threshold):
    """Canopy mask and convex hulls of one window at a fixed Lab threshold."""
    result = segment_rgb(rgb.astype(float) / 255, ANALYSIS_GSD_M, SegmentationParams(
        veg_feature='lab', region_mode='crowns', veg_threshold=threshold))
    result.raster.labels[~valid] = 0
    canopy = result.canopy & valid
    hulls = [geom.convex_hull for geom in find_canopy_regions(result.raster).geoms.values()]
    return canopy, hulls, result.raster.extent()


def run(args):
    _, rgb, valid = read_reference(args.reference)
    feature = ndi.gaussian_filter(-color.rgb2lab(rgb.astype(float) / 255)[..., 1],
                                  SegmentationParams().feature_sigma_m / ANALYSIS_GSD_M)
    old = float(filters.threshold_otsu(feature))
    new = valid_otsu(rgb, valid)
    if abs(new - float(filters.threshold_otsu(feature[valid]))) > 1e-9:
        raise ValueError('valid_otsu no longer matches Otsu on the valid pixels')
    output = create_run(RUNS_ROOT / 'otsu_comparison')

    fig = plt.figure(figsize=(17, 11), layout='constrained')
    grid = fig.add_gridspec(2, 4, height_ratios=[1, 1.5])
    bins = np.linspace(feature.min(), feature.max(), 120)
    panels = [(fig.add_subplot(grid[0, :2]), feature.ravel(), 'All pixels, white NoData included', old, 'tab:red'),
              (fig.add_subplot(grid[0, 2:]), feature[valid], 'Valid pixels only', new, 'tab:blue')]
    for ax, values, title, threshold, colour in panels:
        ax.hist(values, bins=bins, color='0.55')
        ax.axvline(threshold, color=colour, lw=2, label=f'Otsu threshold = {threshold:.2f}')
        share = 100 * (feature[valid] > threshold).mean()
        ax.set(title=f'{title}: {values.size:,} pixels; {share:.1f}% of valid pixels above the threshold',
               xlabel='Lab feature -a* (greener to the right)', ylabel='pixel count', yscale='log')
        ax.legend()

    window_rgb, window_valid = rgb[ZOOM], valid[ZOOM]
    shown = np.where(window_valid[..., None], window_rgb, 255).astype(np.uint8)
    h = window_valid.shape[0]
    for start, (threshold, label, colour) in zip((0, 2), ((old, 'Whole-image Otsu', 'tab:red'),
                                                          (new, 'Valid-pixel Otsu', 'tab:blue'))):
        canopy, hulls, _ = segment(window_rgb, window_valid, threshold)
        ax_mask, ax_hull = fig.add_subplot(grid[1, start]), fig.add_subplot(grid[1, start + 1])
        mask_rgb = np.full(canopy.shape + (3,), 255, np.uint8)  # white = NoData
        mask_rgb[window_valid] = (230, 200, 150)  # tan = gap between crowns
        mask_rgb[canopy] = (20, 110, 40)  # green = canopy
        ax_mask.imshow(mask_rgb)
        ax_mask.set_title(f'{label} ({threshold:.2f})\ncanopy mask: {100 * canopy[window_valid].mean():.1f}% canopy',
                          color=colour)
        ax_hull.imshow(shown)
        for hull in hulls:  # hull coordinates are metres, y up from the window's lower edge
            x, y = np.asarray(hull.exterior.coords).T / ANALYSIS_GSD_M
            ax_hull.plot(x, h - y, color=colour, lw=1)
        ax_hull.set_title(f'{label} ({threshold:.2f})\n{len(hulls)} canopy hulls in this window', color=colour)
        for ax in (ax_mask, ax_hull):
            ax.axis('off')
    fig.suptitle('Rung Sac image R: Otsu threshold with and without white NoData pixels\n'
                 'bottom row: one 600 x 600 px window (120 x 120 m); green = canopy, tan = gap, white = NoData',
                 fontweight='bold')
    fig.savefig(output / 'otsu_comparison.png', dpi=110)
    plt.close(fig)

    shown = np.where(valid[..., None], rgb, 255).astype(np.uint8)
    for threshold, name, label, colour in ((old, 'otsu_old', 'Old: whole-image Otsu', 'red'),
                                           (new, 'otsu_new', 'New: valid-pixel Otsu', 'blue')):
        canopy, hulls, _ = segment(rgb, valid, threshold)
        mask_rgb = np.full(canopy.shape + (3,), 255, np.uint8)
        mask_rgb[valid] = (230, 200, 150)
        mask_rgb[canopy] = (20, 110, 40)
        fig, (ax_mask, ax_hull) = plt.subplots(1, 2, figsize=(9, 14), layout='constrained')
        ax_mask.imshow(mask_rgb)
        ax_mask.set_title(f'Canopy mask: {100 * canopy[valid].mean():.1f}% canopy\n'
                          'green = canopy, tan = gap, white = NoData')
        ax_hull.imshow(shown)
        for hull in hulls:  # metres, y up from the map's lower edge
            x, y = np.asarray(hull.exterior.coords).T / ANALYSIS_GSD_M
            ax_hull.plot(x, valid.shape[0] - y, color=colour, lw=.4)
        ax_hull.set_title(f'{len(hulls):,} canopy hulls')
        for ax in (ax_mask, ax_hull):
            ax.axis('off')
        fig.suptitle(f'Rung Sac image R, {label} = {threshold:.2f}', fontweight='bold')
        fig.savefig(output / f'{name}.png', dpi=150)
        plt.close(fig)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', required=True, type=lambda path: Path(path).resolve())
    print(f'Otsu comparison: {run(parser.parse_args())}')


if __name__ == '__main__':
    main()
