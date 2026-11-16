"""Sweep the weight ratio r = lambda_a / lambda_g of D_W on the 48 Rung Sac queries.

Only the ratio matters: argmin D_W is unchanged when both weights are scaled together.
Query descriptors are computed once; each ratio re-ranks the stored block distances.
This study reads query GPS for every ratio, so the best in-sample ratio is optimistic.
Leave-one-out selection and a GPS-free block-balancing ratio give honest estimates.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import repeat
from pathlib import Path

import numpy as np

from core.common import read_json, write_json
from experiments.rung_sac.audit_query_support import RADIUS_PX, prepare_query, read_metadata
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.old_pipeline.evaluate_localization import gps_positions, local_distance_m, statistics
from experiments.rung_sac.old_pipeline.localize_queries import (ANGLES, LAMBDA_A, LAMBDA_G, QUERY_COUNT, RUNS_ROOT,
                                                   TAUS, describe_orientations, load_reference, read_csv)
from experiments.rung_sac.reference_grid import read_reference

BASELINE_RATIO = LAMBDA_A / LAMBDA_G
SWAPPED_RATIO = LAMBDA_G / LAMBDA_A  # lambda_g and lambda_a exchanged
RATIOS = sorted({0.0, np.inf, BASELINE_RATIO, SWAPPED_RATIO, *np.logspace(-4, 4, 33).tolist()})
THRESHOLDS = (10, 20, 50)


def block_distances(query, reference):
    """Squared Euclidean distances per block, shape (n_query, n_reference)."""
    return [((np.asarray(query[k], float)[:, None] - np.asarray(reference[k], float)[None]) ** 2).sum(-1)
            for k in ('W_geom', 'W_app')]


def combine(geom, app, ratio):
    return app if ratio == np.inf else geom + ratio * app


def winner(blocks, ratio):
    """Reference row of the unique global minimum over angles, or None for empty/tied minima."""
    best, rows = np.inf, []
    for geom, app in blocks:
        if not geom.size:
            continue
        score = combine(geom, app, ratio)
        low = score.min()
        if low < best:
            best, rows = low, []
        if low == best:
            rows.extend(np.nonzero(score == low)[1].tolist())
    return rows[0] if len(rows) == 1 else None


def query_blocks(metadata, refs):
    """Per tau, one (geom, app) distance pair per angle; also block medians for balancing."""
    rgb, supported, _ = prepare_query(metadata, RADIUS_PX)
    oriented = describe_orientations(rgb, supported, refs)
    return {tau: [block_distances(oriented[tau][angle], refs[tau][0]) for angle in ANGLES] for tau in refs}


def errors_for(blocks, ratio, ref, gps, grid):
    arrays, _, geo = ref
    values = []
    for name, per_angle in blocks:
        row = winner(per_angle, ratio)
        if row is None:
            values.append(np.inf)
            continue
        coords = np.array(geo[int(arrays['candidate_ids'][row])]['wgs84_lon_lat'])
        values.append(local_distance_m(coords, gps[name], grid))
    return np.array(values)


def score(errors):
    """Selection key: more Success@50, then @20, then @10, then lower median."""
    return (*(int((errors <= t).sum()) for t in (50, 20, 10)), -float(np.median(errors)))


def leave_one_out(table):
    """table: (n_ratio, n_query) errors. Choose the ratio on 47 queries, score the held-out one."""
    chosen, held = [], []
    for i in range(table.shape[1]):
        rest = np.delete(table, i, axis=1)
        best = max(range(len(table)), key=lambda k: score(rest[k]))
        chosen.append(RATIOS[best])
        held.append(table[best, i])
    return np.array(held), chosen


def summary_row(label, tau, ratio, errors, names):
    stats = statistics(errors)
    low, high = int(np.argmin(errors)), int(np.argmax(errors))
    return dict(tau_s_px=tau, label=label, ratio_lambda_a_over_g=ratio,
                **{f'success_{t}m': stats['success_at_m'][str(t)]['count'] for t in THRESHOLDS},
                failures=stats['failure_count'], mean_m=stats['all_queries']['mean_m'],
                median_m=stats['all_queries']['median_m'], p90_m=stats['all_queries']['p90_m'],
                min_m=float(errors[low]), min_image=names[low], max_m=float(errors[high]), max_image=names[high])


def write_csv(path, rows):
    with path.open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def plot(path, rows, tau_rows):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, len(tau_rows), figsize=(6 * len(tau_rows), 4), squeeze=False)
    for ax, (tau, extra) in zip(axes[0], tau_rows.items()):
        sweep = [r for r in rows if r['tau_s_px'] == tau and 0 < r['ratio_lambda_a_over_g'] < np.inf]
        x = [r['ratio_lambda_a_over_g'] for r in sweep]
        for t in THRESHOLDS:
            ax.plot(x, [r[f'success_{t}m'] for r in sweep], marker='.', label=f'Success@{t} m')
        for ratio, style, label in extra:
            ax.axvline(ratio, ls=style, c='k', lw=1, label=label)
        ax.set(xscale='log', xlabel='r = λa / λg', ylabel='số query (trên 48)', title=f'τ_s = {tau} px, R = 80 px')
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def run(args):
    image_hash = sha256(args.reference)
    sources = dict(zip(TAUS, (args.db20, args.db40)))
    refs = {tau: load_reference(path, tau, image_hash)[0] for tau, path in sources.items()}
    metadata = read_metadata(args.queries)
    names = [Path(row['SourceFile']).name for row in metadata]
    if len(set(names)) != QUERY_COUNT:
        raise ValueError(f'Expected {QUERY_COUNT} distinct queries')
    with ProcessPoolExecutor(max_workers=4) as pool:
        computed = list(pool.map(query_blocks, metadata, repeat(refs)))
    grid = read_reference(args.reference)[0]
    gps = gps_positions(args.queries, set(names))
    output = create_run(RUNS_ROOT / 'lambda_sweep')

    rows, per_query, report, tau_lines = [], [], {}, {}
    for tau in TAUS:
        blocks = [(name, item[tau]) for name, item in zip(names, computed)]
        table = np.array([errors_for(blocks, r, refs[tau], gps, grid) for r in RATIOS])
        baseline = table[RATIOS.index(BASELINE_RATIO)]
        if args.baseline is not None:  # self-check: r = 0.5 must reproduce the frozen evaluation
            frozen = {row['image']: float(row['proxy_error_m']) for row in read_csv(args.baseline)
                      if int(row['tau_s_px']) == tau}
            np.testing.assert_allclose(baseline, [frozen[n] for n in names], rtol=0, atol=1e-6)
        # GPS-free balancing: equalize median squared block distances over all query/reference pairs.
        geom = np.concatenate([g.ravel() for _, per in blocks for g, _ in per])
        app = np.concatenate([a.ravel() for _, per in blocks for _, a in per])
        balanced = float(np.median(geom) / np.median(app))
        bal_errors = errors_for(blocks, balanced, refs[tau], gps, grid)
        loo_errors, chosen = leave_one_out(table)
        best = max(range(len(RATIOS)), key=lambda k: score(table[k]))
        swapped = table[RATIOS.index(SWAPPED_RATIO)]
        rows += [summary_row('sweep', tau, r, e, names) for r, e in zip(RATIOS, table)]
        rows += [summary_row('balanced_gps_free', tau, balanced, bal_errors, names),
                 summary_row('leave_one_out', tau, float(np.median(chosen)), loo_errors, names)]
        per_query += [dict(tau_s_px=tau, image=n, baseline_m=b, swapped_m=s, balanced_m=c, best_in_sample_m=d,
                           loo_m=e, loo_ratio=r)
                      for n, b, s, c, d, e, r in zip(names, baseline, swapped, bal_errors, table[best],
                                                     loo_errors, chosen)]
        report[tau] = dict(baseline_ratio=BASELINE_RATIO, balanced_ratio=balanced,
                           median_sq_block_distance=dict(geom=float(np.median(geom)), app=float(np.median(app))),
                           best_in_sample_ratio=RATIOS[best], loo_chosen_ratios=sorted(set(chosen)))
        tau_lines[tau] = [(BASELINE_RATIO, '-', 'hiện tại 0,5'), (balanced, '--', f'cân bằng {balanced:.3g}')]
    write_csv(output / 'sweep.csv', rows)
    write_csv(output / 'per_query.csv', per_query)
    write_json(output / 'summary.json', dict(ratios=[str(r) for r in RATIOS], taus=report,
               gps_read_for_every_ratio=True, reference_sha256=image_hash,
               database_runs={tau: str(p) for tau, p in sources.items()}))
    plot(output / 'success_vs_ratio.png', rows, tau_lines)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('queries', 'reference', 'db20', 'db40'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    parser.add_argument('--baseline', type=lambda path: Path(path).resolve(),
                        help='Frozen evaluation per_query.csv used to check r = 0.5 reproduces it')
    print(f'Lambda sweep: {run(parser.parse_args())}')


if __name__ == '__main__':
    main()
