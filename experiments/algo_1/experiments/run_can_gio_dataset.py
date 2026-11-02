"""Batch localization of the external Can_Gio query tiles against existing reference databases."""
from experiments.algo_1.common import new_run_path
import argparse
import contextlib
import csv
import io
from pathlib import Path
import sys
import time
import traceback

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from experiments.algo_1.common import ROOT, long_path, read_json, sha256, write_json
from experiments.algo_1.run_localization import OUTPUT_ROOT, run_localization

DEFAULT_DATASET = Path(r'C:\TuanNghia\Work\IVS\UAVSeg\Dataset\Can_Gio')
REFERENCE_NAME = 'rung-ngap-man-can-gio-viviu-14.jpg'
SWEEP = 'experiments/algo_1/testing/07_matching/runs/trials/run_20261018_121301_743442_parameter_sweep/06_descriptor'
# Existing databases built from the same reference image; reused without rebuilding.
DATABASES = {
    20: f'{SWEEP}/tau_20/R_20/database',
    40: f'{SWEEP}/tau_40/R_40/database',
    60: 'experiments/algo_1/testing/07_matching/runs/run_/tau_60_R60/database',
    80: f'{SWEEP}/tau_80/R_80/database',
}
THRESHOLDS_PX = (10, 25, 50)
COLUMNS = ['tau_R_px', 'query_id', 'status', 'query_candidates', 'reference_entries', 'winner_query_id',
           'winner_reference_id', 'distance', 'distance_gap', 'candidate_error_px', 'image_center_error_px',
           'predicted_center_x', 'predicted_center_y', 'gt_center_x', 'gt_center_y', 'seconds', 'error']


def read_queries(dataset):
    with (dataset/'metadata/queries.csv').open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def success(errors, n):
    return {f'success_at_{t}px': sum(e is not None and e <= t for e in errors)/n for t in THRESHOLDS_PX}


def statistics(errors):
    values = [e for e in errors if e is not None]
    return dict(median_px=float(np.median(values)) if values else None,
                mean_px=float(np.mean(values)) if values else None,
                max_px=float(np.max(values)) if values else None)


def overview(rgb, rows, tau, path):
    h, w = rgb.shape[:2]
    fig, ax = plt.subplots(figsize=(8, 10), constrained_layout=True)
    ax.imshow(rgb)
    for row in rows:
        gt = (row['gt_center_x'], row['gt_center_y'])
        ax.plot(*gt, 'o', color='lime', ms=6)
        ax.annotate(row['query_id'][-3:], gt, xytext=(4, 4), textcoords='offset points', color='lime', fontsize=8)
        if row['predicted_center_x'] is not None:
            p = (row['predicted_center_x'], row['predicted_center_y'])
            ok = row['image_center_error_px'] <= 50
            ax.annotate('', p, gt, arrowprops=dict(arrowstyle='->', color='cyan' if ok else 'red', lw=1.2))
            ax.plot(*p, 'x', color='cyan' if ok else 'red', ms=7)
    ax.set(xlim=(0, w), ylim=(h, 0), title=f'Can_Gio queries, tau_s=R={tau} px\n'
           'green: GT centre; cyan/red: predicted centre (<=50 px / >50 px)',
           xlabel='x (px, upper-left)', ylabel='y (px, down)')
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', type=Path, default=DEFAULT_DATASET)
    parser.add_argument('--taus', type=int, nargs='+', default=sorted(DATABASES), choices=sorted(DATABASES))
    parser.add_argument('--lambda-g', type=float, default=1.0)
    parser.add_argument('--lambda-a', type=float, default=0.5)
    parser.add_argument('--top-k', type=int, default=5)
    parser.add_argument('--drop-zero-descriptors', action='store_true',
                        help='exclude all-zero 128D descriptors (no vegetation in the disk) before matching')
    args = parser.parse_args(argv)
    started = time.perf_counter()
    dataset = args.dataset.resolve()
    reference = dataset/REFERENCE_NAME
    queries = read_queries(dataset)
    dataset_hashes = {str(p): sha256(p) for p in [reference, dataset/'metadata/queries.csv',
                      *(dataset/'queries'/q['filename'] for q in queries)]}
    for tau in args.taus:
        meta = read_json(ROOT/DATABASES[tau]/'metadata.json')
        if sha256(ROOT/meta['reference_image_id']) != dataset_hashes[str(reference)]:
            raise ValueError(f'Database tau={tau} was not built from the dataset reference image')
    run = long_path(new_run_path(OUTPUT_ROOT/'trials', 'can_gio_dataset'))
    run.mkdir(parents=True, exist_ok=False)
    for name in ('ground_truth', 'metrics', 'figures', 'logs'):
        (run/name).mkdir()
    write_json(run/'config.json', dict(dataset=str(dataset), reference=str(reference), databases={
        str(t): DATABASES[t] for t in args.taus}, lambda_g=args.lambda_g, lambda_a=args.lambda_a,
        top_k=args.top_k, drop_zero_descriptors=args.drop_zero_descriptors, gsd_m_per_px=0.1, gsd_assumed=True, thresholds_px=list(THRESHOLDS_PX),
        query_count=len(queries), gallery_used=False))
    write_json(run/'logs/command.json', dict(interpreter=sys.executable, argv=sys.argv, cwd=str(ROOT)))
    for q in queries:
        # Centres are recomputed as x0+width/2; the CSV centre columns are floored integers.
        write_json(run/'ground_truth'/f'{q["image_id"]}.json',
                   {k: int(q[c]) for k, c in (('x0', 'x'), ('y0', 'y'), ('width', 'width'), ('height', 'height'))})
    rows, summary = [], {}
    for tau in args.taus:
        config_rows = []
        for q in queries:
            gt = run/'ground_truth'/f'{q["image_id"]}.json'
            row = dict.fromkeys(COLUMNS)
            row.update(tau_R_px=tau, query_id=q['image_id'],
                       gt_center_x=int(q['x'])+int(q['width'])/2, gt_center_y=int(q['y'])+int(q['height'])/2)
            tick = time.perf_counter()
            log = io.StringIO()
            try:
                with contextlib.redirect_stdout(log):
                    out = run_localization(database=DATABASES[tau], query=dataset/'queries'/q['filename'],
                                           ground_truth=gt, lambda_g=args.lambda_g, lambda_a=args.lambda_a,
                                           top_k=args.top_k, drop_zero_descriptors=args.drop_zero_descriptors,
                                           output=run/f'tau_{tau}_R{tau}'/q['image_id'])
                s = read_json(out/'summary.json')
                ev, winner = s['evaluation'], s['winner'] or {}
                row.update(status=s['status'], query_candidates=s['query_count'],
                           reference_entries=s['reference_count'], winner_query_id=winner.get('query_id'),
                           winner_reference_id=winner.get('reference_id'), distance=winner.get('distance'),
                           distance_gap=s['distance_gap'], candidate_error_px=ev.get('candidate_error_px'),
                           image_center_error_px=ev.get('image_center_error_px'))
                if s['prediction']:
                    row['predicted_center_x'], row['predicted_center_y'] = \
                        s['prediction']['image_center_extension']['reference_px_upper_left']
            except Exception as exc:  # a failed query counts as a miss; keep the batch going
                row.update(status='error', error=f'{type(exc).__name__}: {exc}')
                (run/'logs'/f'error_tau{tau}_{q["image_id"]}.txt').write_text(
                    log.getvalue()+traceback.format_exc(), encoding='utf-8')
            row['seconds'] = time.perf_counter()-tick
            config_rows.append(row)
            print(f'tau={tau} {q["image_id"]}: {row["status"]}, centre error={row["image_center_error_px"]}', flush=True)
        n = len(config_rows)
        centre = [r['image_center_error_px'] for r in config_rows]
        candidate = [r['candidate_error_px'] for r in config_rows]
        summary[str(tau)] = dict(database=DATABASES[tau], reference_entries=config_rows[0]['reference_entries'],
                                 queries=n, predicted=sum(e is not None for e in centre),
                                 status_counts={s: sum(r['status'] == s for r in config_rows)
                                                for s in sorted({r['status'] for r in config_rows})},
                                 image_center=dict(**success(centre, n), **statistics(centre)),
                                 candidate=dict(**success(candidate, n), **statistics(candidate)))
        overview(np.asarray(Image.open(reference).convert('RGB')), config_rows, tau, run/f'figures/overview_tau{tau}.png')
        rows += config_rows
    with (run/'metrics/per_query.csv').open('x', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    if any(sha256(p) != digest for p, digest in dataset_hashes.items()):
        raise ValueError('Dataset bytes changed during the batch')
    seconds = time.perf_counter()-started
    write_json(run/'metrics/summary.json', dict(schema='can_gio_dataset_localization_v1', complete=True,
               units='pixels', denominator='all queries; failures count as misses', configs=summary,
               dataset_sha256=dataset_hashes, dataset_unchanged=True, same_source_crops=True,
               flight_accuracy_established=False, georeferenced=False, seconds=seconds))
    lines = ['# Can_Gio dataset localization', '',
             f'{len(queries)} external query tiles (233x299 JPEG) located in existing reference databases.',
             'Raw 128D; lambda_g={}, lambda_a={}; all-zero descriptors dropped: {}; '
             'image-centre error in pixels (upper-left origin).'.format(
                 args.lambda_g, args.lambda_a, args.drop_zero_descriptors), '',
             '| tau_s=R (px) | DB entries | predicted | Success@10 | Success@25 | Success@50 | median | mean |',
             '|---|---|---|---|---|---|---|---|']
    fmt = lambda v: '-' if v is None else f'{v:.1f}'
    for tau, s in summary.items():
        c = s['image_center']
        lines.append(f'| {tau} | {s["reference_entries"]} | {s["predicted"]}/{s["queries"]} | '
                     f'{c["success_at_10px"]:.1%} | {c["success_at_25px"]:.1%} | {c["success_at_50px"]:.1%} | '
                     f'{fmt(c["median_px"])} | {fmt(c["mean_px"])} |')
    lines += ['', 'Per-query rows: metrics/per_query.csv. Figures: figures/overview_tau*.png.', '',
              '- Queries are crops of the same image; this does not establish flight accuracy.',
              '- Equal scale and zero rotation are assumed; GSD 0.1 m/px is not used for the pixel metrics.',
              '- Gallery tiles are not used: the method localizes against a full-reference database.', '']
    (run/'summary.md').write_text('\n'.join(lines), encoding='utf-8')
    write_json(run/'manifest.json', dict(complete=True, files={p.relative_to(run).as_posix(): sha256(p)
               for p in sorted(run.rglob('*')) if p.is_file()}))
    print(str(run), flush=True)
    print('\n'.join(lines[5:5+2+len(summary)]), flush=True)
    return run


if __name__ == '__main__':
    main()
