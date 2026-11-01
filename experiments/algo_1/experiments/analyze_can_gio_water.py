"""Split Can_Gio localization results by whether the matched Voronoi vertices lie in water.

Reads a finished run_can_gio_dataset batch and an existing river/tree water mask (read-only);
no localization, segmentation or water-mask algorithm is rerun.
"""
from experiments.algo_1.common import new_run_path
import argparse
import csv
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from experiments.algo_1.common import ROOT, long_path, read_json, sha256, write_json
from experiments.algo_1.run_localization import OUTPUT_ROOT

DEFAULT_BATCH = 'experiments/algo_1/testing/08_localization/runs/trials/can_gio_dataset'
DEFAULT_MASK = 'experiments/algo_1/river_tree_research/outputs/run_4/arrays.npz'
THRESHOLDS_PX = (10, 25, 50)
VERTEX_TOLERANCE_PX = 10


def pixel(point_lower_left, height):
    """Lower-left pixel-centre coordinates -> (row, col) indices."""
    x, y = point_lower_left
    return int(np.clip(np.floor(height-y), 0, height-1)), int(np.floor(x))


def disk_fraction(mask, row, col, radius):
    h, w = mask.shape
    rr, cc = np.ogrid[:h, :w]
    disk = (rr+.5-(row+.5))**2+(cc+.5-(col+.5))**2 < radius**2
    return float(mask[disk].mean())


def rate(rows, key, t):
    return sum(r[key] is not None and r[key] <= t for r in rows)/len(rows) if rows else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', default=DEFAULT_BATCH)
    parser.add_argument('--mask', default=DEFAULT_MASK)
    parser.add_argument('--mask-key', default='random_walker_water',
                        help='boolean array in --mask (e.g. random_walker_water, baseline_water, legacy_water)')
    args = parser.parse_args(argv)
    batch, mask_path = long_path(ROOT/args.batch), long_path(ROOT/args.mask)
    with np.load(mask_path, allow_pickle=False) as f:
        water = f[args.mask_key].astype(bool)
    config = read_json(batch/'config.json')
    reference = Path(config['reference'])
    rgb = np.asarray(Image.open(reference).convert('RGB'))
    H = rgb.shape[0]
    if water.shape != rgb.shape[:2]:
        raise ValueError('Water mask does not match the reference image')
    with (batch/'metrics/per_query.csv').open(newline='', encoding='utf-8') as f:
        per_query = list(csv.DictReader(f))
    run = long_path(new_run_path(OUTPUT_ROOT/'trials', 'can_gio_water_analysis'))
    run.mkdir(parents=True, exist_ok=False)
    for name in ('metrics', 'figures', 'logs'):
        (run/name).mkdir()
    write_json(run/'logs/command.json', dict(interpreter=sys.executable, argv=sys.argv, cwd=str(ROOT)))
    write_json(run/'config.json', dict(batch=str(batch), mask=str(mask_path), mask_key=args.mask_key,
               mask_sha256=sha256(mask_path), water_fraction_image=float(water.mean()),
               vertex_tolerance_px=VERTEX_TOLERANCE_PX, thresholds_px=list(THRESHOLDS_PX)))
    query_rows, vertex_rows, reference_rows, summary = [], [], [], {}
    for tau in sorted({int(r['tau_R_px']) for r in per_query}):
        db = long_path(ROOT/config['databases'][str(tau)])
        with np.load(db/'reference_descriptors.npz', allow_pickle=False) as f:
            ref_ids, ref_centers = f['candidate_ids'], f['centers_px']
        ref_index = {int(i): k for k, i in enumerate(ref_ids)}
        for i, c in zip(ref_ids, ref_centers):
            r, col = pixel(c, H)
            reference_rows.append(dict(tau_R_px=tau, reference_id=int(i), x=c[0], y_upper_left=H-c[1],
                                       in_water=bool(water[r, col]), water_fraction_R=disk_fraction(water, r, col, tau)))
        for row in (r for r in per_query if int(r['tau_R_px']) == tau):
            sub = batch/f'tau_{tau}_R{tau}'/row['query_id']
            ev = read_json(sub/'metrics/evaluation.json')
            left, top, width, height = ev['crop_reference_upper_left_xywh']
            offset = np.array([left, H-top-height], dtype=float)
            true = np.asarray(ev['ground_truth_candidate_px_lower_left'])
            r, col = pixel(true, H)
            err = float(row['image_center_error_px'])
            query_rows.append(dict(tau_R_px=tau, query_id=row['query_id'], winner_reference_id=int(row['winner_reference_id']),
                                   vertex_x=true[0], vertex_y_upper_left=H-true[1], vertex_in_water=bool(water[r, col]),
                                   water_fraction_R=disk_fraction(water, r, col, tau), image_center_error_px=err,
                                   **{f'success_{t}px': err <= t for t in THRESHOLDS_PX}))
            with np.load(sub/f'query_descriptor/tau_{tau}/R_{tau}/descriptors.npz', allow_pickle=False) as f:
                q_centers = f['centers_px']
            with (sub/'metrics/top_matches.csv').open(newline='', encoding='utf-8') as f:
                top1 = [m for m in csv.DictReader(f) if m['rank'] == '1']
            for m in top1:
                position = q_centers[int(m['query_row'])]+offset
                matched = ref_centers[ref_index[int(m['reference_id'])]]
                r, col = pixel(position, H)
                e = float(np.linalg.norm(matched-position))
                vertex_rows.append(dict(tau_R_px=tau, query_id=row['query_id'], query_vertex_id=int(m['query_id']),
                                        x=position[0], y_upper_left=H-position[1], in_water=bool(water[r, col]),
                                        water_fraction_R=disk_fraction(water, r, col, tau),
                                        matched_reference_id=int(m['reference_id']), distance=float(m['distance']),
                                        vertex_error_px=e, correct=e <= VERTEX_TOLERANCE_PX))
        s = {}
        for label, flag in (('water', True), ('land', False)):
            q = [r for r in query_rows if r['tau_R_px'] == tau and r['vertex_in_water'] == flag]
            v = [r for r in vertex_rows if r['tau_R_px'] == tau and r['in_water'] == flag]
            s[label] = dict(queries=len(q), **{f'query_success_at_{t}px': rate(q, 'image_center_error_px', t)
                                               for t in THRESHOLDS_PX},
                            query_vertices=len(v), vertex_top1_correct=(sum(r['correct'] for r in v)/len(v)) if v else None,
                            reference_vertices=sum(r['tau_R_px'] == tau and r['in_water'] == flag for r in reference_rows))
        s['failed_queries'] = {f'{t}px': [r['query_id'] for r in query_rows if r['tau_R_px'] == tau
                                         and r['image_center_error_px'] > t] for t in THRESHOLDS_PX}
        summary[str(tau)] = s
        fig, ax = plt.subplots(figsize=(8, 10), constrained_layout=True)
        ax.imshow(rgb)
        ax.imshow(np.ma.masked_where(~water, water), cmap='winter', alpha=.25)
        for v in (r for r in vertex_rows if r['tau_R_px'] == tau):
            ax.plot(v['x'], v['y_upper_left'], 'o' if v['correct'] else 'x', ms=6, mfc='none',
                    color='lime' if v['correct'] else 'red')
        for q in (r for r in query_rows if r['tau_R_px'] == tau):
            ax.annotate(q['query_id'][-3:], (q['vertex_x'], q['vertex_y_upper_left']), color='yellow', fontsize=8,
                        xytext=(3, 3), textcoords='offset points')
        ax.set(title=f'tau_s=R={tau} px: query vertices at their true position\n'
                     f'o green: top-1 match within {VERTEX_TOLERANCE_PX} px; x red: wrong; blue tint: {args.mask_key}',
               xlim=(0, rgb.shape[1]), ylim=(H, 0))
        fig.savefig(run/f'figures/vertices_water_tau{tau}.png', dpi=150)
        plt.close(fig)
    for name, rows in (('query_winner_vertices', query_rows), ('query_vertices', vertex_rows),
                       ('reference_vertices', reference_rows)):
        with (run/f'metrics/{name}.csv').open('x', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    write_json(run/'metrics/summary.json', dict(schema='can_gio_water_split_v1', units='pixels', configs=summary,
               mask_is_ground_truth=False, flight_accuracy_established=False))
    pct = lambda v: '-' if v is None else f'{v:.0%}'
    lines = ['# Can_Gio localization split by water / land Voronoi vertices', '',
             f'Water label: `{args.mask_key}` from {args.mask} (heuristic, not ground truth).', '',
             '## Failed queries (image-centre error above threshold)', '',
             '| tau_s=R | >10 px | >25 px | >50 px |', '|---|---|---|---|']
    for tau, s in summary.items():
        lines.append(f'| {tau} | ' + ' | '.join(', '.join(q[-3:] for q in s['failed_queries'][f'{t}px']) or '-'
                                               for t in THRESHOLDS_PX) + ' |')
    lines += ['', '## Query level: winning vertex in water vs on land', '',
              '| tau_s=R | class | queries | Success@10 | Success@25 | Success@50 |', '|---|---|---|---|---|---|']
    for tau, s in summary.items():
        for label in ('water', 'land'):
            c = s[label]
            lines.append(f'| {tau} | {label} | {c["queries"]} | ' + ' | '.join(
                pct(c[f'query_success_at_{t}px']) for t in THRESHOLDS_PX) + ' |')
    lines += ['', f'## Vertex level: every query vertex, top-1 reference match within {VERTEX_TOLERANCE_PX} px', '',
              '| tau_s=R | class | query vertices | top-1 correct | reference vertices |', '|---|---|---|---|---|']
    for tau, s in summary.items():
        for label in ('water', 'land'):
            c = s[label]
            lines.append(f'| {tau} | {label} | {c["query_vertices"]} | {pct(c["vertex_top1_correct"])} | '
                         f'{c["reference_vertices"]} |')
    lines += ['', 'Per-row data: metrics/*.csv. Maps: figures/vertices_water_tau*.png.', '',
              '- Water/land is the mask value at the vertex pixel; water_fraction_R in the CSVs is the share of the R disk.',
              '- Queries are same-image crops; no flight accuracy is established.', '']
    (run/'summary.md').write_text('\n'.join(lines), encoding='utf-8')
    write_json(run/'manifest.json', dict(complete=True, files={p.relative_to(run).as_posix(): sha256(p)
               for p in sorted(run.rglob('*')) if p.is_file()}))
    print(str(run))
    print('\n'.join(lines))
    return run


if __name__ == '__main__':
    main()
