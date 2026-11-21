"""Freeze DenseUAV rankings and score DenseUAV and Feature 4 on a Rung Sac test set with one protocol.

`freeze`: read DenseUAV's `pytorch_result_1.mat` in a run's `inference/`, rank the gallery tiles of
every query by cosine similarity (features are L2-normalised by DenseUAV), write `rankings.csv` and a
SHA-256 `prediction_manifest.json`. No GPS is read.

`score`: verify every frozen run (DenseUAV manifests here, the Feature 4 scale-search manifest with
`rung_sac_2.scale_search.verify_freeze`), then read the demo 2 camera GPS (EXIF) and report, per method:
- position error in metres (DenseUAV: centre of the top-1 tile; Feature 4: estimated image centre, and
  the same snapped to the nearest gallery tile), <= 10 / 20 / 50 m, mean, median, P90, max;
- R@K: a ranked tile is correct when its centre lies within CORRECT_RADIUS_M of the GPS;
- SDM@K with DenseUAV's formula (evaluateDistance.py): weights 1 - (i-1)/K, exp(-5000 * d) with d the
  Euclidean distance in degrees between (lon, lat) of the tile centre and of the GPS.
Feature 4's ranking is its 15 per-multiple best pairs sorted by D_W, each mapped to the tile nearest to
its estimated centre, duplicates removed. Chance and ceiling rows are computed from the gallery alone.
"""

import argparse
from math import comb
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from core.common import read_json, write_json
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.common import gps_positions, load_reference, read_csv, write_csv
from experiments.rung_sac.reference_grid import read_reference
from experiments.rung_sac.scale_search import positions
from experiments.rung_sac.vertex_localization import to_work
from experiments.rung_sac_2.scale_search import verify_freeze as verify_feature4

HERE = Path(__file__).resolve().parent
RUNS_ROOT = HERE / 'runs'
FEATURE4_RUN = (HERE.parent / 'rung_sac_2' / 'runs' / 'localization' / 'scale_search_tau_s_20px_R_80px' / 'run')
CORRECT_RADIUS_M = 15.0  # half the 10 m stride plus 10 m; fixed before scoring
KS = (1, 3, 5, 10)
THRESHOLDS_M = (10, 20, 50)
SDM_DECAY = 5e3  # per degree, as DenseUAV evaluateDistance.py


# ---------------------------------------------------------------- metrics (pure functions)

def sdm_at_k(distances_deg, k):
    """DenseUAV SDM@K for one query: distances (degrees) of its ranked tiles, best first."""
    d = np.asarray(distances_deg[:k], dtype=float)
    if len(d) < k:  # a shorter ranking counts missing ranks as infinitely far
        d = np.concatenate([d, np.full(k - len(d), np.inf)])
    weight = 1 - np.arange(k) / k
    return float(np.sum(np.exp(-SDM_DECAY * d) * weight) / np.sum(weight))


def recall_at_k(correct_flags, k):
    return bool(np.any(np.asarray(correct_flags[:k], dtype=bool)))


def chance_recall(n_tiles, n_correct, k):
    """Probability that a uniformly random ranking has a correct tile in its top K."""
    if n_correct == 0:
        return 0.0
    return 1 - comb(n_tiles - n_correct, k) / comb(n_tiles, k) if k <= n_tiles - n_correct else 1.0


def error_stats(errors):
    e = np.asarray(errors, dtype=float)
    out = {f'within_{t}_m': int((e <= t).sum()) for t in THRESHOLDS_M}
    out.update(mean_m=float(e.mean()), median_m=float(np.median(e)), p90_m=float(np.percentile(e, 90)),
               max_m=float(e.max()), query_count=len(e))
    return out


# ---------------------------------------------------------------- freeze

def manifest_for(run, extra):
    inference = run / 'inference'
    artifacts = {p.relative_to(inference).as_posix(): sha256(p) for p in sorted(inference.rglob('*')) if p.is_file()}
    return dict(gps_position_read=False, artifacts=artifacts, **extra)


def verify_manifest(run):
    manifest = read_json(run / 'prediction_manifest.json')
    if manifest_for(run, {})['artifacts'] != manifest['artifacts']:
        raise ValueError(f'Frozen files of {run} disagree with its manifest')
    return manifest


def freeze(args):
    inference = args.run / 'inference'
    mat = loadmat(inference / 'pytorch_result_1.mat')
    qf, gf = mat['query_f'], mat['gallery_f']
    q_label, g_label = np.ravel(mat['query_label']).astype(int), np.ravel(mat['gallery_label']).astype(int)
    queries = {int(r['query_id']): r['image'] for r in read_csv(args.dataset / 'queries.csv')}
    if sorted(q_label.tolist()) != sorted(queries) or len(g_label) != len(read_csv(args.dataset / 'gallery.csv')):
        raise ValueError('DenseUAV features do not match the exported queries or gallery')
    scores = qf @ gf.T
    rows = []
    for i, q in enumerate(q_label):
        order = np.argsort(-scores[i], kind='stable')
        rows += [dict(query_id=int(q), image=queries[int(q)], rank=r + 1, tile_id=int(g_label[j]),
                      score=float(scores[i, j])) for r, j in enumerate(order)]
    write_csv(inference / 'rankings.csv', rows, list(rows[0]))
    write_json(args.run / 'prediction_manifest.json', manifest_for(args.run, dict(
        query_count=len(q_label), gallery_tiles=len(g_label), checkpoint=str(args.checkpoint),
        checkpoint_sha256=sha256(args.checkpoint), dataset=str(args.dataset),
        dataset_summary_sha256=sha256(args.dataset / 'summary.json'))))
    print(f'Frozen: {args.run}')


# ---------------------------------------------------------------- score

def denseuav_predictions(run, tiles):
    ranked = {}
    for r in sorted(read_csv(run / 'inference' / 'rankings.csv'), key=lambda r: int(r['rank'])):
        ranked.setdefault(r['image'], []).append(int(r['tile_id']))
    return {n: dict(ranking=ids, position=tiles[ids[0]]) for n, ids in ranked.items()}


def feature4_predictions(run, tile_xy, tile_ids, reference_sha):
    verify_feature4(run)
    config = read_json(run / 'inference' / 'config.json')
    if config['reference_sha256'] != reference_sha:
        raise ValueError('The Feature 4 run used another image R than the exported gallery')
    (reference, _, _), _ = load_reference(Path(config['database']), config['tau_s_px'], config['reference_sha256'],
                                          config['radius_px'])
    centers = reference['centers_px']
    rows = [r for r in read_csv(run / 'inference' / 'per_scale.csv') if r.get('distance') not in (None, '')]
    out = {}
    for name in sorted({r['image'] for r in rows}):
        mine = sorted((r for r in rows if r['image'] == name), key=lambda r: float(r['distance']))
        estimates = [positions(r, centers)['center'] for r in mine]
        ranking = []
        for xy in estimates:
            tile = tile_ids[int(np.argmin(np.linalg.norm(tile_xy - xy, axis=1)))]
            if tile not in ranking:
                ranking.append(tile)
        out[name] = dict(ranking=ranking, position=np.asarray(estimates[0]))
    return out


def evaluate_method(predictions, truth_xy, truth_ll, tiles, tile_ll, spacing):
    per_query, recalls, sdms, errors = {}, {k: [] for k in KS}, {k: [] for k in KS}, []
    for name, pred in sorted(predictions.items()):
        error = float(np.linalg.norm((pred['position'] - truth_xy[name]) * spacing))
        dist_m = [float(np.linalg.norm((tiles[t] - truth_xy[name]) * spacing)) for t in pred['ranking']]
        dist_deg = [float(np.linalg.norm(tile_ll[t] - truth_ll[name])) for t in pred['ranking']]
        correct = [d <= CORRECT_RADIUS_M for d in dist_m]
        for k in KS:
            recalls[k].append(recall_at_k(correct, k))
            sdms[k].append(sdm_at_k(dist_deg, k))
        errors.append(error)
        first_correct = next((i + 1 for i, c in enumerate(correct) if c), None)
        per_query[name] = dict(error_m=error, top1_tile=pred['ranking'][0], top1_tile_distance_m=dist_m[0],
                               first_correct_rank=first_correct)
    summary = error_stats(errors)
    summary.update({f'R@{k}': float(np.mean(recalls[k])) for k in KS})
    summary.update({f'SDM@{k}': float(np.mean(sdms[k])) for k in KS})
    return summary, per_query


def reference_rows(truth_xy, truth_ll, tiles, tile_ll, spacing):
    """Chance (uniform random ranking) and ceiling (tiles ranked by true distance) rows."""
    n = len(tiles)
    ceiling = {}
    for name in truth_xy:
        order = sorted(tiles, key=lambda t: np.linalg.norm((tiles[t] - truth_xy[name]) * spacing))
        ceiling[name] = dict(ranking=order, position=tiles[order[0]])
    ceil_summary, _ = evaluate_method(ceiling, truth_xy, truth_ll, tiles, tile_ll, spacing)
    chance = {}
    for k in KS:
        values = []
        for name in truth_xy:
            good = sum(np.linalg.norm((tiles[t] - truth_xy[name]) * spacing) <= CORRECT_RADIUS_M for t in tiles)
            values.append(chance_recall(n, good, k))
        chance[f'R@{k}'] = float(np.mean(values))
    mean_err = [np.mean([np.linalg.norm((tiles[t] - truth_xy[n]) * spacing) for t in tiles]) for n in truth_xy]
    chance['mean_m'] = float(np.mean(mean_err))
    return chance, ceil_summary


def fmt_row(label, m):
    hits = ' | '.join(f'{m[f"within_{t}_m"]}/{m["query_count"]}' for t in THRESHOLDS_M)
    stats = ' | '.join(f'{m[k]:.2f}' for k in ('mean_m', 'median_m', 'p90_m', 'max_m'))
    rk = ' | '.join(f'{100 * m[f"R@{k}"]:.1f}' for k in KS)
    sdm = ' | '.join(f'{100 * m[f"SDM@{k}"]:.1f}' for k in KS)
    return f'| {label} | {hits} | {stats} | {rk} | {sdm} |'


def score(args):
    summary = read_json(args.dataset / 'summary.json')
    test_cfg = summary['config']['test']
    tiles_rows = read_csv(args.dataset / 'gallery.csv')
    tiles = {int(r['tile_id']): np.array([float(r['center_x_work_px']), float(r['center_y_work_px'])]) for r in tiles_rows}
    tile_ll = {int(r['tile_id']): np.array([float(r['longitude_deg']), float(r['latitude_deg'])]) for r in tiles_rows}
    tile_ids = sorted(tiles)
    tile_xy = np.array([tiles[t] for t in tile_ids])

    methods = {}
    for label, run in args.denseuav:
        verify_manifest(run)
        methods[label] = (denseuav_predictions(run, tiles), str(run))
    f4 = feature4_predictions(args.feature4, tile_xy, tile_ids, summary['test']['reference_sha256'])
    methods['Feature 4 (scale search, estimated centre)'] = (f4, str(args.feature4))
    methods['Feature 4, snapped to the nearest tile'] = (
        {n: dict(ranking=p['ranking'], position=tiles[p['ranking'][0]]) for n, p in f4.items()}, str(args.feature4))

    # Only now is the GPS read.
    grid, _, _ = read_reference(Path(test_cfg['reference']))
    spacing = np.asarray(grid.analysis_spacing_m)
    names = {r['image'] for r in read_csv(args.dataset / 'queries.csv')}
    gps = gps_positions(Path(test_cfg['queries']), names)
    truth_xy = {n: to_work(grid, gps[n]) for n in names}
    truth_ll = {n: np.asarray(gps[n]) for n in names}
    for label, (pred, _) in methods.items():
        if set(pred) != names:
            raise ValueError(f'{label} does not cover the {len(names)} exported queries')

    results, per_query = {}, {}
    for label, (pred, source) in methods.items():
        results[label], per_query[label] = evaluate_method(pred, truth_xy, truth_ll, tiles, tile_ll, spacing)
        results[label]['source'] = source
    chance, ceiling = reference_rows(truth_xy, truth_ll, tiles, tile_ll, spacing)

    out = create_run(RUNS_ROOT / 'evaluation')
    write_json(out / 'metrics.json', dict(results=results, chance=chance, ceiling=ceiling,
                                          correct_radius_m=CORRECT_RADIUS_M, gallery_tiles=len(tiles), dataset=str(args.dataset)))
    rows = []
    for name in sorted(names):
        row = dict(image=name)
        for label in methods:
            q = per_query[label][name]
            row.update({f'{label} | error_m': q['error_m'], f'{label} | top1_tile': q['top1_tile'],
                        f'{label} | first_correct_rank': q['first_correct_rank']})
        rows.append(row)
    write_csv(out / 'per_query.csv', rows, list(rows[0]))

    head = ('| Method | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) | '
            + ' | '.join(f'R@{k} (%)' for k in KS) + ' | ' + ' | '.join(f'SDM@{k} (%)' for k in KS) + ' |')
    test_name = test_cfg.get('name', 'test_demo2').replace('test_demo', 'demo ')
    lines = [f'# Rung Sac {test_name}: DenseUAV vs Feature 4, scored against the camera GPS', '',
             f'{len(names)} queries, gallery of {len(tiles)} north-up tiles of image R (stride '
             f'{summary["test"]["stride_px"] * spacing[0]:.0f} m, side {summary["test"]["tile_side_px"]} px). '
             f'A tile is correct within {CORRECT_RADIUS_M:g} m of the GPS. SDM uses DenseUAV\'s formula.', '',
             head, '|---' + '|---:' * (len(THRESHOLDS_M) + 4 + 2 * len(KS)) + '|']
    lines += [fmt_row(label, m) for label, m in results.items()]
    lines.append(fmt_row('Ceiling (tiles ranked by true distance)', ceiling))
    lines.append('| Chance (random ranking) | | | | ' + f'{chance["mean_m"]:.2f} | | | | '
                 + ' | '.join(f'{100 * chance[f"R@{k}"]:.1f}' for k in KS) + ' | | | | |')
    lines += ['', '## Per query, position error (m)', '',
              '| Image | ' + ' | '.join(methods) + ' |', '|---' + '|---:' * len(methods) + '|']
    for name in sorted(names):
        lines.append(f'| {name} | ' + ' | '.join(f'{per_query[l][name]["error_m"]:.2f}' for l in methods) + ' |')
    (out / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'Evaluation: {out}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    path = lambda p: Path(p).resolve()
    f = sub.add_parser('freeze')
    f.add_argument('--run', type=path, required=True)
    f.add_argument('--dataset', type=path, required=True)
    f.add_argument('--checkpoint', type=path, required=True)
    s = sub.add_parser('score')
    s.add_argument('--dataset', type=path, required=True)
    s.add_argument('--denseuav', nargs=2, action='append', default=[], metavar=('LABEL', 'RUN'),
                   help='a frozen DenseUAV run and its table label; repeatable')
    s.add_argument('--feature4', type=path, default=FEATURE4_RUN,
                   help='frozen Feature 4 scale-search run on the same test set (default: demo 2)')
    args = parser.parse_args()
    if args.command == 'score':
        args.denseuav = [(label, path(run)) for label, run in args.denseuav]
    {'freeze': freeze, 'score': score}[args.command](args)


if __name__ == '__main__':
    main()
