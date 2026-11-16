"""Draw the crop gallery: an overview map of the crop centres and contact sheets of every crop.

Each crop shows its centre (the reference Voronoi vertex) and the CC medoids found in it.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np

from experiments.rung_sac.build_database import RUNS_ROOT, create_run
from experiments.rung_sac.audit_query_support import footprint_mask
from experiments.rung_sac.crop_gallery import crop_windows, load_gallery
from experiments.rung_sac.evaluate_retrieval import rectangle
from experiments.rung_sac.reference_grid import read_reference

PER_SHEET = (6, 7)  # rows, columns of crops on one contact sheet


def draw_crop(ax, rgb, mask, ident, xy, medoid, size=1):
    h, w = rgb.shape[:2]
    ax.imshow(rgb)
    # White inside the frame is outside the orthomosaic strip, not part of the crop.
    ax.contour(mask, levels=[.5], colors='black', linewidths=.6)
    # Vertex positions are pixels from the crop centre, x east and y north.
    cols, rows = w / 2 + xy[:, 0], h / 2 - xy[:, 1]
    ax.scatter(cols[~medoid], rows[~medoid], s=3 * size, c='#7fdbff', edgecolors='black', linewidths=.3 * (size > 1))
    ax.scatter(cols[medoid], rows[medoid], s=10 * size, c='#ffdc00', edgecolors='black', linewidths=.3 * size ** .5)
    ax.plot(w / 2, h / 2, marker='+', ms=12, mew=2, color='red')
    ax.set_title(f'crop {ident}', fontsize=8)
    ax.axis('off')


def run(args):
    gallery, summary = load_gallery(args.gallery)
    calibration = summary['calibration']
    _, rgb, valid = read_reference(args.reference)
    mask = footprint_mask(calibration['native_size_wh'], calibration['angle_ccw_deg'], calibration['px_per_native_px'])
    crops, centers = crop_windows(gallery['crop_centers_px'], mask, rgb, valid)
    if not np.allclose(centers, gallery['crop_centers_px']):
        raise ValueError('Re-cut crops do not sit on the gallery centres')
    output = create_run(RUNS_ROOT / 'crop_gallery_figures')

    height = rgb.shape[0]
    fig, ax = plt.subplots(figsize=(6, 16), layout='constrained')
    ax.imshow(rgb, extent=(0, rgb.shape[1], 0, height))
    width = calibration['px_per_native_px'] * calibration['native_size_wh'][0]
    length = calibration['px_per_native_px'] * calibration['native_size_wh'][1]
    for center in centers[::20]:  # a few footprints show the crop size without hiding the map
        ax.plot(*rectangle(center, width, length, calibration['angle_ccw_deg']).exterior.xy, color='white', lw=.6)
    ax.scatter(*centers.T, s=8, c='red', label=f'Crop centres ({len(centers)} Voronoi vertices)')
    ax.set(title='Crop gallery on the orthomosaic\n(white: every 20th crop footprint)',
           xlabel='x (px, 0.20 m)', ylabel='y (px, 0.20 m)')
    ax.legend(loc='lower left', fontsize=8)
    fig.savefig(output / 'overview.png', dpi=150)
    plt.close(fig)

    bounds = np.searchsorted(gallery['vertex_crop'], np.arange(len(crops) + 1))
    rows, cols = PER_SHEET
    per = rows * cols
    for sheet, start in enumerate(range(0, len(crops), per), 1):
        fig, axes = plt.subplots(rows, cols, figsize=(cols * 2.6, rows * 2.3), layout='constrained')
        for ax, index in zip(axes.ravel(), range(start, start + per)):
            if index >= len(crops):
                ax.axis('off')
                continue
            part = slice(bounds[index], bounds[index + 1])
            draw_crop(ax, crops[index][0], mask, int(gallery['crop_ids'][index]), gallery['xy'][part], gallery['medoid'][part])
        fig.suptitle(f'Crops {start + 1}-{min(start + per, len(crops))} of {len(crops)}: red + = crop centre '
                     '(reference Voronoi vertex), yellow = CC medoids (tau_s = 20 px), blue = other vertices; '
                     'black frame = crop footprint, white inside it = outside the orthomosaic',
                     fontsize=10)
        fig.savefig(output / f'contact_sheet_{sheet}.png', dpi=110)
        plt.close(fig)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('gallery', 'reference'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    print(f'Gallery figures: {run(parser.parse_args())}')


if __name__ == '__main__':
    main()
