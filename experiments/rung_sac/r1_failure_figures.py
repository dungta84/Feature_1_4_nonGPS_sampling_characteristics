"""Draw every query whose top-1 crop misses at R(1) (IoU < threshold), for every matching method.

Each figure shows the calibrated query, the wrong top-1 crop, the best crop (largest IoU),
and a map panel with the three footprints. For vertex methods the most similar vertex pair
between the query and the top-1 crop is linked across the panels.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.patches import ConnectionPatch
import numpy as np

from core.common import read_json
from experiments.rung_sac.audit_query_support import footprint_mask, load_query, read_metadata
from experiments.rung_sac.build_database import create_run
from experiments.rung_sac.crop_gallery import crop_windows, load_gallery
from experiments.rung_sac.crop_gallery_figures import draw_crop
from experiments.rung_sac.crop_retrieval import BLOCKS, METHODS, distances
from experiments.rung_sac.evaluate_retrieval import LABELS, THRESHOLDS, iou, rectangle
from experiments.rung_sac.localize_queries import read_csv, write_csv
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, read_reference

VERTEX_METHODS = {'best_pair', 'top5_mean', 'vote', 'best_pair_raw', 'top5_mean_raw', 'vote_raw'}


def best_pair(query, crop, config):
    """Indices of the most similar (query vertex, crop vertex) pair and its D_W."""
    if not len(query['W_geom']) or not len(crop['W_geom']):
        return None
    d = distances(query, crop, config)
    q, c = np.unravel_index(d.argmin(), d.shape)
    return q, c, float(d[q, c])


def pixel(xy, shape):
    """Vertex offsets from the image centre (x east, y north) to image column, row."""
    h, w = shape[:2]
    return w / 2 + xy[..., 0], h / 2 - xy[..., 1]


def map_panel(ax, rgb, polygons):
    height = rgb.shape[0]
    corners = np.vstack([np.array(p.exterior.coords) for p, _, _ in polygons])
    x0, y0 = np.floor(corners.min(axis=0) - 40).astype(int)
    x1, y1 = np.ceil(corners.max(axis=0) + 40).astype(int)
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, rgb.shape[1]), min(y1, height)
    ax.imshow(rgb[height - y1:height - y0, x0:x1], extent=(x0, x1, y0, y1))
    for polygon, color, label in polygons:
        ax.plot(*polygon.exterior.xy, color=color, lw=1.6, label=label)
        ax.plot(*polygon.centroid.xy, marker='o', ms=4, color=color)
    ax.set(xlim=(x0, x1), ylim=(y0, y1), aspect='equal', xlabel='x (px, 0.20 m)', ylabel='y (px, 0.20 m)')
    ax.legend(loc='upper right', fontsize=7)


def run(args):
    evaluation = args.run / 'evaluation' / args.evaluation
    config = read_json(args.run / 'inference' / 'config.json')
    calibration, descriptor = config['calibration'], config['descriptor']
    metrics = read_json(evaluation / 'metrics.json')['metrics']['all']
    rows = read_csv(evaluation / 'per_query.csv')
    truth = {row['image']: row for row in read_csv(args.registration)}
    gallery, _ = load_gallery(args.gallery)
    _, reference, valid = read_reference(args.reference)
    mask = footprint_mask(calibration['native_size_wh'], calibration['angle_ccw_deg'], calibration['px_per_native_px'])
    crops, centers = crop_windows(gallery['crop_centers_px'], mask, reference, valid)
    column = {int(ident): index for index, ident in enumerate(gallery['crop_ids'])}
    bounds = np.searchsorted(gallery['vertex_crop'], np.arange(len(crops) + 1))
    with np.load(args.run / 'inference' / 'queries.npz') as data:
        queries = {key: data[key] for key in data.files}
    names = [row['image'] for row in read_csv(args.run / 'inference' / 'queries.csv')]
    metadata = {Path(row['SourceFile']).name: row for row in read_metadata(args.queries)}

    width = calibration['px_per_native_px'] * calibration['native_size_wh'][0]
    length = calibration['px_per_native_px'] * calibration['native_size_wh'][1]
    crop_shapes = [rectangle(c, width, length, calibration['angle_ccw_deg']) for c in centers]
    threshold = THRESHOLDS[0]
    failures = [row for row in rows if float(row['iou_at_1']) < threshold]
    for method in METHODS:  # self-check: the misses drawn are exactly those behind R(1)
        expected = round(len(names) * (1 - metrics[method]['recall'][str(threshold)]['1']))
        found = sum(row['method'] == method for row in failures)
        if found != expected:
            raise ValueError(f'{method}: {found} failures, but R(1) implies {expected}')

    output = create_run(args.run / 'r1_failures')
    listed, prepared = [], {}
    for row in failures:
        name, method = row['image'], row['method']
        if name not in prepared:
            prepared[name] = load_query(metadata[name], calibration)
        q_rgb, q_valid, _, _ = prepared[name]
        number = names.index(name)
        pick = (queries['vertex_query'] == number)
        q_xy, q_medoid = queries['xy'][pick], queries['medoid'][pick]
        t = truth[name]
        true_shape = rectangle((float(t['center_x_work_px']), float(t['center_y_work_px'])),
                               float(t['width_px']), float(t['length_px']), float(t['angle_ccw_deg']))
        overlaps = np.array([iou(true_shape, shape) for shape in crop_shapes])
        top, best = column[int(row['top_crop_id'])], int(overlaps.argmax())

        fig = plt.figure(figsize=(16, 9.5), layout='constrained')
        grid = fig.add_gridspec(2, 3, width_ratios=[1, 1, 1.15])
        ax_q, ax_top, ax_best = fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1]), fig.add_subplot(grid[1, 0])
        ax_map = fig.add_subplot(grid[:, 2])
        draw_crop(ax_q, q_rgb, q_valid, '', q_xy, q_medoid)
        ax_q.set_title(f'Query {name} (calibrated, north up)', fontsize=9)
        panels = {}
        for ax, index, label in ((ax_top, top, 'Top-1 crop (wrong)'), (ax_best, best, 'Best crop (largest IoU)')):
            part = slice(bounds[index], bounds[index + 1])
            draw_crop(ax, crops[index][0], mask, '', gallery['xy'][part], gallery['medoid'][part])
            ax.set_title(f'{label}: crop {int(gallery["crop_ids"][index])}, IoU {overlaps[index]:.2f}, '
                         f'{np.linalg.norm(centers[index] - true_shape.centroid.coords[0]) * ANALYSIS_GSD_M:.1f} m',
                         fontsize=9)
            panels[index] = part

        pair_text = ''
        if method in VERTEX_METHODS:
            part = panels[top]
            use = slice(None) if method.endswith('_raw') else gallery['medoid'][part]
            crop_set = {k: gallery[k][part][use] for k in BLOCKS}
            query_set = {k: queries[k][pick][q_medoid] for k in BLOCKS}
            found = best_pair(query_set, crop_set, descriptor)
            if found:
                qi, ci, value = found
                qa = pixel(q_xy[q_medoid][qi], q_rgb.shape)
                ca = pixel(gallery['xy'][part][use][ci], crops[top][0].shape)
                for ax, xy in ((ax_q, qa), (ax_top, ca)):
                    ax.plot(*xy, marker='o', ms=11, mfc='none', mec='magenta', mew=2)
                fig.add_artist(ConnectionPatch(xyA=qa, coordsA=ax_q.transData, xyB=ca, coordsB=ax_top.transData,
                                               color='magenta', lw=1.2))
                pair_text = f'; magenta = most similar vertex pair with the top-1 crop (D_W {value:.0f})'

        ax_note = fig.add_subplot(grid[1, 1])
        ax_note.axis('off')
        ax_note.text(0, 1, '\n'.join([
            f'Method: {LABELS[method]}',
            f'Top-1 IoU: {float(row["iou_at_1"]):.2f} (relevant needs >= {threshold})',
            f'Top-1 centre distance: {float(row["distance_m_at_1"]):.1f} m',
            f'First relevant crop at rank: {row["first_relevant_rank"] or "none"}',
            f'Query vertices: {int(q_medoid.sum())} CC medoids, {len(q_xy)} before clustering',
            f'Calibration image: {row["calibration_image"]}', '',
            'Red + = image centre; yellow = CC medoids;', 'blue = other vertices' + pair_text.replace('; ', ';\n'),
        ]), va='top', fontsize=10, family='monospace')
        map_panel(ax_map, reference, [(true_shape, 'lime', 'True query footprint'),
                                      (crop_shapes[top], 'red', 'Top-1 crop'),
                                      (crop_shapes[best], 'deepskyblue', 'Best crop')])
        ax_map.set_title('Footprints on the orthomosaic', fontsize=9)
        fig.suptitle(f'R(1) miss: {name}, {LABELS[method]}', fontweight='bold')
        folder = output / method
        folder.mkdir(exist_ok=True)
        fig.savefig(folder / f'{Path(name).stem}.png', dpi=100)
        plt.close(fig)
        listed.append(dict(method=method, image=name, top_crop_id=int(row['top_crop_id']),
                           top_iou=float(row['iou_at_1']), top_distance_m=float(row['distance_m_at_1']),
                           first_relevant_rank=row['first_relevant_rank'], best_crop_id=int(gallery['crop_ids'][best]),
                           best_iou=float(overlaps[best]), calibration_image=row['calibration_image'],
                           figure=f'{method}/{Path(name).stem}.png'))
    write_csv(output / 'failures.csv', listed, list(listed[0]))
    lines = ['# R(1) misses by matching method', '',
             f'A query misses at R(1) when the IoU of its top-1 crop with the true footprint is below {threshold}.', '',
             '| Matching method | Misses | Top-1 IoU of the misses | Top-1 without overlap |', '|---|---:|---:|---:|']
    for method in METHODS:
        values = [r['top_iou'] for r in listed if r['method'] == method]
        span = f'{min(values):.2f}-{max(values):.2f}' if values else 'n/a'
        lines.append(f'| {LABELS[method]} | {len(values)}/{len(names)} | {span} | {sum(v == 0 for v in values)} |')
    for method in METHODS:
        lines += ['', f'## {LABELS[method]}', '', '| Query | Top-1 crop | Top-1 IoU | Distance (m) | First relevant rank | Best crop (IoU) | Figure |',
                  '|---|---:|---:|---:|---:|---|---|']
        lines += [f'| {r["image"]} | {r["top_crop_id"]} | {r["top_iou"]:.2f} | {r["top_distance_m"]:.1f} | '
                  f'{r["first_relevant_rank"] or "none"} | {r["best_crop_id"]} ({r["best_iou"]:.2f}) | '
                  f'[png]({r["figure"]}) |' for r in listed if r['method'] == method]
    (output / 'index.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('run', 'gallery', 'registration', 'reference', 'queries'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    parser.add_argument('--evaluation', default='run', help='evaluation run folder name inside <run>/evaluation')
    print(f'R(1) failure figures: {run(parser.parse_args())}')


if __name__ == '__main__':
    main()
