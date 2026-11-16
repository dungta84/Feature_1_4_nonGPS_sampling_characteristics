"""Cut image R into north-up, query-sized tiles and describe each tile like a query.

One tile per row, centred on the forest strip of that row; rows step `--stride-px`
from north to south and the last row touches the southern edge. Each tile goes through
the same steps as a query: Lab/Otsu on valid pixels, hulls, GVD, full-disk support,
CC medoids and raw 128D blocks. No image R Voronoi vertices are needed.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path
from time import perf_counter

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
from shapely.geometry import box

from core.common import descriptor_config, read_json, write_json
from experiments.rung_sac.audit_query_support import RADIUS_PX
from experiments.rung_sac.build_database import RUNS_ROOT, create_run, sha256
from experiments.rung_sac.common import read_csv, write_csv
from experiments.rung_sac.crop_gallery import crop_windows, describe_image
from experiments.rung_sac.crop_gallery_figures import draw_crop
from experiments.rung_sac.evaluate_retrieval import iou, rectangle
from experiments.rung_sac.reference_grid import read_reference
from experiments.rung_sac.register_queries import PROTOCOL

PER_SHEET = (4, 6)  # rows, columns of tiles on one contact sheet


def tile_centers(valid, tile_wh, stride):
    """Lower-left pixel centres of one tile per row, centred on that row's valid columns."""
    h, w = valid.shape
    tw, th = tile_wh
    tops = np.unique(np.minimum(np.arange(0, h - th + stride, stride), h - th))
    centers = []
    for top in tops:
        columns = np.flatnonzero(valid[top:top + th].any(axis=0))
        if len(columns):
            middle = (columns[0] + columns[-1] + 1) / 2
            centers.append((min(max(middle, tw / 2), w - tw / 2), h - top - th / 2))
    return np.array(centers, dtype=float).reshape(-1, 2)


def figures(output, rgb, valid, crops, centers, tile_wh, described):
    h = valid.shape[0]
    shown = np.where(valid[..., None], rgb, 255).astype(np.uint8)
    fig, ax = plt.subplots(figsize=(6, 16), layout='constrained')
    ax.imshow(shown, extent=(0, shown.shape[1], 0, h))
    for number, (x, y) in enumerate(centers):
        ax.plot(*box(x - tile_wh[0] / 2, y - tile_wh[1] / 2, x + tile_wh[0] / 2, y + tile_wh[1] / 2).exterior.xy,
                color='red' if number % 2 else 'blue', lw=1)
        ax.text(x, y, str(number), color='white', fontsize=8, ha='center', va='center', fontweight='bold')
    ax.set(title=f'{len(centers)} north-up tiles of {tile_wh[0]} x {tile_wh[1]} px on image R\n'
                 '(alternating red and blue frames)', xlabel='x (px, 0.20 m)', ylabel='y (px, 0.20 m)')
    fig.savefig(output / 'overview.png', dpi=150)
    plt.close(fig)

    rows, cols = PER_SHEET
    per = rows * cols
    for sheet, start in enumerate(range(0, len(crops), per), 1):
        fig, axes = plt.subplots(rows, cols, figsize=(cols * 2.8, rows * 2.4), layout='constrained')
        for ax, index in zip(axes.ravel(), range(start, start + per)):
            if index >= len(crops):
                ax.axis('off')
                continue
            item = described[index]
            draw_crop(ax, crops[index][0], crops[index][1], index, item['xy'], item['medoid'])
        fig.suptitle(f'Tiles {start}-{min(start + per, len(crops)) - 1} of {len(crops)}: red + = tile centre, '
                     'yellow = CC medoids (tau_s = 20 px), blue = other vertices; white = outside the orthomosaic',
                     fontsize=10)
        fig.savefig(output / f'contact_sheet_{sheet}.png', dpi=110)
        plt.close(fig)

    folder = output / 'tiles'
    folder.mkdir()
    for index, ((tile_rgb, tile_valid), item) in enumerate(zip(crops, described)):
        fig, ax = plt.subplots(figsize=(8, 6.4), layout='constrained')
        draw_crop(ax, tile_rgb, tile_valid, index, item['xy'], item['medoid'], size=5)
        ax.set_title(f'Tile {index}: {len(item["xy"])} Voronoi vertices with a full R = 80 px disk (blue), '
                     f'{int(item["medoid"].sum())} of them CC medoids (yellow); Otsu {item["threshold"]:.2f}', fontsize=10)
        fig.savefig(folder / f'tile_{index:02d}.png', dpi=110)
        plt.close(fig)


def build(args):
    started = perf_counter()
    calibration = read_json(args.calibration)
    image_hash = sha256(args.reference)
    if calibration['reference_sha256'] != image_hash:
        raise ValueError('Calibration was made on another reference image')
    # Query footprint in working pixels; the long side lies east-west, across the strip, as in the queries.
    tile_wh = tuple(int(round(calibration['px_per_native_px'] * n)) for n in calibration['native_size_wh'])
    config = descriptor_config(PROTOCOL['tau_s_px'], RADIUS_PX)
    _, rgb, valid = read_reference(args.reference)
    centers = tile_centers(valid, tile_wh, args.stride_px)
    mask = np.ones(tile_wh[::-1], dtype=bool)
    crops, centers = crop_windows(centers, mask, rgb, valid)
    fractions = np.array([crop_valid.mean() for _, crop_valid in crops])
    keep = fractions >= args.min_valid
    crops, centers, fractions = [c for c, k in zip(crops, keep) if k], centers[keep], fractions[keep]

    folder = RUNS_ROOT / f'tile_gallery_stride_{args.stride_px}px'
    run = create_run(folder)
    with ProcessPoolExecutor(max_workers=4) as pool:
        described = list(pool.map(describe_image, *zip(*crops), repeat(config), repeat(folder / 'raw_vertices')))
    covered = np.zeros_like(valid)
    h = valid.shape[0]
    for x, y in centers:
        top, left = int(round(h - y - tile_wh[1] / 2)), int(round(x - tile_wh[0] / 2))
        covered[top:top + tile_wh[1], left:left + tile_wh[0]] = True

    np.savez_compressed(
        run / 'gallery.npz', crop_ids=np.arange(len(crops)), crop_centers_px=centers,
        vertex_crop=np.repeat(np.arange(len(crops)), [len(item['xy']) for item in described]),
        **{key: np.concatenate([item[key] for item in described]) for key in ('xy', 'medoid', 'W_geom', 'W_app')})
    rows = [dict(tile_id=index, center_x_work_px=float(x), center_y_work_px=float(y), valid_fraction=float(fraction),
                 otsu_threshold=item['threshold'], canopy_hulls=item['hulls'], supported_vertices=len(item['xy']),
                 medoids=int(item['medoid'].sum()), failure=item['failure'])
            for index, ((x, y), fraction, item) in enumerate(zip(centers, fractions, described))]
    write_csv(run / 'gallery.csv', rows, list(rows[0]))

    ceiling = None
    if args.registration:  # geometry check only: the best IoU any tile can reach for each query
        shapes = [box(x - tile_wh[0] / 2, y - tile_wh[1] / 2, x + tile_wh[0] / 2, y + tile_wh[1] / 2) for x, y in centers]
        best = []
        for row in read_csv(args.registration):
            truth = rectangle((float(row['center_x_work_px']), float(row['center_y_work_px'])),
                              float(row['width_px']), float(row['length_px']), float(row['angle_ccw_deg']))
            overlaps = [iou(truth, shape) for shape in shapes]
            best.append(dict(image=row['image'], best_tile=int(np.argmax(overlaps)), best_iou=max(overlaps),
                             tiles_iou_at_least_0_5=sum(o >= .5 for o in overlaps)))
        write_csv(run / 'query_ceiling.csv', best, list(best[0]))
        values = [row['best_iou'] for row in best]
        ceiling = dict(min_best_iou=min(values), median_best_iou=float(np.median(values)),
                       queries_with_tile_iou_at_least_0_5=sum(v >= .5 for v in values), queries=len(values))

    figures(run, rgb, valid, crops, centers, tile_wh, described)
    write_json(run / 'summary.json', dict(
        status='ready', config=config, calibration=calibration, reference_sha256=image_hash,
        tile_wh_px=list(tile_wh), stride_px=args.stride_px, min_valid=args.min_valid, crop_count=len(crops),
        dropped_tiles=int((~keep).sum()), valid_pixels_covered=float((covered & valid).sum() / valid.sum()),
        failed_crops=sum(item['failure'] is not None for item in described),
        supported_vertices=sum(len(item['xy']) for item in described),
        medoids=sum(int(item['medoid'].sum()) for item in described), query_ceiling=ceiling,
        artifact_sha256={name: sha256(run / name) for name in ('gallery.npz', 'gallery.csv')},
        elapsed_seconds=perf_counter() - started))
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('reference', 'calibration'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    parser.add_argument('--registration', type=lambda path: Path(path).resolve(),
                        help='registration.csv; if given, report the best IoU any tile reaches for each query')
    parser.add_argument('--stride-px', type=int, default=152, help='north-south step between tile rows')
    parser.add_argument('--min-valid', type=float, default=0.5, help='drop tiles with less valid area than this')
    try:
        print(f'Tile gallery: {build(parser.parse_args())}')
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f'Tile gallery failed: {exc}\n')


if __name__ == '__main__':
    main()
