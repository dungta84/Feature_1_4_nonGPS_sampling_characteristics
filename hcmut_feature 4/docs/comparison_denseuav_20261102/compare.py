"""Feature 4 HCMUT runs vs DenseUAV on the same 112 queries (proxy error in metres)."""
import csv, json, math
from pathlib import Path
import numpy as np
OUT = Path(__file__).resolve().parents[2]/'outputs'
RUNS = [('Feature 4, R=tau_s=80 px, unfiltered', 'm3_evaluation/run_4ccc0e4afe'),
        ('Feature 4, R=tau_s=80 px, drop-zero', 'm3_evaluation/run_7eea32efad'),
        ('Feature 4, R=tau_s=20 px, drop-zero', 'm3_evaluation/run_accb9cd3ac')]
DENSE = dict(s10=51, s20=92, s50=103, mean=31.46, median=10.89, p90=30.22, max=431.36, fail=None, n=112)
def stats(folder):
    rows = list(csv.DictReader(open(OUT/folder/'per_query.csv', encoding='utf-8')))
    e = np.array([float(r['proxy_error_m']) if r['proxy_error_m'] not in ('', 'inf') else math.inf for r in rows])
    fin = e[np.isfinite(e)]
    return dict(n=len(e), s10=int((e <= 10).sum()), s20=int((e <= 20).sum()), s50=int((e <= 50).sum()),
                fail=int((~np.isfinite(e)).sum()), mean=float(fin.mean()), median=float(np.median(fin)),
                p90=float(np.percentile(fin, 90)), max=float(fin.max()), median_all=float(np.median(e)))
table = [('DenseUAV (owner-supplied)', DENSE)] + [(name, stats(f)) for name, f in RUNS]
pct = lambda k, n: f'{100*k/n:.2f}% ({k}/{n})'
lines = ['| Method | Success@10m | Success@20m | Success@50m | Mean (m) | Median (m) | P90 (m) | Max (m) | Failures |', '|---|---|---|---|---|---|---|---|---|']
for name, s in table:
    lines.append(f"| {name} | {pct(s['s10'], s['n'])} | {pct(s['s20'], s['n'])} | {pct(s['s50'], s['n'])} | {s['mean']:.2f} | {s['median']:.2f} | {s['p90']:.2f} | {s['max']:.2f} | {'-' if s['fail'] is None else s['fail']} |")
out = '\n'.join(['# HCMUT V2, 112 queries: Feature 4 vs DenseUAV', '',
    'Success counts use all 112 queries (Feature 4 failures = miss). Mean/median/P90/max for Feature 4 are over finite predictions only.',
    'Feature 4 error = matched reference vertex vs provisional camera GPS (proxy, not image-centre error). DenseUAV numbers as supplied by the owner.', '', *lines, '',
    'Runs: ' + '; '.join(f'{n}: {f}' for n, f in RUNS), ''])
print(out)
Path(__file__).with_name('comparison.md').write_text(out, encoding='utf-8', newline='\n')
json.dump(dict(table), open(Path(__file__).with_name('comparison.json'), 'w', newline='\n'), indent=2)
