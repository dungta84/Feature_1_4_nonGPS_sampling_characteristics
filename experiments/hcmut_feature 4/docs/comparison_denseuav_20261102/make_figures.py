"""Evidence figures for the HCMUT Feature 4 vs DenseUAV comparison (reads frozen outputs only)."""
import csv, math, shutil
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]/'outputs'
FIG = HERE/'figures'
EVAL = {'R=tau_s=80 px, unfiltered': 'run_4ccc0e4afe', 'R=tau_s=80 px, drop-zero': 'run_7eea32efad',
        'R=tau_s=20 px, drop-zero': 'run_accb9cd3ac'}
BENCH = {'R80_unfiltered': 'run_372ec41a86', 'R80_dropzero': 'run_fdd9b5c5b1',
         'R20_dropzero': 'run_08325219c8', 'R20_unfiltered': 'run_fd398fdf4f'}
DENSE = {10: 51, 20: 92, 50: 103}
COLORS = ['#4C78A8', '#F58518', '#54A24B', '#B279A2']


def errors(run):
    rows = csv.DictReader(open(OUT/'m3_evaluation'/run/'per_query.csv', encoding='utf-8'))
    return np.array([float(r['proxy_error_m']) if r['proxy_error_m'] not in ('', 'inf') else math.inf for r in rows])


def success_bars():
    names = ['DenseUAV', *('Feature 4, '+k for k in EVAL)]
    counts = [[DENSE[t] for t in (10, 20, 50)]] + [[int((errors(r) <= t).sum()) for t in (10, 20, 50)] for r in EVAL.values()]
    fig, ax = plt.subplots(figsize=(9, 4.8), constrained_layout=True)
    x = np.arange(3); w = .2
    for i, (n, c) in enumerate(zip(names, counts)):
        bars = ax.bar(x+(i-1.5)*w, [100*v/112 for v in c], w, label=n, color=COLORS[i])
        ax.bar_label(bars, labels=[str(v) for v in c], fontsize=8, padding=2)
    ax.set(xticks=x, xticklabels=['Success@10 m', 'Success@20 m', 'Success@50 m'], ylabel='% of 112 queries (count on bar)',
           ylim=(0, 105), title='HCMUT V2, 112 queries: localization success')
    ax.legend(fontsize=8, loc='upper left')
    fig.savefig(FIG/'success_rates.png', dpi=150); plt.close(fig)


def error_cdf():
    fig, ax = plt.subplots(figsize=(8, 4.8), constrained_layout=True)
    for i, (n, r) in enumerate(EVAL.items(), 1):
        e = np.sort(errors(r)); ax.step(e[np.isfinite(e)], np.arange(1, np.isfinite(e).sum()+1)/112*100, where='post',
                                        label=f'Feature 4, {n}', color=COLORS[i])
    ax.plot(list(DENSE), [100*v/112 for v in DENSE.values()], 'o-', color=COLORS[0], label='DenseUAV (reported thresholds)')
    for t in (10, 20, 50):
        ax.axvline(t, color='grey', lw=.6, ls=':')
    ax.set(xscale='log', xlabel='error to provisional camera GPS (m, log scale)', ylabel='% of 112 queries within error',
           ylim=(0, 100), title='Cumulative error; Feature 4 failures never reach the curve')
    ax.legend(fontsize=8); fig.savefig(FIG/'error_cdf.png', dpi=150); plt.close(fig)


def example(bench, key, name):
    src = OUT/'m3_benchmark'/BENCH[bench]/'per_query'/key/'figures/query_and_reference_candidate.png'
    with Image.open(src) as im:
        im = im.convert('RGB'); im.thumbnail((1800, 1800))
        im.save(FIG/f'{name}.jpg', quality=85, optimize=True)


if __name__ == '__main__':
    FIG.mkdir(exist_ok=True)
    success_bars(); error_cdf()
    for n, r in EVAL.items():
        shutil.copyfile(OUT/'m3_evaluation'/r/'figures/proxy_error_distribution.png',
                        FIG/('error_distribution_'+n.split(',')[0].replace('=', '').replace(' px', '').replace('tau_s', '_tau')+'_'+n.split(', ')[1]+'.png'))
    example('R80_dropzero', 'Map_3__DJI_0698', 'example_R80_dropzero_success_q_M3_DJI_0698')
    example('R80_dropzero', 'Map_1__DJI_0109', 'example_R80_dropzero_median_q_M1_DJI_0109')
    example('R80_dropzero', 'Map_2__DJI_0353', 'example_R80_dropzero_tie_resolved_q_M2_DJI_0353')
    example('R20_dropzero', 'Map_3__DJI_0698', 'example_R20_dropzero_q_M3_DJI_0698')
    example('R20_unfiltered', 'Map_1__DJI_0008', 'example_R20_unfiltered_zero_tie_q_M1_DJI_0008')
    print('\n'.join(sorted(p.name for p in FIG.iterdir())))
