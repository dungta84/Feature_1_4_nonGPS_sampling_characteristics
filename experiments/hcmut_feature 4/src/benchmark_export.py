"""Aggregate M3 evaluation runs for the tau_s reference-filter ablation study.

Reads:
  - m3_evaluation per_query.csv, metrics.json (one per tau_s value)
  - m3_benchmark per_query/<id>/matches.csv (for top-5 accuracy)
  - reference_candidate_filter metrics/summary.json
  - m2_reference_db summary.json

Writes benchmark_results/run_<id>/:
  per_query.csv, summary.csv, tau_ablation.csv, config.json, report.md, figures/
"""
from __future__ import annotations

import csv
import json
import math
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np

from .common import PROJECT, REPOSITORY, contained, read_json, sha, write_csv, write_json
from .reference_filter_paths import resolve_filter_path

BENCHMARK_OUTPUTS = PROJECT / 'outputs/benchmark_results'
SUCCESS_THRESHOLDS_M = [10, 20, 50]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fresh():
    folder = contained(BENCHMARK_OUTPUTS / ('run_' + uuid4().hex[:10]))
    folder.mkdir(parents=True, exist_ok=False)
    (folder / 'figures').mkdir()
    return folder


def _rows(path):
    with Path(path).open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def _git_commit():
    try:
        out = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=str(REPOSITORY),
                                      stderr=subprocess.DEVNULL).decode().strip()
        dirty = subprocess.run(['git', 'diff', '--quiet'], cwd=str(REPOSITORY)).returncode != 0
        return out + ('-dirty' if dirty else '')
    except Exception:
        return 'unavailable'


def _hardware():
    info = dict(cpu_count=os.cpu_count(), platform=__import__('sys').platform)
    try:
        import psutil
        info['ram_gb'] = round(psutil.virtual_memory().total / 1e9, 1)
    except Exception:
        pass
    return info


def _top5_success(benchmark_run: Path, query_id: str, gt_e: float, gt_n: float, threshold_m: float) -> bool:
    """Check if any of the top-5 matches is within threshold_m of GT."""
    matches_path = benchmark_run / 'per_query' / query_id / 'matches.csv'
    if not matches_path.exists():
        return False
    for row in _rows(matches_path):
        try:
            rank = int(row.get('rank', 99))
        except (ValueError, TypeError):
            continue
        if rank > 5:
            continue
        utm_raw = row.get('matched_reference_vertex_utm', '') or ''
        utm_raw = utm_raw.strip('[]').strip()
        if not utm_raw:
            continue
        try:
            parts = [float(x.strip()) for x in utm_raw.split(',')]
            e, n = parts[0], parts[1]
        except (ValueError, IndexError):
            continue
        dist = math.hypot(e - gt_e, n - gt_n)
        if dist <= threshold_m:
            return True
    return False


# ---------------------------------------------------------------------------
# Main export function
# ---------------------------------------------------------------------------

def export(runs: list[dict], *, dataset_root=None) -> Path:
    """
    runs: list of dicts, each with keys:
      tau_s_px        - int or float
      evaluation_run  - Path to m3_evaluation run
      benchmark_run   - Path to m3_benchmark run (for top-5)
      filter_run      - Path to reference_candidate_filter run (None for tau_s=0)
      m2_db_run       - Path to m2_reference_db run
    """
    folder = _fresh()
    started = datetime.now(timezone.utc).isoformat()

    all_per_query = []
    summary_rows = []

    for entry in sorted(runs, key=lambda x: x['tau_s_px']):
        tau = entry['tau_s_px']
        eval_run = contained(Path(entry['evaluation_run']))
        bench_run = contained(Path(entry['benchmark_run']))
        m2_db = contained(Path(entry['m2_db_run']))
        filter_run = resolve_filter_path(entry['filter_run']) if entry.get('filter_run') else None

        # Load evaluation per_query.csv
        pq_rows = _rows(eval_run / 'per_query.csv')
        metrics = read_json(eval_run / 'metrics.json')
        m2_summary = read_json(m2_db / 'summary.json')

        # Candidate counts
        candidates_before = m2_summary.get('m1_vertex_count', 4408)
        if filter_run and filter_run.exists():
            filter_summary = read_json(filter_run / 'metrics/summary.json')
            candidates_after = filter_summary['retained_count']
        else:
            candidates_after = candidates_before  # no filtering

        ref_descriptor_count = m2_summary['descriptor_count']
        m2_db_size_mb = sum(
            p.stat().st_size for p in m2_db.rglob('*') if p.is_file()
        ) / 1e6

        for row in pq_rows:
            query_id = row['query_id']
            # per_query benchmark directory uses the image-based key, not the GT query_id
            bench_key = row.get('inference_query_key', query_id)
            gt_e = float(row['gt_easting_m'])
            gt_n = float(row['gt_northing_m'])
            error = float(row['proxy_error_m'])
            failure = not math.isfinite(error)

            top5 = {}
            for t in SUCCESS_THRESHOLDS_M:
                top5[t] = _top5_success(bench_run, bench_key, gt_e, gt_n, float(t))

            all_per_query.append(dict(
                tau_s_px=tau,
                query_id=query_id,
                split=row.get('split', ''),
                map_sector=row.get('map_sector', ''),
                candidates_before_filter=candidates_before,
                candidates_after_filter=candidates_after,
                reference_descriptor_count=ref_descriptor_count,
                matching_status=row.get('matching_status', ''),
                failure_reason=row.get('reason', '') if failure else '',
                predicted_easting_m=row.get('predicted_candidate_easting_m', ''),
                predicted_northing_m=row.get('predicted_candidate_northing_m', ''),
                gt_easting_m=gt_e,
                gt_northing_m=gt_n,
                proxy_error_m=error,
                top1_success_at_10m=int(math.isfinite(error) and error <= 10),
                top1_success_at_20m=int(math.isfinite(error) and error <= 20),
                top1_success_at_50m=int(math.isfinite(error) and error <= 50),
                top5_success_at_10m=int(top5[10]),
                top5_success_at_20m=int(top5[20]),
                top5_success_at_50m=int(top5[50]),
                inference_seconds=row.get('inference_seconds', ''),
                timing_source=row.get('timing_source', ''),
                m2_db_size_mb=round(m2_db_size_mb, 2),
            ))

        # Aggregate summary for this tau_s
        rm = metrics.get('requested_metrics', {})
        proxy = metrics.get('proxy_error', {})
        finite = proxy.get('prediction_count', 0)
        failures = proxy.get('failure_count', 0)
        n_total = finite + failures

        top5_at = {t: sum(1 for r in all_per_query
                          if r['tau_s_px'] == tau and r[f'top5_success_at_{t}m'])
                   for t in SUCCESS_THRESHOLDS_M}

        rt = metrics.get('runtime', {})
        summary_rows.append(dict(
            tau_s_px=tau,
            tau_s_m=tau * 0.2,
            candidates_before_filter=candidates_before,
            candidates_after_filter=candidates_after,
            reference_descriptor_count=ref_descriptor_count,
            m2_db_size_mb=round(m2_db_size_mb, 2),
            valid_predictions=finite,
            failures=failures,
            failure_rate_pct=round(100 * failures / n_total, 3) if n_total else 0,
            top1_success_at_10m_pct=round(100 * rm.get('success_at_10m', 0), 3),
            top1_success_at_20m_pct=round(100 * rm.get('success_at_20m', 0), 3),
            top1_success_at_50m_pct=round(100 * rm.get('success_at_50m', 0), 3),
            top5_success_at_10m_pct=round(100 * top5_at[10] / n_total, 3) if n_total else 0,
            top5_success_at_20m_pct=round(100 * top5_at[20] / n_total, 3) if n_total else 0,
            top5_success_at_50m_pct=round(100 * top5_at[50] / n_total, 3) if n_total else 0,
            mean_error_m=rm.get('mean_error_m', ''),
            median_error_m=rm.get('median_error_m', ''),
            p90_error_m=rm.get('p90_error_m', ''),
            mean_inference_s=round(rt.get('mean_original_inference_seconds', 0), 3),
            median_inference_s=round(rt.get('median_original_inference_seconds', 0), 3),
            p90_inference_s=round(rt.get('p90_original_inference_seconds', 0), 3),
            batch_wall_s=round(rt.get('batch_wall_seconds', 0), 1),
            m2_build_elapsed_s=round(m2_summary.get('elapsed_seconds', 0), 1),
            evaluation_run=str(eval_run.name),
            benchmark_run=str(bench_run.name),
        ))

    # Write per_query.csv
    pq_fields = [
        'tau_s_px', 'query_id', 'split', 'map_sector',
        'candidates_before_filter', 'candidates_after_filter', 'reference_descriptor_count',
        'm2_db_size_mb', 'matching_status', 'failure_reason',
        'predicted_easting_m', 'predicted_northing_m', 'gt_easting_m', 'gt_northing_m',
        'proxy_error_m',
        'top1_success_at_10m', 'top1_success_at_20m', 'top1_success_at_50m',
        'top5_success_at_10m', 'top5_success_at_20m', 'top5_success_at_50m',
        'inference_seconds', 'timing_source',
    ]
    write_csv(folder / 'per_query.csv', all_per_query, pq_fields)

    # Write summary.csv
    summary_fields = [
        'tau_s_px', 'tau_s_m', 'candidates_before_filter', 'candidates_after_filter',
        'reference_descriptor_count', 'm2_db_size_mb',
        'valid_predictions', 'failures', 'failure_rate_pct',
        'top1_success_at_10m_pct', 'top1_success_at_20m_pct', 'top1_success_at_50m_pct',
        'top5_success_at_10m_pct', 'top5_success_at_20m_pct', 'top5_success_at_50m_pct',
        'mean_error_m', 'median_error_m', 'p90_error_m',
        'mean_inference_s', 'median_inference_s', 'p90_inference_s',
        'batch_wall_s', 'm2_build_elapsed_s',
        'evaluation_run', 'benchmark_run',
    ]
    write_csv(folder / 'summary.csv', summary_rows, summary_fields)

    # Alias tau_ablation.csv = summary.csv (same data, different name for the task spec)
    ablation_fields = [
        'tau_s_px', 'tau_s_m', 'candidates_after_filter', 'reference_descriptor_count',
        'top1_success_at_10m_pct', 'top1_success_at_20m_pct', 'top1_success_at_50m_pct',
        'top5_success_at_50m_pct', 'failure_rate_pct', 'mean_error_m', 'median_error_m',
        'p90_error_m', 'mean_inference_s',
    ]
    write_csv(folder / 'tau_ablation.csv', summary_rows, ablation_fields)

    # Write config.json
    cfg_obj = dict(
        schema='hcmut_benchmark_ablation_v1',
        started_utc=started,
        git_commit=_git_commit(),
        hardware=_hardware(),
        success_tolerances_m=SUCCESS_THRESHOLDS_M,
        failure_policy='no candidates, processing exceptions or exact-minimum ambiguity → error=inf; included in all denominators',
        top1_definition='Top-1 matched candidate within success tolerance',
        top5_definition='Any of the top-5 ranked reference candidates within success tolerance (by UTM distance to provisional query GT)',
        ground_truth_note='Provisional camera GPS; no independent registration. Errors are proxy candidate-to-GT distances.',
        query_geometry='Unknown (GSD/heading not inferred); query_tau_s_px=80 throughout all runs.',
        stage='After M1 GVD → reference_candidate_filter (tau_s ablation) → M2 descriptor DB → M3 localization',
        lebesgue_baseline='Not implemented; deferred.',
        runs=[dict(tau_s_px=r['tau_s_px'], evaluation_run=r['evaluation_run'],
                   benchmark_run=r['benchmark_run']) for r in summary_rows],
    )
    write_json(folder / 'config.json', cfg_obj)

    # Figures
    _render_figures(folder, all_per_query, summary_rows)

    # report.md
    _render_report(folder, summary_rows, cfg_obj)

    write_json(folder / 'manifest.json', dict(complete=True, started_utc=started,
        artifacts={p.relative_to(folder).as_posix(): sha(p)
                   for p in sorted(folder.rglob('*')) if p.is_file() and p.name != 'manifest.json'}))
    print('BENCHMARK_RESULTS', folder, flush=True)
    return folder


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------

def _render_figures(folder, all_per_query, summary_rows):
    try:
        from matplotlib import pyplot as plt
        colors = ['#3274a1', '#e05c5c', '#5cb35c', '#b35cb3']
        tau_vals = sorted({r['tau_s_px'] for r in summary_rows})

        # CDF of proxy errors per tau_s
        fig, ax = plt.subplots(figsize=(9, 5), constrained_layout=True)
        for i, tau in enumerate(tau_vals):
            errs = [r['proxy_error_m'] for r in all_per_query
                    if r['tau_s_px'] == tau and math.isfinite(r['proxy_error_m'])]
            if errs:
                sorted_errs = np.sort(errs)
                n_total = sum(1 for r in all_per_query if r['tau_s_px'] == tau)
                cdf = np.arange(1, len(sorted_errs) + 1) / n_total
                ax.step(sorted_errs, cdf, where='post', color=colors[i % len(colors)],
                        label=f'tau_s={tau:g}px ({len(errs)}/{n_total} finite)')
        for t in SUCCESS_THRESHOLDS_M:
            ax.axvline(t, color='gray', lw=0.6, alpha=0.5, ls='--')
        ax.set(xlabel='Proxy error (m)', ylabel='Fraction of all 112 queries',
               title='Failure-inclusive empirical success CDF — tau_s ablation',
               ylim=(0, 1.02))
        ax.legend(fontsize=9)
        fig.savefig(folder / 'figures/error_cdf.png', dpi=160)
        plt.close(fig)

        # Runtime bar chart
        fig, ax = plt.subplots(figsize=(7, 4), constrained_layout=True)
        taus = [r['tau_s_px'] for r in summary_rows]
        means = [r['mean_inference_s'] for r in summary_rows]
        bars = ax.bar([str(t) for t in taus], means, color=colors[:len(taus)])
        ax.bar_label(bars, fmt='%.1f s', padding=2, fontsize=9)
        ax.set(xlabel='tau_s (px)', ylabel='Mean per-query inference time (s)',
               title='Runtime vs spatial filter threshold')
        fig.savefig(folder / 'figures/runtime_comparison.png', dpi=160)
        plt.close(fig)
    except Exception as exc:
        print(f'WARNING: figure rendering failed: {exc}', flush=True)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def _render_report(folder, summary_rows, cfg):
    lines = [
        '# HCMUT Feature 4 — tau_s Reference Filter Ablation Benchmark', '',
        f'Generated: {cfg["started_utc"]}. Git: `{cfg["git_commit"]}`.',
        '',
        '## Methodology', '',
        '**Pipeline:** M1 full-reference GVD (4,408 interior order-three vertices) → spatial CC-medoid filter at tau_s px → M2 reference descriptor DB → M3 localization (112 queries).',
        '',
        '**tau_s ablation:** The spatial filter clusters M1 reference candidates using connected-components at strict-distance threshold tau_s. Medoids are kept; this selects sparser but spatially distributed reference positions. tau_s=0 means no filtering (4,408 candidates).',
        '',
        '**Localization metric:** Proxy error = Euclidean distance (m) from predicted top-1 reference candidate to provisional camera GPS ground truth. No corrected query-center estimate.',
        '',
        '**Failure policy:** Queries with no candidates, processing exceptions, or exact-tie ambiguity count as failures (error = infinity) and are included in all denominators.',
        '',
        '**Success tolerance:** Discrete thresholds at 10, 20, 50 m. Top-1: error of the rank-1 match. Top-5: whether any of the top-5 ranked candidates falls within the threshold.',
        '',
        '## Results', '',
        '| tau_s (px) | tau_s (m) | Candidates | Descriptors | Success@10m | Success@20m | Success@50m | Failure% | Median error (m) | Mean infer. (s) |',
        '|---|---|---|---|---|---|---|---|---|---|',
    ]
    for r in summary_rows:
        lines.append(
            f'| {r["tau_s_px"]:g} | {r["tau_s_m"]:g} | {r["candidates_after_filter"]} | {r["reference_descriptor_count"]} | '
            f'{r["top1_success_at_10m_pct"]:.2f}% | {r["top1_success_at_20m_pct"]:.2f}% | {r["top1_success_at_50m_pct"]:.2f}% | '
            f'{r["failure_rate_pct"]:.2f}% | {r["median_error_m"]} | {r["mean_inference_s"]:.1f} |'
        )
    lines += [
        '',
        '## Top-5 accuracy', '',
        '| tau_s (px) | Top-5@10m | Top-5@20m | Top-5@50m |',
        '|---|---|---|---|',
    ]
    for r in summary_rows:
        lines.append(
            f'| {r["tau_s_px"]:g} | {r["top5_success_at_10m_pct"]:.2f}% | '
            f'{r["top5_success_at_20m_pct"]:.2f}% | {r["top5_success_at_50m_pct"]:.2f}% |'
        )
    lines += [
        '',
        '## Limitations', '',
        '- **Ground truth is provisional camera GPS** (no independent registration). Proxy errors measure candidate-to-provisional-GPS distance, not true geometric accuracy.',
        '- **Query geometry is unknown.** GSD and heading are not inferred. The "equal pixel radius" descriptor comparison does not guarantee equal physical support between query and reference.',
        '- **Top-5 uses reference candidate ranking**, not a separate gallery retrieval pipeline.',
        '- **Per-stage runtime breakdown is unavailable** in the current M3 pipeline; only total per-query elapsed time is recorded.',
        '- **3 development queries were pre-inspected** (during code validation); 109 queries are the remainder. The study is exploratory, not fresh held-out confirmation.',
        '- **Connected-component chaining**: at tau_s=40px a very large component emerges (505 candidates → ~? descriptors), which may explain accuracy changes.',
        '- The Lebesgue Integral baseline comparison is deferred and not implemented.',
        '',
        '## Files', '',
        '| File | Description |',
        '|---|---|',
        '| `per_query.csv` | 4×112=448 rows; one per (tau_s, query); top-1 and top-5 success flags |',
        '| `summary.csv` | Aggregate metrics per tau_s value |',
        '| `tau_ablation.csv` | Compact comparison table |',
        '| `config.json` | Protocol, dataset info, git commit, hardware |',
        '| `figures/error_cdf.png` | Failure-inclusive CDF per tau_s |',
        '| `figures/runtime_comparison.png` | Mean runtime bar chart |',
        '',
    ]
    (folder / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
