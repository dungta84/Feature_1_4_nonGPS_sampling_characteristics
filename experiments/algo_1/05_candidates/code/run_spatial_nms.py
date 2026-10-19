"""Benchmark experimental Spatial NMS against unchanged CC + medoid selection.

Run as a module from the repository root. Only new Phase 05 output is written.
"""
from experiments.algo_1.common import new_run_path, canonical_path
from importlib import import_module
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

cluster_candidates = import_module('experiments.algo_1.05_candidates.code.filter_candidates').cluster_candidates
revalidate = import_module('experiments.algo_1.05_candidates.code.filter_candidates').revalidate
write_csv = import_module('experiments.algo_1.05_candidates.code.filter_candidates').write_csv
spatial_nms = import_module('experiments.algo_1.05_candidates.code.spatial_nms').spatial_nms
from experiments.trials.overlap_resolution.common import load_geometries
from gvd_uav.image_io import load_rgb

ROOT = Path(__file__).resolve().parents[4]
DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / 'configs/spatial_nms.json'


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def snapshot(paths):
    """Hash input files and whole historical run trees without changing them."""
    files = set()
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(path)
        files.update((p for p in path.rglob('*') if p.is_file()) if path.is_dir() else [path])
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(files)}


def load_inputs(cfg, config_path):
    source, baseline = ROOT / cfg['source_run'], ROOT / cfg['baseline_run']
    required = [source / p for p in ('metrics/candidates.json', 'geometry/handoff.geojson', 'metrics/summary.json')]
    required += [baseline / 'metrics/summary.json', config_path]
    for p in required:
        if not p.is_file():
            raise FileNotFoundError(p)
    summary = json.loads(required[2].read_text(encoding='utf-8'))
    old_summary = json.loads(required[3].read_text(encoding='utf-8'))
    image = ROOT / summary['config']['image']
    protected = [source, baseline, image, config_path]
    hashes = snapshot(protected)
    if hashes[image.relative_to(ROOT).as_posix()] != summary['image_sha256']:
        raise ValueError('RGB hash differs from source provenance')
    saved_hashes = {canonical_path(ROOT/k).relative_to(ROOT).as_posix(): v
                    for k, v in old_summary['input_sha256'].items()}
    for p in required[:3] + [image]:
        key = p.relative_to(ROOT).as_posix()
        if hashes[key] != saved_hashes.get(key, saved_hashes.get(key.replace('/runs/trials/', '/runs/'))):
            raise ValueError(f'Source input differs from CC experiment: {key}')
    rgb = load_rgb(str(image))
    gsd = float(summary['config']['gsd_m_per_px'])
    if not np.isfinite(gsd) or gsd <= 0 or gsd != old_summary['gsd_m_per_px']:
        raise ValueError('Invalid or inconsistent GSD')
    h, w = rgb.shape[:2]
    extent = (0, w * gsd, 0, h * gsd)
    geometries = load_geometries(required[1])
    raw = json.loads(required[0].read_text(encoding='utf-8'))
    if len(raw) != 173:
        raise ValueError('This benchmark requires the specified 173 source candidates')
    if cfg['tie_tolerance_px'] != old_summary['config']['tie_tolerance_px']:
        raise ValueError('Geometry tolerance must match the historical baseline')
    checked = revalidate(raw, geometries, extent, cfg['tie_tolerance_px'] * gsd)
    valid = [r for r in checked if r['valid']]
    if len(valid) != old_summary['revalidated_count']:
        raise ValueError('Valid input count differs from CC experiment')
    return rgb, raw, checked, valid, gsd, geometries, extent, hashes, protected


def benchmark(function, warmups, repetitions):
    for _ in range(warmups):
        function()
    samples = []
    for _ in range(repetitions):
        start = time.perf_counter_ns()
        function()
        samples.append((time.perf_counter_ns() - start) / 1e6)
    return dict(runtime_median_ms=float(np.median(samples)), runtime_min_ms=min(samples),
                runtime_p95_ms=float(np.percentile(samples, 95)), samples_ms=samples)


def spatial_metrics(retained, valid, gsd, shape, grid_shape):
    """Descriptive spatial proxies only, using O(N) distance vectors."""
    xy = np.array([[r['x_m'], r['y_m']] for r in retained], dtype=float).reshape(-1, 2) / gsd
    nearest = []
    for i, point in enumerate(xy):
        distances = np.hypot(xy[:, 0] - point[0], xy[:, 1] - point[1])
        distances[i] = np.inf
        if len(xy) > 1:
            nearest.append(float(distances.min()))
    raw_distances = [float(np.hypot(xy[:, 0] - r['x_m']/gsd, xy[:, 1] - r['y_m']/gsd).min())
                     for r in valid] if len(xy) else []
    h, w = shape
    gy, gx = grid_shape
    def occupied(records):
        return sorted({(min(gy-1, max(0, int(r['y_m']/gsd/h*gy))),
                        min(gx-1, max(0, int(r['x_m']/gsd/w*gx)))) for r in records})
    cells, raw_cells = occupied(retained), occupied(valid)
    metrics = dict(min_pairwise_distance_px=min(nearest) if nearest else None,
                   mean_nearest_neighbor_distance_px=float(np.mean(nearest)) if nearest else None,
                   occupied_grid_cells=len(cells), grid_cell_count=gy*gx,
                   raw_occupied_grid_cells=len(raw_cells), grid_shape=list(grid_shape),
                   coverage_of_raw_grid_percent=100*len(cells)/len(raw_cells) if raw_cells else None,
                   raw_to_retained_mean_px=float(np.mean(raw_distances)) if raw_distances else None,
                   raw_to_retained_p95_px=float(np.percentile(raw_distances, 95)) if raw_distances else None,
                   raw_to_retained_max_px=max(raw_distances) if raw_distances else None)
    return metrics, cells


def validate_nms(valid, retained, assignments, threshold, gsd):
    source = {r['index']: r for r in valid}
    kept = {r['index']: r for r in retained}
    if len(kept) != len(retained) or len(assignments) != len(valid) or {r['index'] for r in assignments} != set(source):
        raise AssertionError('Missing/duplicate assignment or retained ID')
    for record in retained:
        if record != source[record['index']]:
            raise AssertionError('Retained candidate metadata changed')
    for i, a in enumerate(retained):
        for b in retained[i+1:]:
            distance = np.hypot(a['x_m']/gsd - b['x_m']/gsd, a['y_m']/gsd - b['y_m']/gsd)
            if distance < threshold:
                raise AssertionError('Retained NMS pair violates strict separation')
    for a in assignments:
        original = source[a['index']]
        if any(a[k] != original[k] for k in original):
            raise AssertionError('Input coordinates/metadata changed')
        if a['retained']:
            if a['index'] not in kept or a['suppressed_by_index'] is not None:
                raise AssertionError('Incorrect retained assignment')
        else:
            if a['index'] in kept or a['suppressed_by_index'] not in kept:
                raise AssertionError('Suppression owner is not retained')
            b = kept[a['suppressed_by_index']]
            distance = float(np.hypot(a['x_m']/gsd - b['x_m']/gsd, a['y_m']/gsd - b['y_m']/gsd))
            if distance >= threshold or not np.isclose(distance, a['suppression_distance_px'], rtol=0, atol=1e-9):
                raise AssertionError('Incorrect suppression distance')


def draw(ax, rgb, valid, assignments, gsd, title):
    h, w = rgb.shape[:2]
    ax.imshow(rgb, extent=(0, w, 0, h), origin='upper')
    raw = np.array([[r['x_m'], r['y_m']] for r in valid]) / gsd
    ax.scatter(*raw.T, s=13, color='#aaaaaa', label='All validated raw candidates', zorder=2)
    removed = [r for r in assignments if not r['retained']]
    kept = [r for r in assignments if r['retained']]
    if removed:
        points = np.array([[r['x_m'], r['y_m']] for r in removed]) / gsd
        ax.scatter(*points.T, s=19, color='#ff4444', marker='x', linewidths=.9, label='Suppressed / removed', zorder=3)
    if kept:
        points = np.array([[r['x_m'], r['y_m']] for r in kept]) / gsd
        ax.scatter(*points.T, s=47, color='#16c768', edgecolors='white', linewidths=.9, label='Retained original candidates', zorder=4)
    ax.set(xlim=(0, w), ylim=(0, h), aspect='equal', xlabel='x (px, right)', ylabel='y (px, up)', title=title)


def geojson(records):
    return dict(type='FeatureCollection', features=[dict(type='Feature', properties=r,
                geometry=dict(type='Point', coordinates=[r['x_m'], r['y_m']])) for r in records])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args(argv)
    cfg = json.loads(args.config.read_text(encoding='utf-8'))
    thresholds = cfg['thresholds_px']
    if (not thresholds or len(set(thresholds)) != len(thresholds)
            or any(not np.isfinite(t) or t <= 0 for t in thresholds)
            or cfg['primary_threshold_px'] not in thresholds):
        raise ValueError('Invalid threshold configuration')
    if cfg['benchmark_warmups'] < 0 or cfg['benchmark_repetitions'] < 1:
        raise ValueError('Invalid benchmark repetition count')
    if len(cfg['coverage_grid_shape']) != 2 or any(not isinstance(v, int) or v <= 0 for v in cfg['coverage_grid_shape']):
        raise ValueError('Invalid coverage grid')
    rgb, raw, checked, valid, gsd, geoms, extent, hashes, protected = load_inputs(cfg, args.config.resolve())
    run = new_run_path(ROOT / 'experiments/algo_1/testing/05_candidates/runs/trials', 'run_spatial_nms')
    run.mkdir(parents=True, exist_ok=False)
    for name in ('figures', 'geometry', 'metrics', 'logs'):
        (run / name).mkdir()
    print(run, flush=True)
    write_json(run / 'logs/command.json', dict(interpreter=sys.executable, argv=sys.argv, cwd=str(Path.cwd()),
               python=platform.python_version(), platform=platform.platform(), config=cfg))
    write_json(run / 'metrics/revalidated_candidates.json', checked)
    rows, per_threshold = [], {}
    for threshold in thresholds:
        nms_call = lambda: spatial_nms(valid, threshold, gsd, cfg['residual_tie_tolerance_px'])
        cc_call = lambda: cluster_candidates(valid, threshold, gsd)
        nms_retained, nms_assignments = nms_call()
        clusters, cc_assignments = cc_call()
        cc_retained = [r for r in cc_assignments if r['retained']]
        validate_nms(valid, nms_retained, nms_assignments, threshold, gsd)
        for selected in (nms_retained, cc_retained):
            if not all(r['valid'] for r in revalidate(selected, geoms, extent, cfg['tie_tolerance_px'] * gsd)):
                raise AssertionError('Retained geometry validation failed')
        historical_path = ROOT / cfg['baseline_run'] / f'metrics/tau_{threshold}px.json'
        historical = json.loads(historical_path.read_text(encoding='utf-8'))
        historical_ids = {r['index'] for r in historical['candidates'] if r['retained']}
        if {r['index'] for r in cc_retained} != historical_ids or cc_assignments != historical['candidates']:
            raise AssertionError('CC rerun differs from unchanged historical baseline')
        # Alternate timing order across thresholds; time filtering only, no I/O or plotting.
        calls = [('spatial_nms', nms_call), ('cc_medoid', cc_call)]
        if thresholds.index(threshold) % 2:
            calls.reverse()
        timings = {name: benchmark(call, cfg['benchmark_warmups'], cfg['benchmark_repetitions']) for name, call in calls}
        outputs = {}
        for method, retained, assignments in [('cc_medoid', cc_retained, cc_assignments),
                                                ('spatial_nms', nms_retained, nms_assignments)]:
            space, cells = spatial_metrics(retained, valid, gsd, rgb.shape[:2], cfg['coverage_grid_shape'])
            stats = dict(method=method, threshold_px=threshold, original_count=len(raw), valid_count=len(valid),
                         retained_count=len(retained), suppressed_count=len(valid)-len(retained),
                         reduction_percent=100*(len(valid)-len(retained))/len(valid) if valid else 0,
                         **space, **{k: v for k, v in timings[method].items() if k != 'samples_ms'})
            rows.append(stats)
            outputs[method] = dict(summary=stats, assignments=assignments, occupied_cells=cells,
                                   runtime_samples_ms=timings[method]['samples_ms'])
        by_id = {r['index']: r for r in nms_assignments}
        chain_analysis = []
        for cluster in clusters:
            members = cluster['member_indices']
            kept_ids = [i for i in members if by_id[i]['retained']]
            chain_analysis.append(dict(cluster, nms_retained_indices=kept_ids,
                                       nms_retained_count=len(kept_ids)))
        payload = dict(threshold_px=threshold, methods=outputs, cc_clusters=chain_analysis,
                       validation=dict(passed=True, geometry_revalidated=True,
                           all_original_ids_accounted=True, coordinates_preserved=True,
                           separation_at_least_threshold=True, suppressed_have_retained_owner=True,
                           cc_matches_historical=True))
        per_threshold[str(threshold)] = payload
        write_json(run / f'metrics/nms_tau_{threshold}px.json', payload)
        retained_rows = [r for r in nms_assignments if r['retained']]
        write_json(run / f'geometry/nms_tau_{threshold}px.geojson', geojson(retained_rows))
        write_csv(run / f'metrics/nms_tau_{threshold}px_candidates.csv', nms_assignments,
                  ['index', 'x_m', 'y_m', 'active_region_ids', 'retained', 'priority_rank',
                   'suppressed_by_index', 'suppression_distance_px', 'tie_residual_m', 'fourth_site_margin_m'])
        fig, ax = plt.subplots(figsize=(9, 11), constrained_layout=True)
        draw(ax, rgb, valid, nms_assignments, gsd, f'Spatial NMS: tau_s={threshold} px; {len(nms_retained)}/{len(valid)} retained')
        ax.legend(loc='upper left', fontsize=8)
        fig.savefig(run / f'figures/nms_tau_{threshold}px.png', dpi=160)
        plt.close(fig)
        print(f'{threshold} px: CC={len(cc_retained)}, NMS={len(nms_retained)}; PASS', flush=True)
    fig, axes = plt.subplots(1, len(thresholds), figsize=(6*len(thresholds), 8), squeeze=False, constrained_layout=True)
    for ax, threshold in zip(axes[0], thresholds):
        result = per_threshold[str(threshold)]['methods']['spatial_nms']
        draw(ax, rgb, valid, result['assignments'], gsd,
             f'tau_s={threshold} px: {result["summary"]["retained_count"]} retained')
    fig.suptitle('Spatial NMS: same validated candidates and geometric priority at all thresholds')
    fig.savefig(run / 'figures/nms_comparison.png', dpi=160)
    plt.close(fig)
    primary = cfg['primary_threshold_px']
    main_result = per_threshold[str(primary)]
    fig, axes = plt.subplots(1, 2, figsize=(15, 10), constrained_layout=True)
    for ax, method, label in zip(axes, ('cc_medoid', 'spatial_nms'), ('CC + medoid', 'Spatial NMS')):
        result = main_result['methods'][method]
        draw(ax, rgb, valid, result['assignments'], gsd,
             f'{label}: tau_s={primary} px; {result["summary"]["retained_count"]} retained')
        ax.legend(loc='upper left', fontsize=8)
    fig.savefig(run / f'figures/cc_medoid_vs_nms_{primary}px.png', dpi=170)
    plt.close(fig)
    if snapshot(protected) != hashes:
        raise AssertionError('Source inputs or historical outputs changed')
    summary = dict(config=cfg, gsd_m_per_px=gsd, input_sha256=hashes, inputs_and_history_unchanged=True,
                   original_count=len(raw), valid_count=len(valid), rejected_count=len(checked)-len(valid),
                   results=rows, benchmark_scope='Filtering only, including priority/input checks; excludes geometry validation, metrics, plotting and I/O',
                   coverage_definition='Occupied 4x4 equal image tiles; nearest retained distance over all valid raw candidates',
                   source_residual_range_px=[min(r['tie_residual_m'] for r in valid)/gsd,
                                             max(r['tie_residual_m'] for r in valid)/gsd])
    write_json(run / 'metrics/summary.json', summary)
    write_csv(run / 'metrics/comparison.csv', rows, list(rows[0]))
    lines = ['# Phase 05: Quality-aware Spatial NMS', '',
             'Command: `'+ ' '.join([sys.executable, '-B', '-m', 'experiments.algo_1.05_candidates.code.run_spatial_nms', *sys.argv[1:]])+'`',
             '', f'{len(raw)} source candidates; {len(valid)} geometry-valid; GSD {gsd} m/px (assumed).',
             f'Geometry tolerance {cfg["tie_tolerance_px"]} px; residual priority tie tolerance {cfg["residual_tie_tolerance_px"]} px.',
             'Priority is an experimental geometric heuristic, not a manuscript-prescribed quality score.',
             'Residual tiers are anchored at their smallest residual; within a tier prefer larger fourth-site margin, then lower original ID.',
             '', '| tau_s (px) | Method | Retained | Suppressed | Reduction % | Min spacing px | Mean NN px | Median ms | Occupied tiles |',
             '|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        lines.append(f'| {r["threshold_px"]} | {r["method"]} | {r["retained_count"]} | {r["suppressed_count"]} | {r["reduction_percent"]:.2f} | {r["min_pairwise_distance_px"]:.3f} | {r["mean_nearest_neighbor_distance_px"]:.3f} | {r["runtime_median_ms"]:.3f} | {r["occupied_grid_cells"]}/{r["grid_cell_count"]} |')
    cc = main_result['methods']['cc_medoid']['summary']
    nms = main_result['methods']['spatial_nms']['summary']
    chains = [c for c in main_result['cc_clusters'] if c['nms_retained_count'] > 1]
    lines += ['', f'## Primary comparison: {primary} px', '',
              '| Metric | CC + medoid | Spatial NMS |', '|---|---|---|',
              f'| Input / valid | {len(raw)} / {len(valid)} | {len(raw)} / {len(valid)} |']
    for label, key in [('Retained', 'retained_count'), ('Minimum spacing (px)', 'min_pairwise_distance_px'),
                       ('Mean nearest-neighbor distance (px)', 'mean_nearest_neighbor_distance_px'),
                       ('Runtime median (ms)', 'runtime_median_ms'), ('Occupied image tiles', 'occupied_grid_cells'),
                       ('Raw-to-retained mean distance (px)', 'raw_to_retained_mean_px'),
                       ('Raw-to-retained P95 distance (px)', 'raw_to_retained_p95_px'),
                       ('Raw-to-retained maximum distance (px)', 'raw_to_retained_max_px')]:
        lines.append(f'| {label} | {cc[key]:.6g} | {nms[key]:.6g} |')
    lines += ['', f'{len(chains)} CC clusters contain multiple NMS-retained points. These components span the spatial threshold through chains.',
              'NMS only suppresses direct neighbors of retained points; it does not suppress a full connected component.',
              '', '| CC cluster | Members | Diameter px | CC medoid ID | NMS retained original IDs |',
              '|---|---|---|---|---|']
    for c in chains:
        lines.append(f'| {c["cluster_id"]} | {c["size"]} | {c["diameter_px"]:.3f} | {c["representative_index"]} | {c["nms_retained_indices"]} |')
    lines += ['', '## Evidence and limitations', '',
              'All source candidates, geometry, RGB and historical CC outputs were SHA-256 checked before/after; unchanged.',
              'CC reruns reproduce every historical assignment, not only counts. Every NMS output has passed geometry, separation, identity and suppression-owner checks.',
              f'Timing: {cfg["benchmark_warmups"]} warmups and {cfg["benchmark_repetitions"]} repetitions per method/threshold; median reported, individual samples and P95 in JSON.',
              summary['benchmark_scope']+'. Timings are machine-specific microbenchmarks, not end-to-end pipeline times.',
              f'Observed residual range in pixels: {summary["source_residual_range_px"]}. Residuals within one anchored tier are treated as equally preferred.',
              'Coverage uses coarse equal image tiles and raw-to-retained distances, not localization accuracy.',
              'Greedy priority is heuristic and is not an optimal packing or a descriptor score. It can select different representatives than medoids.',
              'NMS filtering uses O(N^2) worst-case time and O(N) working memory; the unchanged CC baseline allocates a dense distance matrix.',
              'Source segmentation has the previously documented 1158 canopy pixels without labels; this experiment does not repair segmentation.',
              'No Phase 06 descriptors, W_geom, W_app, S, matching or ground-truth localization are computed.',
              '', f'![Primary comparison](figures/cc_medoid_vs_nms_{primary}px.png)',
              '', '![All thresholds](figures/nms_comparison.png)']
    (run / 'summary.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    print('All thresholds validated; source and historical output hashes unchanged.', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
