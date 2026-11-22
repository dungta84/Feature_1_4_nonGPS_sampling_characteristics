"""Draw the figures of ANALYSIS.md from frozen, already scored runs (no inference is repeated).

Reads the two exported datasets and the two evaluation runs (demo 2: runs/evaluation/run_4, demo 1:
runs/evaluation/run_6) and writes a fresh runs/report/run*/ with:
- data_format.png: how one query and one class look in the DenseUAV format (raw DJI photo, north-up
  query shared by both methods, satellite training crops around the GPS, one test gallery tile);
- recall.png: R@1 / R@5 / R@10 of every method on both test sets, with chance and ceiling;
- error_cdf.png: cumulative position error (m) against the camera GPS;
- top1_examples.png: for a few demo 2 queries, the query, the DenseUAV fine-tuned top-1 tile, the
  Feature 4 tile (snapped) and the tile nearest to the GPS.
The camera GPS is read only to mark the tile nearest to it, after every ranking was frozen and scored.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
from PIL import Image

from core.common import read_json, write_json
from experiments.rung_sac.build_database import create_run
from experiments.rung_sac.common import gps_positions, read_csv
from experiments.rung_sac.reference_grid import read_reference
from experiments.rung_sac.vertex_localization import to_work

HERE = Path(__file__).resolve().parent
RUNS = HERE / 'runs'
SETS = {
    'demo 2 (trained on demo 1)': dict(dataset=RUNS / 'dataset' / 'run_2', evaluation=RUNS / 'evaluation' / 'run_4'),
    'demo 1 (trained on demo 2)': dict(dataset=RUNS / 'dataset' / 'demo2_to_demo1' / 'run',
                                       evaluation=RUNS / 'evaluation' / 'run_6'),
}
SHORT = {
    'DenseUAV zero-shot (DenseUAV train only)': 'DenseUAV zero-shot',
    'DenseUAV fine-tuned on demo 1': 'DenseUAV fine-tuned (other demo)',
    'DenseUAV fine-tuned on demo 2': 'DenseUAV fine-tuned (other demo)',
    'DenseUAV trained on demo 1 only (ImageNet start)': 'DenseUAV trained on demo 1 only',
    'Feature 4 (scale search, estimated centre)': 'Feature 4 (estimated centre)',
    'Feature 4, snapped to the nearest tile': 'Feature 4 (snapped to tile)',
}
COLORS = {
    'DenseUAV zero-shot': '#9aa5b1', 'DenseUAV fine-tuned (other demo)': '#3b82c4',
    'DenseUAV trained on demo 1 only': '#a3c4e6', 'Feature 4 (estimated centre)': '#d9622b',
    'Feature 4 (snapped to tile)': '#f0a868', 'Ceiling': '#2e8b57',
}


def load_tile(dataset, tile_id):
    return Image.open(dataset / dataset_test(dataset) / 'gallery_satellite' / f'{tile_id:06d}' / f'tile_{tile_id:06d}.png')


def dataset_test(dataset):
    return read_json(dataset / 'summary.json')['config']['test'].get('name', 'test_demo2')


def data_format(path):
    dataset = SETS['demo 2 (trained on demo 1)']['dataset']
    cfg = read_json(dataset / 'summary.json')['config']
    raw_dir = Path(cfg['train']['queries'])
    train = dataset / cfg['train'].get('name', 'train_demo1')
    cls = read_csv(train / 'classes.csv')[10]
    raw = Image.open(raw_dir / cls['image'])
    raw.thumbnail((800, 800))
    drone = Image.open(next((train / 'drone' / cls['class_id']).iterdir()))
    crops = sorted((train / 'satellite' / cls['class_id']).iterdir())
    gallery = load_tile(dataset, 100)
    panels = [(raw, f'Raw query {cls["image"]}\n(camera frame, 4000 x 3000 px)'),
              (drone, 'North-up query, 0.20 m/px\n(input to both methods)')]
    panels += [(Image.open(c), f'Training crop {c.stem[-2:]}\n' + ('at camera GPS' if c.stem.endswith('00')
                                                                   else 'GPS + jitter <= 10 m')) for c in crops[:3]]
    panels.append((gallery, 'Test gallery tile (demo 2)\n10 m grid, north-up'))
    fig, axes = plt.subplots(1, len(panels), figsize=(3.1 * len(panels), 3.6))
    for ax, (img, title) in zip(axes, panels):
        ax.imshow(img)
        ax.set_title(title, fontsize=9)
        ax.set_axis_off()
    fig.suptitle('Rung Sac in the DenseUAV folder format: one training class (demo 1) and one test tile (demo 2)')
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.savefig(path, dpi=120)
    plt.close(fig)


def recall(metrics_by_set, path):
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), sharey=True)
    for ax, (name, m) in zip(axes, metrics_by_set.items()):
        rows = [(SHORT[k], v) for k, v in m['results'].items()] + [('Ceiling', m['ceiling'])]
        ks = (1, 5, 10)
        width = 0.8 / len(rows)
        for i, (label, v) in enumerate(rows):
            vals = [100 * v[f'R@{k}'] for k in ks]
            bars = ax.bar(np.arange(len(ks)) + i * width, vals, width, label=label, color=COLORS[label])
            ax.bar_label(bars, fmt='%.0f', fontsize=7)
        ax.plot(np.arange(len(ks)) + 0.4 - width / 2, [100 * m['chance'][f'R@{k}'] for k in ks], 'k_', ms=40,
                mew=2, label='Chance (random ranking)')
        ax.set_xticks(np.arange(len(ks)) + 0.4 - width / 2, [f'R@{k}' for k in ks])
        ax.set_title(f'Test on {name}: {m["results"][next(iter(m["results"]))]["query_count"]} queries, '
                     f'{m["gallery_tiles"]} tiles')
        ax.set_ylim(0, 110)
        ax.grid(axis='y', alpha=0.3)
    axes[0].set_ylabel('Recall (%), tile within 15 m of the GPS')
    handles, labels = [], []
    for ax in axes:
        for h, l in zip(*ax.get_legend_handles_labels()):
            if l not in labels:
                handles.append(h)
                labels.append(l)
    fig.legend(handles, labels, loc='lower center', ncol=4, fontsize=8, frameon=False)
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    fig.savefig(path, dpi=130)
    plt.close(fig)


def error_cdf(per_query_by_set, path):
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6))
    for ax, (name, rows) in zip(axes, per_query_by_set.items()):
        methods = [c[:-len(' | error_m')] for c in rows[0] if c.endswith(' | error_m')]
        for method in methods:
            e = np.sort([float(r[f'{method} | error_m']) for r in rows])
            label = SHORT[method]
            ax.step(np.concatenate([[0], e]), np.arange(len(e) + 1) / len(e), where='post', label=label,
                    color=COLORS[label], lw=2)
        for t in (10, 20, 50):
            ax.axvline(t, color='k', lw=0.6, ls=':')
        ax.set_xscale('log')
        ax.set_xlim(1, 1000)
        ax.set_xlabel('Position error against the camera GPS (m, log scale)')
        ax.set_title(f'Test on {name}')
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8, loc='lower right')
    axes[0].set_ylabel('Fraction of queries')
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def top1_examples(path, count=4):
    s = SETS['demo 2 (trained on demo 1)']
    dataset, rows = s['dataset'], read_csv(s['evaluation'] / 'per_query.csv')
    cfg = read_json(dataset / 'summary.json')['config']['test']
    tiles = {int(t['tile_id']): np.array([float(t['center_x_work_px']), float(t['center_y_work_px'])])
             for t in read_csv(dataset / 'gallery.csv')}
    ids = np.array(sorted(tiles))
    xy = np.array([tiles[t] for t in ids])
    grid, _, _ = read_reference(Path(cfg['reference']))
    gps = gps_positions(Path(cfg['queries']), {r['image'] for r in rows})
    queries = {r['image']: int(r['query_id']) for r in read_csv(dataset / 'queries.csv')}
    dense, f4 = 'DenseUAV fine-tuned on demo 1', 'Feature 4, snapped to the nearest tile'
    picked = sorted(rows, key=lambda r: -float(r[f'{dense} | error_m']))[:count]
    fig, axes = plt.subplots(count, 4, figsize=(11, 2.9 * count))
    for row, axs in zip(picked, axes):
        name = row['image']
        truth = int(ids[np.argmin(np.linalg.norm(xy - to_work(grid, gps[name]), axis=1))])
        q = Image.open(next((dataset / cfg.get('name', 'test_demo2') / 'query_drone' / f'{queries[name]:06d}').iterdir()))
        panels = [(q, f'Query {name}'),
                  (load_tile(dataset, int(row[f'{dense} | top1_tile'])),
                   f'DenseUAV fine-tuned top-1\nerror {float(row[f"{dense} | error_m"]):.1f} m'),
                  (load_tile(dataset, int(row[f'{f4} | top1_tile'])),
                   f'Feature 4 top-1 (snapped)\nerror {float(row[f"{f4} | error_m"]):.1f} m'),
                  (load_tile(dataset, truth), 'Tile nearest to the GPS')]
        for ax, (img, title) in zip(axs, panels):
            ax.imshow(img)
            ax.set_title(title, fontsize=9)
            ax.set_axis_off()
    fig.suptitle('Demo 2: the four queries with the largest DenseUAV (fine-tuned on demo 1) error')
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    out = create_run(RUNS / 'report')
    metrics = {k: read_json(v['evaluation'] / 'metrics.json') for k, v in SETS.items()}
    per_query = {k: read_csv(v['evaluation'] / 'per_query.csv') for k, v in SETS.items()}
    data_format(out / 'data_format.png')
    recall(metrics, out / 'recall.png')
    error_cdf(per_query, out / 'error_cdf.png')
    top1_examples(out / 'top1_examples.png')
    write_json(out / 'summary.json', {k: {n: str(p) for n, p in v.items()} for k, v in SETS.items()})
    print(f'Written: {out}')


if __name__ == '__main__':
    main()
