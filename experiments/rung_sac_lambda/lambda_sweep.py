"""Rung Sac: sweep the weight ratio r = lambda_a / lambda_g of D_W on demo 1 (48 queries) and demo 2 (14).

D_W^2 = lambda_g * G + lambda_a * A with G = ||dW_geom||^2 and A = ||dW_app||^2, so only r changes the
argmin. Everything else is reused from the two experiments, unchanged: the reference databases
(`rung_sac_1/runs/database/run`, `rung_sac_2/runs/database/run`, tau_s = 20 px, R = 80 px), the raw-vertex
caches of their scale searches, the rotation 360 - FlightYawDegree and the 15 multiples 0.65-1.00 of the
EXIF footprint (`rung_sac.scale_search.MULTIPLES`). G and A of every (query, multiple, query vertex,
database vertex) are computed once, saved to `runs/<set>/matrices/`, and r is swept without touching
descriptors again. GPS is read only after the matrices exist.

Reported per r: the full scale search (smallest D_W over multiples) and a fixed multiple, both scored on
the estimated image centre against the camera GPS. "Best in sample" picks r with the answer, so
leave-one-out and a GPS-free balance ratio (median G / median A) are reported too.

    python -B -m experiments.rung_sac_lambda.lambda_sweep --dataset 1
    python -B -m experiments.rung_sac_lambda.lambda_sweep --dataset 2
    python -B -m experiments.rung_sac_lambda.lambda_sweep --report      # merge both into README.md
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
import json
import os
from pathlib import Path
from time import perf_counter

import numpy as np

from experiments.rung_sac.audit_query_support import load_query, read_metadata
from experiments.rung_sac.build_database import sha256
from experiments.rung_sac.common import gps_positions, load_reference, read_csv, write_csv
from experiments.rung_sac.crop_gallery import describe_image
from experiments.rung_sac.exif_calibration import north_up_angle
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, ReferenceGrid
from experiments.rung_sac.scale_search import MULTIPLES
from experiments.rung_sac.vertex_localization import to_work
from experiments.rung_sac_2.scale_search import read_exif

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parent
# Dataset root: data/ in the repository unless RUNG_SAC_DATA points elsewhere.
DATASETS = Path(os.environ.get('RUNG_SAC_DATA', EXPERIMENTS.parent / 'data'))
WORKERS = 8
TAU, RADIUS = 20, 80
SETS = {
    '1': dict(name='Rung Sac demo 1 (48 queries)', root=EXPERIMENTS / 'rung_sac_1',
              queries=DATASETS / 'Rung_Sac_1/Rung_Sac_Demo_1', reference=DATASETS / 'Rung_Sac_1/Rung_Sac_demo.png'),
    '2': dict(name='Rung Sac demo 2 (14 queries)', root=EXPERIMENTS / 'rung_sac_2',
              queries=DATASETS / 'Rung_Sac_2/Rung_Sac_Demo_2', reference=DATASETS / 'Rung_Sac_2/Rung_Sac_demo_2.png'),
}
FIXED_MULTIPLE = 0.8  # the fixed multiple of the sensitivity tables in both READMEs
RATIOS = sorted({0.0, 0.5, 2.0, 1.0, float('inf')} | {float(x) for x in np.round(np.logspace(-2, 2, 33), 5)})


def sq(a, b):
    return ((a[:, None, :] - b[None, :, :]) ** 2).sum(-1)


def matrices_one(row, yaw, exif_factor, reference, config, cache_root):
    """G, A and the query-vertex offsets at every multiple of one query (same steps as `search_one`)."""
    image = Path(row['SourceFile']).name
    geometry = dict(native_size_wh=[row['File:ImageWidth'], row['File:ImageHeight']],
                    angle_ccw_deg=north_up_angle(yaw))
    out = {}
    for multiple in MULTIPLES:
        rgb, valid, _, _ = load_query(row, geometry | dict(px_per_native_px=float(multiple * exif_factor)))
        query = describe_image(rgb, valid, config, cache_root)
        if query['failure'] or not query['medoid'].any():
            continue
        m = query['medoid']
        out[float(multiple)] = (sq(query['W_geom'][m].astype(np.float64), reference['W_geom'].astype(np.float64)),
                                sq(query['W_app'][m].astype(np.float64), reference['W_app'].astype(np.float64)),
                                np.asarray(query['xy'][m], dtype=np.float64))
    return image, out


def choose(mats, r, multiples=None):
    """(D, multiple, query vertex, reference) with the smallest G + r A (r = inf: A only)."""
    best = None
    for multiple, (g, a, _) in mats.items():
        if multiples is not None and multiple not in multiples:
            continue
        d = a if np.isinf(r) else g + r * a
        q, k = np.unravel_index(d.argmin(), d.shape)
        if best is None or d[q, k] < best[0]:
            best = (float(d[q, k]), multiple, int(q), int(k))
    return best


def stats(errors):
    e = np.asarray(errors, dtype=float)
    return dict(n=len(e), at5=int((e <= 5).sum()), at10=int((e <= 10).sum()), at20=int((e <= 20).sum()),
                at50=int((e <= 50).sum()), mean=float(e.mean()), median=float(np.median(e)),
                p90=float(np.percentile(e, 90)), max=float(e.max()))


def rank_key(e):
    e = np.asarray(e, dtype=float)
    return (-(e <= 20).sum(), -(e <= 10).sum(), float(np.median(e)))


def run_dataset(key):
    cfg = SETS[key]
    out = HERE / 'runs' / f'demo_{key}'
    (out / 'matrices').mkdir(parents=True, exist_ok=True)
    started = perf_counter()
    database = cfg['root'] / 'runs/database/run' / f'tau_s_{TAU}px_R_{RADIUS}px'
    (reference, config, _), summary = load_reference(database, TAU, sha256(cfg['reference']), RADIUS)
    metadata = read_metadata(cfg['queries'])
    exif = {row['FileName']: row for row in read_exif(cfg['queries'])}
    names = [Path(m['SourceFile']).name for m in metadata]
    exif_width_m = float(np.median([2 * r['RelativeAltitude'] * np.tan(np.radians(r['FOV']) / 2)
                                    for r in exif.values()]))
    exif_factor = exif_width_m / ANALYSIS_GSD_M / metadata[0]['File:ImageWidth']
    cache = cfg['root'] / 'runs/localization/scale_search/raw_vertices'
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        found = dict(pool.map(matrices_one, metadata, [exif[n]['FlightYawDegree'] for n in names],
                              repeat(exif_factor), repeat(reference), repeat(config), repeat(cache)))
    for n, mats in found.items():  # reusable: later sweeps over other r need no descriptors
        np.savez_compressed(out / 'matrices' / f'{Path(n).stem}.npz', **{
            f'{part}_{m:.3f}': arr[i] for m, arr in mats.items() for i, part in enumerate(('G', 'A', 'xy'))})
    print(f'[{key}] matrices done in {perf_counter() - started:.0f} s', flush=True)

    grid = ReferenceGrid(**summary['grid'])  # GPS is read only now
    spacing = np.asarray(grid.analysis_spacing_m)
    centers = reference['centers_px']
    gps = gps_positions(cfg['queries'], set(names))
    truth = {n: to_work(grid, gps[n]) for n in names}

    def err(n, pick):
        _, multiple, q, k = pick
        return float(np.linalg.norm((centers[k] - found[n][multiple][2][q] - truth[n]) * spacing))

    all_g = np.concatenate([g.ravel() for n in names for g, _, _ in found[n].values()])
    all_a = np.concatenate([a.ravel() for n in names for _, a, _ in found[n].values()])
    balance = float(np.median(all_g) / np.median(all_a))
    ratios = sorted(set(RATIOS) | {balance})
    full = {r: {n: err(n, choose(found[n], r)) for n in names} for r in ratios}
    fixed = {r: {n: err(n, choose(found[n], r, {FIXED_MULTIPLE})) for n in names} for r in ratios}

    rows = [dict(ratio=r, note='balance (no GPS)' if r == balance else '',
                 **{f'search_{k}': v for k, v in stats(list(full[r].values())).items()},
                 **{f'fixed_{k}': v for k, v in stats(list(fixed[r].values())).items()}) for r in ratios]
    write_csv(out / 'sweep.csv', rows, list(rows[0]))
    write_csv(out / 'per_query_r0.5.csv', [dict(image=n, search_m=full[0.5][n], fixed_m=fixed[0.5][n]) for n in names],
              ['image', 'search_m', 'fixed_m'])

    def loo(table):
        picked, errs = [], []
        for n in names:
            rest = [m for m in names if m != n]
            r = min(ratios, key=lambda r: rank_key([table[r][m] for m in rest]))
            picked.append(r)
            errs.append(table[r][n])
        return stats(errs), picked

    loo_search, picked_search = loo(full)
    loo_fixed, _ = loo(fixed)
    best = min(ratios, key=lambda r: rank_key(list(full[r].values())))
    best_fixed = min(ratios, key=lambda r: rank_key(list(fixed[r].values())))
    summary_out = dict(
        dataset=cfg['name'], queries=len(names), database=str(database), database_vertices=len(centers),
        fixed_multiple=FIXED_MULTIPLE, balance_ratio=balance, best_in_sample_search=best,
        best_in_sample_fixed=best_fixed, loo_search=loo_search, loo_fixed=loo_fixed,
        loo_search_picked_ratios=sorted(set(picked_search)), seconds=perf_counter() - started)
    (out / 'summary.json').write_text(json.dumps(summary_out, indent=2), encoding='utf-8')
    print(json.dumps(summary_out, indent=2))
    for r in (0.0, 0.5, 1.0, balance, float('inf')):
        print(f'[{key}] r={r:.4g}', 'search', stats(list(full[r].values())), 'fixed', stats(list(fixed[r].values())))


def fmt(x, nd=2):
    return 'inf' if x == float('inf') else f'{x:.{nd}f}'.replace('.', ',')


def report():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    lines = ['# Rung Sac: sweep of the weight ratio λa / λg on both datasets (demo 1: 48 queries, demo 2: 14 queries)', '',
             'Only r = λa / λg changes argmin D_W (scaling both weights by a constant leaves it unchanged), so λg = 1 and r is swept. '
             'r = 0 is geometry only, r = ∞ is appearance only, r = 0.5 is the default, r = 2 is λg = 0.5, λa = 1. '
             'Databases, raw-vertex caches, rotation (360 − FlightYawDegree) and the 15 multiples 0.65–1.00 are reused unchanged from `rung_sac_1` and `rung_sac_2`, '
             'τ_s = 20 px, R = 80 px. Error is the estimated image centre against the camera GPS. Script: [lambda_sweep.py](lambda_sweep.py).', '']
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    for col, key in enumerate(SETS):
        d = HERE / 'runs' / f'demo_{key}'
        if not (d / 'sweep.csv').exists():
            continue
        rows = read_csv(d / 'sweep.csv')
        s = json.loads((d / 'summary.json').read_text(encoding='utf-8'))
        by = {float(r['ratio']): r for r in rows}
        n = s['queries']
        lines += [f'## {SETS[key]["name"]}', '',
                  f'Database: {s["database_vertices"]} vertices. GPS-free balance ratio (median G / median A) = {fmt(s["balance_ratio"], 3)}. '
                  f'Best in sample (scale search): r = {fmt(s["best_in_sample_search"], 3)}.', '',
                  '| Setting | r | ≤ 5 m | ≤ 10 m | ≤ 20 m | ≤ 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        picks = [('Geometry only', 0.0), ('**Default λg = 1, λa = 0.5**', 0.5), ('λg = λa', 1.0), ('Swapped λg = 0.5, λa = 1', 2.0),
                 ('GPS-free balance', s['balance_ratio']), ('Best in sample', s['best_in_sample_search']), ('Appearance only', float('inf'))]
        for prefix, title in (('search', 'Search over 15 multiples'), ('fixed', f'Fixed multiple {FIXED_MULTIPLE:g}')):
            lines += [f'| **{title}** | | | | | | | | | |']
            for label, r in picks:
                x = by[min(by, key=lambda k: abs(k - r) if np.isfinite(r) and np.isfinite(k) else (0 if k == r else 1e9))]
                lines.append(f'| {label} | {fmt(float(x["ratio"]), 3)} | ' + ' | '.join(
                    x[f'{prefix}_{k}'] if k.startswith('at') else fmt(float(x[f'{prefix}_{k}'])) for k in
                    ('at5', 'at10', 'at20', 'at50', 'mean', 'median', 'p90', 'max')) + ' |')
            l = s['loo_search'] if prefix == 'search' else s['loo_fixed']
            lines.append(f'| Leave-one-out | | {l["at5"]} | {l["at10"]} | {l["at20"]} | {l["at50"]} | {fmt(l["mean"])} | {fmt(l["median"])} | {fmt(l["p90"])} | {fmt(l["max"])} |')
        lines.append('')
        xs = [float(r['ratio']) for r in rows if 0 < float(r['ratio']) < float('inf')]
        for row, (prefix, title) in enumerate((('search', 'Scale search'), ('fixed', f'Fixed {FIXED_MULTIPLE:g}'))):
            ax = axes[row, col]
            for k, c in (('at5', 'C2'), ('at10', 'C0'), ('at20', 'C1')):
                ax.plot(xs, [int(by[x][f'{prefix}_{k}']) for x in xs], c, label=f'≤ {k[2:]} m')
            ax.axvline(0.5, color='gray', ls='--', lw=1)
            ax.set_xscale('log'); ax.set_ylim(0, n + 1); ax.set_title(f'demo {key}, {title}'); ax.set_xlabel('r = λa/λg')
            ax.set_ylabel(f'queries / {n}'); ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(HERE / 'success_vs_ratio.png', dpi=130)
    lines += ['![success vs r](success_vs_ratio.png)', '']
    (HERE / 'README.md').write_text('\n'.join(lines), encoding='utf-8')
    print('wrote', HERE / 'README.md')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--dataset', choices=sorted(SETS))
    parser.add_argument('--report', action='store_true')
    args = parser.parse_args()
    if args.dataset:
        run_dataset(args.dataset)
    if args.report:
        report()


if __name__ == '__main__':
    main()
