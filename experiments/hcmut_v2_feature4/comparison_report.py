"""Generate a comparison report and scientific diagnostics after scoring only."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np


def number(value):
    return f'{value:.2f}' if isinstance(value, (int, float)) else str(value)


def percent(value):
    return f'{100*value:.2f}%'


def write_comparison_report(folder, metrics, baseline, config, prediction_run):
    folder, prediction_run = Path(folder), Path(prediction_run)
    gal, center = metrics['gallery_center_localization'], metrics['predicted_image_center_localization']
    nearest = metrics['nearest_gallery_identity_retrieval']
    lines = ['# Feature 4 vs DenseUAV: HCMUT V2 exploratory benchmark', '',
        '**Exploratory fixed calibration assumptions; provisional camera-GPS target.**', '',
        'This is an executable comparison on all 112 original query images and all 393 fixed gallery images. '
        'It is not independently validated absolute localization accuracy. No calibration or matching parameter was selected using these errors.', '',
        '## Inputs and prediction policy', '',
        f'- Saved Phase 3 reference: `{config["reference_run"]}`; 2,491 raw 128D descriptors; no rebuild.',
        '- Original segmentation, numerical nearest-hull candidates, CC medoids and raw integral descriptors are reused unchanged.',
        '- GSD proxy: relative altitude * 36 / (35mm-equivalent focal length * source image width). '
        'The horizontal-equivalence, active sensor crop and actual AGL are unverified.',
        '- Heading proxy: DJI yaw is assumed clockwise from UTM grid north to image top. '
        'North reference and camera mounting alignment are unverified.',
        '- Query images are resampled to 0.1953125 m/px and a centered valid north-up crop. '
        'The original image center maps exactly to the crop center; there is no anisotropic stretching.',
        '- R=60px, tau_s=60px, raw pixel area=1, lambda_g=1, lambda_a=0.5. No scale/heading search or test-error optimization.',
        '- All 393 galleries are searched. Gallery score is its minimum original weighted candidate-pair distance. '
        'Tie representatives follow query local ID then reference global ID.',
        '- Exact global minimum ties, empty candidates and processing errors are primary failures. '
        'Deterministic tie representatives remain diagnostic only.', '',
        '## Definitions', '',
        'Spatial Recall@K uses any of the K ranked fixed gallery centers within an inclusive 10/20/50m radius of camera GPS. '
        'Success@threshold for a single gallery center equals spatial Recall@1.', '',
        'Nearest-gallery identity Recall@K uses the nearest fixed gallery center(s) as the positive ID(s), with a 1e-8m tie tolerance. '
        'It is a separate retrieval definition. The supplied DenseUAV unqualified Recall@1=52.68% and Recall@5=92.86% '
        'have no established target definition in the saved notebook and are not silently equated to either definition.', '',
        'Continuous errors use the existing image-center extension after preprocessing, then the matched gallery affine. '
        'A reference candidate position is not scored as the camera/image center. No geographic Top-5 center-recall claim is made.', '',
        '## Primary all-query errors', '',
        '| Metric | Feature 4 gallery centers | Feature 4 image-center estimates | DenseUAV gallery centers |',
        '|---|---:|---:|---:|']
    for key, label in [('mean_top1_error_m', 'Mean error (m)'), ('median_top1_error_m', 'Median error (m)'),
                       ('p90_top1_error_m', 'P90 error (m)'), ('max_top1_error_m', 'Maximum error (m)')]:
        lines.append(f'| {label} | {number(gal[key])} | {number(center[key])} | {number(baseline[key])} |')
    for threshold in ('10', '20', '50'):
        lines.append(f'| Success@{threshold}m | {percent(gal["success_at_m"][threshold])} | '
                     f'{percent(center["success_at_m"][threshold])} | {percent(baseline["success_at_m"][threshold])} |')
    lines += ['', f'All 112 queries remain in every primary denominator. Feature 4 failures: **{gal["failure_count"]}/112** '
              f'({percent(gal["failure_rate"])}). Failures have error infinity; they are not dropped from means/percentiles.', '',
        '## Gallery retrieval', '', '| Metric | Feature 4 | DenseUAV |', '|---|---:|---:|']
    for k in (1, 5):
        lines.append(f'| Nearest-gallery identity Recall@{k} | {percent(nearest[f"recall_at_{k}"])} | target definition unverified |')
    for threshold in ('10', '20', '50'):
        for k in (1, 5):
            key = f'verified_spatial_recall_at_{k}'
            dense = percent(baseline[key][threshold]) if key in baseline else 'not independently found'
            lines.append(f'| Spatial Recall@{k}, {threshold}m | {percent(metrics[f"spatial_recall_at_{k}"][threshold])} | {dense} |')
    lines += ['', 'DenseUAV supplied unqualified recall values are retained as provenance only: '
        f'R@1={percent(baseline["reported_unqualified_recall_at_1"])}, '
        f'R@5={percent(baseline["reported_unqualified_recall_at_5"])}. '
        'Geographic threshold recall values above are extracted from the saved V2 notebook output.', '',
        '## Outcomes and finite-only diagnostics', '',
        f'Prediction status counts: `{json.dumps(metrics["primary_status_counts"], sort_keys=True)}`.', '',
        'Conditional finite-only errors below exclude failed predictions and are additional diagnostics, not replacement primary metrics.', '',
        '| Output | Finite predictions | Mean (m) | Median (m) | P90 (m) | Max (m) |', '|---|---:|---:|---:|---:|---:|']
    for label, item in [('Gallery centers', gal), ('Image centers', center)]:
        finite = item['conditional_on_finite_predictions']
        lines.append(f'| {label} | {finite["count"]} | '+ ' | '.join(number(finite.get(k, 'N/A')) for k in ('mean_m', 'median_m', 'p90_m', 'max_m'))+' |')
    lines += ['', '## Per-sector results', '',
        '| Sector | Queries | Failures | Gallery median (m) | Image-center median (m) | Gallery Success@20m | Image-center Success@20m |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for name, group in metrics['groups']['map_sector'].items():
        g, c = group['gallery_centers'], group['predicted_image_centers']
        lines.append(f'| {name} | {group["query_count"]} | {g["failure_count"]} | {number(g["median_top1_error_m"])} | '
                     f'{number(c["median_top1_error_m"])} | {percent(g["success_at_m"]["20"])} | {percent(c["success_at_m"]["20"])} |')
    summary = json.loads((prediction_run/'inference_summary.json').read_text(encoding='utf-8'))
    lines += ['', '## Runtime and reproducibility', '',
        f'Inference function time: {summary["seconds"]:.3f}s with {config["workers"]} CPU workers, including preprocessing, '
        'query extraction, matching, artifacts and integrity checks, excluding scoring and Python import startup.',
        f'Largest worker peak working set: {summary["max_worker_peak_rss_bytes"]/2**20:.2f} MiB; '
        f'parent peak: {summary["parent_peak_rss_bytes"]/2**20:.2f} MiB. These are per-process peaks, not an aggregate system measurement.', '',
        'The prediction run contains the fixed policy, sanitized inference inputs, Python/package versions, source snapshots, '
        'per-query preprocessing/features/predictions, progress log, primary CSV exports, complete diagnostic gallery ranks and '
        'a checksummed prediction manifest written before target positions were loaded for scoring. '
        'This evaluation folder contains shared-protocol scores, per-query errors, baseline evidence and artifact hashes.', '',
        '## Limitations', '',
        '- Calibration remains assumed. Results are exploratory metadata-assisted Feature 4 versus RGB DenseUAV; '
        'they do not isolate algorithm quality under identical sensor-side information.',
        '- Query camera GPS approximates the optical ground-footprint center. No surveyed ground control or independent '
        'cross-date registration accuracy is established; map fit residuals are not independent accuracy bounds.',
        '- The numerical GVD backend is not certified complete. Otsu segmentation, watershed, convex hulls and candidate '
        'clustering can change across dates and crops. Same-image success does not establish independent-flight accuracy.',
        '- The saved reference retains 1,153 clipped-support descriptors and 15 finite zero vectors. '
        'No new descriptor normalization, zero-vector filter, geographic deduplication or acceptance threshold is applied.',
        '- Gallery candidates are more numerous than DenseUAV image embeddings. Minimum-distance gallery aggregation '
        'and image-center estimation are declared adapters. Distinct gallery ranks are not independent geographic hypotheses.',
        '- The 20m gallery grid imposes a quantization floor on gallery-center outputs; it does not impose that floor on continuous estimates.',
        '- DenseUAV checkpoint/code hashes and the unqualified recall target definition are not fully established by local artifacts. '
        'Baseline numbers are reused as provided, without retraining, modifying results, or fitting Feature 4 to them.', '',
        '![All-query error CDF](error_cdf.png)', '']
    with (folder/'comparison_report.md').open('x', encoding='utf-8', newline='\n') as stream:
        stream.write('\n'.join(lines))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    with (folder/'per_query.csv').open(newline='', encoding='utf-8') as stream:
        records = list(csv.DictReader(stream))
    fig, ax = plt.subplots(figsize=(8, 5), constrained_layout=True)
    upper = 50.
    for key, label in [('gallery_center_error_m', 'Rank-1 gallery center'),
                       ('predicted_image_center_error_m', 'Estimated query image center')]:
        errors = np.array([float(r[key]) for r in records])
        finite = np.sort(errors[np.isfinite(errors)])
        if len(finite):
            upper = max(upper, float(finite.max()))
            ax.step(np.r_[0, finite], np.r_[0, np.arange(1, len(finite)+1)/len(records)], where='post', label=label)
    for threshold in (10, 20, 50):
        ax.axvline(threshold, color='gray', linewidth=.6, linestyle=':')
    ax.set(xlim=(0, upper*1.03), ylim=(0, 1.02), xlabel='Horizontal error to provisional camera GPS (m)',
           ylabel='Fraction of all 112 queries', title='Exploratory Feature 4: failed queries remain outside finite-error CDF')
    ax.grid(alpha=.25)
    ax.legend()
    fig.savefig(folder/'error_cdf.png', dpi=160)
    plt.close(fig)
