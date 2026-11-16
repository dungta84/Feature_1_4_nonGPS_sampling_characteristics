"""Draw the R(1) failures of a frozen tile retrieval run.

For each chosen method, one row per query whose top-1 tile has IoU < 0.5 with the true
footprint: the calibrated query, the top-1 tile, the best tile (highest true IoU) and the
whole image R with the three footprints. A map shows every failure as an arrow from the
true footprint centre to the top-1 tile centre. Reads only frozen outputs and inputs.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
from shapely.geometry import box

from experiments.rung_sac.audit_query_support import load_query, read_metadata
from experiments.rung_sac.build_database import create_run
from experiments.rung_sac.common import read_csv, verify_freeze
from experiments.rung_sac.crop_gallery import crop_windows, load_gallery
from experiments.rung_sac.crop_gallery_figures import draw_crop
from experiments.rung_sac.evaluate_retrieval import rectangle
from experiments.rung_sac.reference_grid import read_reference
from experiments.rung_sac.tile_retrieval import NAMES

COLORS = dict(truth='lime', top='red', best='deepskyblue')


def split(values, owner, count):
    bounds = np.searchsorted(owner, np.arange(count + 1))
    return [values[bounds[i]:bounds[i + 1]] for i in range(count)]


def run(args):
    verify_freeze(args.run)
    gallery, summary = load_gallery(args.gallery)
    evaluation = args.run / 'evaluation' / 'run'
    rows = [row for row in read_csv(evaluation / 'per_query.csv')
            if row['method'] in args.methods and float(row['iou_at_1']) < .5]
    truth = {row['image']: row for row in read_csv(args.registration)}
    metadata = {Path(row['SourceFile']).name: row for row in read_metadata(args.queries)}
    with np.load(args.run / 'inference' / 'similarity.npz') as data:
        scores = {method: data[method] for method in args.methods}
    with np.load(args.run / 'inference' / 'queries.npz') as data:
        queries = {key: data[key] for key in data.files}
    names = [row['image'] for row in read_csv(args.run / 'inference' / 'queries.csv')]
    query_xy = split(queries['xy'], queries['vertex_query'], len(names))
    query_medoid = split(queries['medoid'], queries['vertex_query'], len(names))

    _, rgb, valid = read_reference(args.reference)
    shown = np.where(valid[..., None], rgb, 255).astype(np.uint8)
    tw, th = summary['tile_wh_px']
    centers = gallery['crop_centers_px']
    tiles, _ = crop_windows(centers, np.ones((th, tw), bool), rgb, valid)
    tile_xy = split(gallery['xy'], gallery['vertex_crop'], len(tiles))
    tile_medoid = split(gallery['medoid'], gallery['vertex_crop'], len(tiles))
    height = rgb.shape[0]

    def footprint(name):
        row = truth[name]
        return rectangle((float(row['center_x_work_px']), float(row['center_y_work_px'])),
                         float(row['width_px']), float(row['length_px']), float(row['angle_ccw_deg']))

    def tile_box(index):
        x, y = centers[index]
        return box(x - tw / 2, y - th / 2, x + tw / 2, y + th / 2)

    output = create_run(args.run / 'failure_figures')
    for method in args.methods:
        failures = [row for row in rows if row['method'] == method]
        if not failures:
            continue
        fig, axes = plt.subplots(len(failures), 4, figsize=(13, 2.9 * len(failures)), layout='constrained',
                                 gridspec_kw=dict(width_ratios=[1.1, 1, 1, .45]), squeeze=False)
        for ax_row, row in zip(axes, failures):
            name, top, best = row['image'], int(row['top_tile']), int(row['best_tile'])
            number = names.index(name)
            query_rgb, query_valid, _, _ = load_query(metadata[name], summary['calibration'])
            draw_crop(ax_row[0], query_rgb, query_valid, name, query_xy[number], query_medoid[number], size=2)
            ax_row[0].set_title(f'Query {name} (north-up, calibrated)\n'
                                f'first relevant tile at rank {row["first_relevant_rank"]}', fontsize=9)
            for ax, index, kind, label in ((ax_row[1], top, 'top', 'Top-1 tile (wrong)'),
                                           (ax_row[2], best, 'best', 'Best tile (true IoU)')):
                draw_crop(ax, *tiles[index], index, tile_xy[index], tile_medoid[index], size=2)
                iou = float(row['iou_at_1']) if kind == 'top' else float(row['best_iou'])
                rank = int((scores[method][number] > scores[method][number, index]).sum()) + 1
                ax.set_title(f'{label}: tile {index}, rank {rank}\nIoU {iou:.2f}, score '
                             f'{scores[method][number, index]:.1f}', fontsize=9, color=COLORS[kind])
                for spine in ax.spines.values():
                    spine.set(visible=True, color=COLORS[kind], linewidth=3)
                ax.axis('on')
                ax.set(xticks=[], yticks=[])
            ax = ax_row[3]
            ax.imshow(shown, extent=(0, shown.shape[1], 0, height))
            for shape, kind in ((footprint(name), 'truth'), (tile_box(top), 'top'), (tile_box(best), 'best')):
                ax.plot(*shape.exterior.xy, color=COLORS[kind], lw=1.2)
            ax.set_title(f'{float(row["distance_m_at_1"]):.0f} m off', fontsize=9)
            ax.axis('off')
        fig.suptitle(f'{NAMES[method]}: {len(failures)} of {len(names)} queries wrong at rank 1 '
                     '(top-1 tile IoU < 0.5). Map: green = true footprint, red = top-1 tile, blue = best tile.\n'
                     'Dots: yellow = CC medoids, blue = other vertices with a full R = 80 px disk.', fontsize=10)
        fig.savefig(output / f'failures_{method}.png', dpi=72)
        plt.close(fig)

    fig, axes = plt.subplots(1, len(args.methods), figsize=(4 * len(args.methods), 13), layout='constrained',
                             squeeze=False)
    for ax, method in zip(axes[0], args.methods):
        ax.imshow(shown, extent=(0, shown.shape[1], 0, height))
        for index in range(len(tiles)):
            ax.plot(*tile_box(index).exterior.xy, color='white', lw=.4)
        failures = [row for row in rows if row['method'] == method]
        for row in failures:
            start = np.array(footprint(row['image']).centroid.coords[0])
            end = centers[int(row['top_tile'])]
            far = float(row['iou_at_1']) == 0
            ax.annotate('', end, start, arrowprops=dict(arrowstyle='->', color='red' if far else 'orange', lw=1.4,
                                                    connectionstyle=f'arc3,rad={.3 if far else 0}'))
            ax.plot(*start, 'o', color='lime', ms=4, mec='black', mew=.5)
            if far:
                ax.text(*start, ' ' + row['image'][:-4], color='white', fontsize=7, fontweight='bold')
        ax.set_title(f'{NAMES[method]}\n{len(failures)} failures at rank 1 '
                     f'({sum(float(r["iou_at_1"]) == 0 for r in failures)} with no overlap)', fontsize=9)
        ax.set(xlabel='x (px, 0.20 m)', ylabel='y (px, 0.20 m)')
    fig.suptitle('Rank-1 failures: green dot = true query centre, arrow = to the top-1 tile centre\n'
                 '(orange: tile overlaps the truth but IoU < 0.5; red: no overlap); white frames = the 24 tiles',
                 fontsize=10)
    fig.savefig(output / 'failure_map.png', dpi=110)
    plt.close(fig)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('run', 'gallery', 'queries', 'reference', 'registration'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    parser.add_argument('--methods', nargs='+', default=['best_pair', 'top5_mean_raw'])
    try:
        print(f'Failure figures: {run(parser.parse_args())}')
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f'Failure figures failed: {exc}\n')


if __name__ == '__main__':
    main()
