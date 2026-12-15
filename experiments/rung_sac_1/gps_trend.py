"""Rung Sac demo 1: diagnose the estimated-centre error of a frozen scale-search run against the camera GPS.

Reads `inference/` and `evaluation/run/per_query.csv` of a `rung_sac_1.scale_search` run (nothing is
re-inferred) and splits each centre error into East and North components. Reports the mean offset, the
linear trend of the North error along the strip (northing) and the residuals after removing either one.
Both corrections are fitted on the camera GPS itself, so they are diagnostics, not a localization result.
Writes `summary.json` and `centre_error_trend.png` to a fresh runs/localization/gps_trend/run*/ folder.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np

from core.common import read_json, write_json
from experiments.rung_sac.build_database import create_run
from experiments.rung_sac.common import load_reference, read_csv
from experiments.rung_sac.scale_search import best_per_query, positions

HERE = Path(__file__).resolve().parent
DEFAULT_RUN = HERE / 'runs' / 'localization' / 'scale_search_tau_s_20px_R_80px' / 'run'


def components(run):
    """Image names, East/North centre error (m) and GPS northing (m from the southernmost query)."""
    config = read_json(run / 'inference' / 'config.json')
    (reference, _, _), _ = load_reference(Path(config['database']), config['tau_s_px'],
                                          config['reference_sha256'], config['radius_px'])
    spacing = np.asarray(config['grid']['analysis_spacing_m'])
    best = best_per_query(read_csv(run / 'inference' / 'per_scale.csv'))
    rows = sorted(read_csv(run / 'evaluation' / 'run' / 'per_query.csv'), key=lambda r: r['image'])
    names = [r['image'] for r in rows]
    truth = np.array([[float(r['gps_x_work_px']), float(r['gps_y_work_px'])] for r in rows])
    centre = np.array([positions(best[n], reference['centers_px'])['center'] for n in names])
    delta = (centre - truth) * spacing  # working grid: lower-left origin, +x East, +y North
    northing = truth[:, 1] * spacing[1]
    return names, delta[:, 0], delta[:, 1], northing - northing.min()


def stats(error):
    return dict(median_m=float(np.median(error)), mean_m=float(error.mean()), max_m=float(error.max()),
                within_5_m=int((error <= 5).sum()), within_10_m=int((error <= 10).sum()))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--run', type=lambda p: Path(p).resolve(), default=DEFAULT_RUN)
    args = parser.parse_args()
    names, east, north, northing = components(args.run)
    slope, intercept = np.polyfit(northing, north, 1)
    detrended = north - (slope * northing + intercept)
    summary = dict(
        scale_search_run=str(args.run), query_count=len(names),
        northing_span_m=float(northing.max()),
        mean_offset_m=dict(east=float(east.mean()), north=float(north.mean())),
        std_m=dict(east=float(east.std()), north=float(north.std())),
        north_trend=dict(slope_m_per_100_m=float(slope * 100), intercept_m=float(intercept),
                         pearson_r=float(np.corrcoef(northing, north)[0, 1])),
        raw=stats(np.hypot(east, north)),
        minus_mean_offset=stats(np.hypot(east - east.mean(), north - north.mean())),
        minus_mean_east_and_north_trend=stats(np.hypot(east - east.mean(), detrended)),
        note='Offsets and trend are fitted on the camera GPS: diagnostics only.')
    out = create_run(HERE / 'runs' / 'localization' / 'gps_trend')
    write_json(out / 'summary.json', summary)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    line = np.array([0, northing.max()])
    axes[0].scatter(northing, north, s=18, label='North error')
    axes[0].scatter(northing, east, s=18, marker='x', label='East error')
    axes[0].plot(line, slope * line + intercept, 'k--', lw=1,
                 label=f'North fit: {slope * 100:.2f} m per 100 m, r = {summary["north_trend"]["pearson_r"]:.2f}')
    axes[0].axhline(0, color='0.6', lw=0.8)
    axes[0].set(xlabel='GPS northing from the southernmost query (m)', ylabel='Estimate minus GPS (m)',
                title='Centre error along the strip')
    axes[0].legend(fontsize=8)
    for label, key in (('Raw', 'raw'), ('Minus mean offset', 'minus_mean_offset'),
                       ('Minus mean East and North trend', 'minus_mean_east_and_north_trend')):
        error = {'raw': np.hypot(east, north),
                 'minus_mean_offset': np.hypot(east - east.mean(), north - north.mean()),
                 'minus_mean_east_and_north_trend': np.hypot(east - east.mean(), detrended)}[key]
        axes[1].plot(np.sort(error), np.arange(1, len(error) + 1) / len(error), label=label)
    axes[1].set(xlabel='Centre error (m)', ylabel='Fraction of queries',
                title=f'Cumulative error, {len(names)} queries (corrections fitted on GPS)')
    axes[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / 'centre_error_trend.png', dpi=150)
    plt.close(fig)
    print(f'Written: {out}')


if __name__ == '__main__':
    main()
