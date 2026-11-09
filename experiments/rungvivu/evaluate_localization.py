"""Score frozen Can Gio predictions against crop ground truth and draw them on the reference."""

import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import numpy as np
from PIL import Image

from core.common import read_json, write_json
from core.evaluation import evaluate_crop
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rungvivu.build_database import PROTOCOL
from experiments.rungvivu.localize_queries import verify_freeze

THRESHOLDS = tuple(PROTOCOL['success_thresholds_px'])
FIELDS = ('query', 'status', 'gt_x0_px', 'gt_y0_px', 'gt_center_x_px', 'gt_center_y_px',
          'predicted_center_x_px', 'predicted_center_y_px', 'center_error_px', 'candidate_error_px',
          'winner_reference_id', 'distance', 'distance_gap', 'minimum_tie_count', 'query_candidates',
          *(f'success_{t}px' for t in THRESHOLDS))
GT_COLOUR, PRED_COLOUR = 'lime', 'red'


def read_ground_truth(path):
    with path.open(newline='', encoding='utf-8') as stream:
        return {Path(r['filename']).stem: dict(x0=int(r['x']), y0=int(r['y']), width=int(r['width']),
                                               height=int(r['height'])) for r in csv.DictReader(stream)}


def score(prediction_file, truth, query_size, reference_size):
    """Return one per-query row; the prediction was frozen before this function is called."""
    frozen = read_json(prediction_file)
    prediction = frozen['prediction']
    evaluation = evaluate_crop(prediction, truth, query_size, reference_size)
    gt = evaluation['ground_truth_center_px_upper_left']
    row = dict(status=frozen['status'], gt_x0_px=truth['x0'], gt_y0_px=truth['y0'],
               gt_center_x_px=gt[0], gt_center_y_px=gt[1])
    if prediction:
        centre = prediction['image_center_extension']['reference_px_upper_left']
        error = evaluation['image_center_error_px']
        row.update(predicted_center_x_px=centre[0], predicted_center_y_px=centre[1], center_error_px=error,
                   candidate_error_px=evaluation['candidate_error_px'],
                   winner_reference_id=prediction['candidate']['reference_id'],
                   distance=prediction['candidate']['distance'],
                   **{f'success_{t}px': error <= t for t in THRESHOLDS})
    else:
        row.update({f'success_{t}px': False for t in THRESHOLDS})
    return row, prediction


def footprint_upper_left(prediction, reference_height):
    x, y, w, h = prediction['image_center_extension']['footprint_ref_lower_left_xywh']
    return x, reference_height - y - h, w, h


def draw(ax, row, prediction, truth, reference_height, label=True):
    ax.add_patch(Rectangle((truth['x0'], truth['y0']), truth['width'], truth['height'], fill=False,
                           ec=GT_COLOUR, lw=1.8, ls='--'))
    ax.plot(row['gt_center_x_px'], row['gt_center_y_px'], 'o', color=GT_COLOUR, ms=7, mec='black')
    if prediction:
        x, y, w, h = footprint_upper_left(prediction, reference_height)
        ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=PRED_COLOUR, lw=1.8))
        ax.plot(row['predicted_center_x_px'], row['predicted_center_y_px'], 'X', color=PRED_COLOUR, ms=9, mec='black')
        ref = prediction['candidate']['reference_px_upper_left']
        ax.plot(*ref, '*', color='yellow', ms=11, mec='black')
        ax.annotate('', (row['predicted_center_x_px'], row['predicted_center_y_px']),
                    (row['gt_center_x_px'], row['gt_center_y_px']),
                    arrowprops=dict(arrowstyle='->', color='white', lw=1.2))
    if label:
        ax.annotate(row['query'][-3:], (row['gt_center_x_px'], row['gt_center_y_px']), xytext=(5, 5),
                    textcoords='offset points', color='white', fontsize=8)


LEGEND = [Line2D([], [], color=GT_COLOUR, ls='--', label='ground-truth crop'),
          Line2D([], [], color=GT_COLOUR, marker='o', ls='', mec='black', label='ground-truth centre'),
          Line2D([], [], color=PRED_COLOUR, label='predicted footprint'),
          Line2D([], [], color=PRED_COLOUR, marker='X', ls='', mec='black', label='predicted centre'),
          Line2D([], [], color='yellow', marker='*', ls='', mec='black', label='matched reference candidate')]


def figure(rgb, items, title, path):
    h, w = rgb.shape[:2]
    fig, ax = plt.subplots(figsize=(8, 10), constrained_layout=True)
    ax.imshow(rgb)
    for row, prediction, truth in items:
        draw(ax, row, prediction, truth, h, label=len(items) > 1)
    ax.set(xlim=(0, w), ylim=(h, 0), title=title, xlabel='x (px, upper-left origin)', ylabel='y (px, down)')
    ax.legend(handles=LEGEND, loc='lower left', fontsize=8, framealpha=0.85)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def statistics(rows):
    errors = np.array([r['center_error_px'] for r in rows if r['center_error_px'] is not None], dtype=float)
    stats = dict(queries=len(rows), predicted=int(errors.size), failures=len(rows) - int(errors.size),
                 **{f'success_at_{t}px': sum(r[f'success_{t}px'] for r in rows) for t in THRESHOLDS})
    if errors.size:
        stats.update(median_px=float(np.median(errors)), mean_px=float(errors.mean()),
                     p90_px=float(np.percentile(errors, 90)), max_px=float(errors.max()))
    return stats


def evaluate(args):
    manifest = verify_freeze(args.run)
    config = read_json(args.run / 'config.json')
    database = Path(config['database'])
    meta = read_json(database / 'metadata.json')
    reference = Path(read_json(database.parents[4] / 'summary.json')['reference'])
    if sha256(reference) != read_json(database.parents[4] / 'summary.json')['source_sha256']:
        raise ValueError('Reference image changed since the database was built')
    rgb = np.asarray(Image.open(reference).convert('RGB'))
    reference_size = list(meta['image_size_wh'])
    truth = read_ground_truth(args.ground_truth)
    with (args.run / 'predictions.csv').open(newline='', encoding='utf-8') as stream:
        predictions = list(csv.DictReader(stream))
    if len(predictions) != manifest['query_count'] or {p['query'] for p in predictions} != set(truth):
        raise ValueError('Predictions and ground truth list different queries')
    out = create_run(args.run.parent.parent / (args.run.parent.name.replace('localization', 'evaluation')))
    (out / 'figures').mkdir()
    rows, items = [], []
    for p in predictions:
        query = p['query']
        size = list(Image.open(next(args.queries.glob(f'{query}.*'))).size)
        if p['status'] == 'error':
            t = truth[query]
            row, prediction = dict(status='error', gt_x0_px=t['x0'], gt_y0_px=t['y0'],
                                   gt_center_x_px=t['x0'] + t['width'] / 2, gt_center_y_px=t['y0'] + t['height'] / 2,
                                   **{f'success_{x}px': False for x in THRESHOLDS}), None
        else:
            row, prediction = score(args.run / 'per_query' / query / 'prediction.json', truth[query], size, reference_size)
        row = dict(dict.fromkeys(FIELDS), query=query, **row, distance_gap=p['distance_gap'] or None,
                   minimum_tie_count=p['minimum_tie_count'] or None, query_candidates=p['query_candidates'] or None)
        rows.append(row)
        items.append((row, prediction, truth[query]))
        error = '-' if row['center_error_px'] is None else f'{row["center_error_px"]:.1f} px'
        figure(rgb, [items[-1]], f'{query}: {row["status"]}, centre error {error}', out / 'figures' / f'{query}.png')
    tau, radius = config['config']['tau_s_px'], config['config']['radius_px']
    variant = 'drop-zero' if config['drop_zero_descriptors'] else 'unfiltered'
    figure(rgb, items, f'Can Gio, {len(rows)} queries, tau_s = {tau:g} px, R = {radius:g} px ({variant})',
           out / 'figures/overview.png')
    with (out / 'per_query.csv').open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    metrics = dict(localization_run=str(args.run), variant=variant, tau_s_px=tau, radius_px=radius,
                   units='pixels on the reference, upper-left origin', denominator='all queries; failures count as misses',
                   **statistics(rows), failed_queries=[r['query'] for r in rows if r['center_error_px'] is None],
                   ground_truth=str(args.ground_truth), ground_truth_sha256=sha256(args.ground_truth))
    write_json(out / 'metrics.json', metrics)
    print(f'Evaluation: {out}', flush=True)
    print({k: metrics[k] for k in ('queries', 'predicted', 'failures', 'median_px') if k in metrics}, flush=True)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path, help='frozen localization run')
    parser.add_argument('--queries', required=True, type=Path)
    parser.add_argument('--ground-truth', required=True, type=Path, help='metadata/queries.csv')
    args = parser.parse_args()
    args.run, args.queries, args.ground_truth = (p.resolve() for p in (args.run, args.queries, args.ground_truth))
    evaluate(args)


if __name__ == '__main__':
    main()
