"""Rung Sac demo 2: one table of the scale-search results of every (tau_s, R) pair.

Reads the latest `runs/localization/scale_search_tau_s_<t>px_R_<r>px/run*/evaluation/run*/` of each
pair and writes `pairs.csv` and `report.md` to a fresh run under `runs/localization/pairs_comparison/`.
Errors are against the camera GPS.
"""

import re

from core.common import read_json
from experiments.rung_sac.build_database import create_run
from experiments.rung_sac.common import read_csv, write_csv
from experiments.rung_sac_2.scale_search import RUNS_ROOT


def latest(folder, prefix='run'):
    runs = [p for p in folder.glob(f'{prefix}*') if p.is_dir()]
    return max(runs, key=lambda p: p.stat().st_mtime) if runs else None


def main():
    rows = []
    for folder in sorted(RUNS_ROOT.glob('scale_search_tau_s_*px_R_*px')):
        tau, radius = map(int, re.findall(r'\d+', folder.name.removeprefix('scale_search_')))
        run = latest(folder)
        evaluation = latest(run / 'evaluation') if run else None
        if evaluation is None:
            continue
        config = read_json(run / 'inference' / 'config.json')
        metrics = read_json(evaluation / 'metrics.json')
        per_query = read_csv(evaluation / 'per_query.csv')
        out = dict(tau_s_px=tau, radius_px=radius, database_vertices=config['database_vertices'],
                   bank_matches=sum(r['reference_type'] == 'riverbank_two_way' for r in per_query),
                   unmatched=sum(r['reference_type'] == '' for r in per_query))
        for position in ('center', 'vertex'):
            m = metrics[f'search|{position}']
            for t in ('10', '20', '50'):
                out[f'{position}_le_{t}m'] = m['success_at_m'][t]['count']
            for k in ('median_m', 'p90_m', 'max_m'):
                out[f'{position}_{k}'] = m['all_queries'][k]
        out['query_count'] = metrics['search|center']['query_count']
        out['run'] = str(evaluation.relative_to(RUNS_ROOT))
        rows.append(out)
    rows.sort(key=lambda r: (r['tau_s_px'], r['radius_px']))
    output = create_run(RUNS_ROOT / 'pairs_comparison')
    write_csv(output / 'pairs.csv', rows, list(rows[0]))

    def f(v):
        return 'inf' if v == 'inf' else f'{v:.2f}'
    lines = ['# Rung Sac demo 2: scale search for every (tau_s, R) pair', '',
             'Errors in metres against the camera GPS. n = number of queries.', '',
             '| tau_s (px) | R (px) | DB vertices | Centre <= 10 / 20 / 50 m | Centre median | Centre P90 | '
             'Centre max | Vertex <= 10 / 20 / 50 m | Vertex median | Bank matches | No match |',
             '|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|']
    for r in rows:
        n = r['query_count']
        lines.append(f'| {r["tau_s_px"]} | {r["radius_px"]} | {r["database_vertices"]} | '
                     f'{r["center_le_10m"]} / {r["center_le_20m"]} / {r["center_le_50m"]} (of {n}) | '
                     f'{f(r["center_median_m"])} | {f(r["center_p90_m"])} | {f(r["center_max_m"])} | '
                     f'{r["vertex_le_10m"]} / {r["vertex_le_20m"]} / {r["vertex_le_50m"]} | '
                     f'{f(r["vertex_median_m"])} | {r["bank_matches"]} | {r["unmatched"]} |')
    (output / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(output)


if __name__ == '__main__':
    main()
