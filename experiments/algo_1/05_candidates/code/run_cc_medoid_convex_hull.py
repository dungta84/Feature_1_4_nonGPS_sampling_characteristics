"""CC + original medoid on existing raw convex-hull candidates without EDT.

No candidate regeneration, NMS, geometry edits or production changes.
Run as a module from the repository root.
"""
from experiments.algo_1.common import new_run_path
from importlib import import_module
import argparse
from experiments.algo_1.common import resolve_history, long_path, canonical_path
import json
import os
from pathlib import Path
import sys
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
import numpy as np
from PIL import Image

cluster_candidates = import_module('experiments.algo_1.05_candidates.code.filter_candidates').cluster_candidates
revalidate = import_module('experiments.algo_1.05_candidates.code.filter_candidates').revalidate
write_csv = import_module('experiments.algo_1.05_candidates.code.filter_candidates').write_csv
snapshot = import_module('experiments.algo_1.05_candidates.code.run_hull_distance_candidates').snapshot
write_json = import_module('experiments.algo_1.05_candidates.code.run_hull_distance_candidates').write_json
geojson = import_module('experiments.algo_1.05_candidates.code.run_hull_distance_candidates').geojson
to_regions = import_module('experiments.algo_1.04_gvd.code.geometry').to_regions
from experiments.trials.overlap_resolution.common import load_geometries

ROOT = Path(__file__).resolve().parents[4]
DEFAULT_CONFIG = Path(__file__).resolve().parents[1]/'configs/cc_medoid_convex_hull.json'


def load_inputs(cfg, config_path):
    source = ROOT/cfg['source_run']
    paths = [source/p for p in ('metrics/summary.json','metrics/candidates.json','geometry/hulls_no_edt.geojson')]
    for p in paths:
        if not p.is_file():
            raise FileNotFoundError(p)
    meta = json.loads(paths[0].read_text(encoding='utf-8'))
    if meta['used_edt'] or meta['spatial_filter_applied']:
        raise ValueError('Source must be raw convex-hull candidates without EDT or spatial filtering')
    resolved = str(resolve_history(meta['source_run']))
    upstream = Path(resolved[4:] if os.name == 'nt' else resolved)
    original_meta = json.loads((upstream/'metrics/summary.json').read_text(encoding='utf-8'))
    image = ROOT/original_meta['config']['image']
    protected = [source, upstream, image, config_path]
    hashes = snapshot(protected)
    for key, digest in meta['input_sha256'].items():
        current_key = canonical_path(ROOT/key).relative_to(ROOT).as_posix()
        actual = hashes.get(current_key) or hashes.get(current_key.replace('/runs/', '/runs/trials/', 1))
        if actual != digest:
            raise ValueError(f'Source provenance hash mismatch: {key}')
    gsd = float(meta['gsd_m_per_px'])
    if not np.isfinite(gsd) or gsd <= 0 or gsd != original_meta['config']['gsd_m_per_px']:
        raise ValueError('Invalid or inconsistent source GSD')
    hulls = load_geometries(paths[2])
    original_hulls = load_geometries(upstream/'geometry/hulls.geojson')
    if hulls.keys() != original_hulls.keys() or any(not hulls[k].equals(original_hulls[k]) for k in hulls):
        raise ValueError('Hull geometry or original region IDs changed')
    rgb = np.asarray(Image.open(image).convert('RGB'))
    h,w = rgb.shape[:2]
    extent = (0,w*gsd,0,h*gsd)
    records = json.loads(paths[1].read_text(encoding='utf-8'))
    if len(records) != meta['raw_candidate_count']:
        raise ValueError('Raw count disagrees with source metadata')
    checked = revalidate(records,hulls,extent,cfg['tie_tolerance_px']*gsd)
    if len(checked) != len(records) or not all(r['valid'] for r in checked):
        raise ValueError('All source candidates must pass the hull-distance revalidation')
    return rgb,hulls,records,checked,gsd,extent,protected,hashes


def validate_selection(records, clusters, assignments, threshold, gsd):
    source = {r['index']:r for r in records}
    lookup = {r['index']:r for r in assignments}
    if len(source) != len(records) or len(lookup) != len(assignments) or set(lookup) != set(source):
        raise AssertionError('Duplicate or missing source/assignment IDs')
    members = [i for c in clusters for i in c['member_indices']]
    if len(members) != len(records) or set(members) != set(source):
        raise AssertionError('Cluster membership is not a partition of all inputs')
    kept = [r for r in assignments if r['retained']]
    if len(kept) != len(clusters):
        raise AssertionError('Exactly one retained medoid per cluster is required')
    for r in assignments:
        if any(r[k] != source[r['index']][k] for k in ('x_m','y_m','active_region_ids')):
            raise AssertionError('Candidate coordinates or original region IDs changed')
    for cluster in clusters:
        ids = cluster['member_indices']
        rep = cluster['representative_index']
        if rep not in ids or [i for i in ids if lookup[i]['retained']] != [rep]:
            raise AssertionError('Incorrect retained representative')
        xy = np.array([[source[i]['x_m'],source[i]['y_m']] for i in ids])/gsd
        scores = [sum(float(np.hypot(*(a-b))) for b in xy) for a in xy]
        if scores[ids.index(rep)] > min(scores)+1e-9:
            raise AssertionError('Representative does not minimize sum of member distances')
        for i,point in zip(ids,xy):
            row = lookup[i]
            distance = float(np.hypot(*(point-xy[ids.index(rep)])))
            if row['cluster_id'] != cluster['cluster_id'] or row['representative_index'] != rep:
                raise AssertionError('Incorrect cluster/representative assignment')
            if not np.isclose(row['distance_to_representative_px'],distance,rtol=0,atol=1e-9):
                raise AssertionError('Incorrect medoid distance')
    for i,a in enumerate(kept):
        for b in kept[i+1:]:
            if np.hypot(a['x_m']/gsd-b['x_m']/gsd,a['y_m']/gsd-b['y_m']/gsd) < threshold:
                raise AssertionError('Separate components have representatives closer than threshold')
    return kept


def benchmark(records, threshold, gsd, warmups, repetitions):
    for _ in range(warmups):
        cluster_candidates(records,threshold,gsd)
    samples = []
    for _ in range(repetitions):
        start = time.perf_counter_ns()
        cluster_candidates(records,threshold,gsd)
        samples.append((time.perf_counter_ns()-start)/1e6)
    return dict(median_ms=float(np.median(samples)),min_ms=min(samples),
                p95_ms=float(np.percentile(samples,95)),samples_ms=samples)


def draw(ax,rgb,hulls,records,kept,gsd,title):
    h,w = rgb.shape[:2]
    ax.imshow(rgb,extent=(0,w,0,h),origin='upper')
    lines = [np.vstack([r,r[0]])/gsd for reg in to_regions(hulls) for r in reg.rings]
    ax.add_collection(LineCollection(lines,colors='yellow',linewidths=.5))
    if records:
        xy = np.array([[r['x_m'],r['y_m']] for r in records])/gsd
        ax.scatter(*xy.T,c='#aaaaaa',s=12,label='Raw candidates',zorder=2)
    if kept:
        xy = np.array([[r['x_m'],r['y_m']] for r in kept])/gsd
        ax.scatter(*xy.T,c='#ff1744',s=48,edgecolors='white',linewidths=.9,label='Retained CC medoids',zorder=3)
    ax.set(xlim=(0,w),ylim=(0,h),aspect='equal',xlabel='x (px, right)',ylabel='y (px, up)',title=title)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=DEFAULT_CONFIG)
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text(encoding='utf-8'))
    thresholds = cfg['thresholds_px']
    if not thresholds or len(set(thresholds)) != len(thresholds) or any(not np.isfinite(t) or t<=0 for t in thresholds):
        raise ValueError('Thresholds must be distinct, finite and positive')
    if cfg['benchmark_warmups']<0 or cfg['benchmark_repetitions']<1:
        raise ValueError('Invalid timing repetition count')
    rgb,hulls,raw,checked,gsd,extent,protected,hashes = load_inputs(cfg,args.config.resolve())
    run = new_run_path(ROOT/'experiments/algo_1/testing/05_candidates/runs/trials', 'run_cc_medoid_convex_hull_no_edt')
    print(run,flush=True)
    # Explicit Windows extended path syntax keeps descriptive filenames usable
    # in this deeply nested checkout without changing TEMP or environment setup.
    if os.name == 'nt':
        run = Path('\\\\?\\'+str(run))
    run.mkdir(parents=True,exist_ok=False)
    for name in ('figures','geometry','metrics','logs'):
        (run/name).mkdir()
    write_json(run/'logs/command.json',dict(interpreter=sys.executable,argv=sys.argv,cwd=str(Path.cwd()),config=cfg))
    write_json(run/'metrics/revalidated_candidates.json',checked)
    rows,outputs = [],[]
    for threshold in thresholds:
        clusters,assignments = cluster_candidates(checked,threshold,gsd)
        kept = validate_selection(raw,clusters,assignments,threshold,gsd)
        if not all(r['valid'] for r in revalidate(kept,hulls,extent,cfg['tie_tolerance_px']*gsd)):
            raise AssertionError('Retained geometry validation failed')
        timing = benchmark(checked,threshold,gsd,cfg['benchmark_warmups'],cfg['benchmark_repetitions'])
        distances = [r['distance_to_representative_px'] for r in assignments if not r['retained']]
        stats = dict(threshold_px=threshold,input_count=len(raw),valid_count=len(checked),retained_count=len(kept),
                     removed_count=len(raw)-len(kept),reduction_percent=100*(len(raw)-len(kept))/len(raw) if raw else 0,
                     largest_cluster=max((c['size'] for c in clusters),default=0),
                     max_cluster_diameter_px=max((c['diameter_px'] for c in clusters),default=0),
                     chained_clusters=sum(c['chained_beyond_threshold'] for c in clusters),
                     max_removed_distance_to_medoid_px=max(distances,default=0),
                     mean_removed_distance_to_medoid_px=float(np.mean(distances)) if distances else 0,
                     runtime_median_ms=timing['median_ms'],runtime_min_ms=timing['min_ms'],runtime_p95_ms=timing['p95_ms'])
        name = f'cc_medoid_convex_hull_tau_s_{threshold:g}px'
        write_json(run/f'metrics/{name}.json',dict(summary=stats,clusters=clusters,candidates=assignments,
                   runtime_samples_ms=timing['samples_ms'],validation_passed=True))
        write_csv(run/f'metrics/{name}_candidates.csv',assignments,
                  ['index','x_m','y_m','active_region_ids','cluster_id','representative_index','retained',
                   'distance_to_representative_px','tie_residual_m','fourth_site_margin_m'])
        write_csv(run/f'metrics/{name}_clusters.csv',clusters,list(clusters[0]) if clusters else ['cluster_id','member_indices','representative_index'])
        write_json(run/f'geometry/{name}.geojson',geojson(kept))
        exported = json.loads((run/f'geometry/{name}.geojson').read_text(encoding='utf-8'))
        if exported != geojson(kept):
            raise AssertionError('GeoJSON reload differs from retained original records')
        fig,ax = plt.subplots(figsize=(9,11),constrained_layout=True)
        draw(ax,rgb,hulls,raw,kept,gsd,f'CC + Medoid + Convex Hull (no EDT)\ntau_s={threshold:g} px: {len(kept)}/{len(raw)} retained')
        ax.legend(loc='upper left',fontsize=8)
        fig.savefig(run/f'figures/{name}.png',dpi=160)
        plt.close(fig)
        rows.append(stats)
        outputs.append((threshold,kept))
        print(f'tau_s={threshold:g} px: {len(kept)} retained; validation PASS',flush=True)
    fig,axes = plt.subplots((len(outputs)+2)//3,3,figsize=(18,15),squeeze=False,constrained_layout=True)
    for ax,(threshold,kept) in zip(axes.ravel(),outputs):
        draw(ax,rgb,hulls,raw,kept,gsd,f'CC + Medoid + Convex Hull\ntau_s={threshold:g} px: {len(kept)} retained')
    for ax in axes.ravel()[len(outputs):]:
        ax.set_visible(False)
    fig.suptitle('Convex hull, no EDT: same raw candidates; CC + original medoid at six spatial thresholds')
    fig.savefig(run/'figures/cc_medoid_convex_hull_comparison.png',dpi=160)
    plt.close(fig)
    if snapshot(protected) != hashes:
        raise AssertionError('Source geometry, raw candidates or history changed')
    summary = dict(config=cfg,method='Connected Components + Original Medoid',geometry='unchanged convex hulls, no EDT',
                   gsd_m_per_px=gsd,raw_count=len(raw),valid_count=len(checked),hull_count=len(hulls),input_sha256=hashes,
                   inputs_unchanged=True,results=rows,all_validations_passed=True,
                   runtime_scope='Clustering only; excludes geometry validation, figures, reports and I/O',
                   source_backend='numerical candidate extraction; not certified complete CGAL output')
    write_json(run/'metrics/summary.json',summary)
    write_csv(run/'metrics/comparison.csv',rows,list(rows[0]))
    lines = ['# CC + Medoid + Convex Hull, no EDT', '',
             f'Source: `{cfg["source_run"]}`; {len(raw)} raw / {len(checked)} valid candidates; {len(hulls)} unchanged convex hulls.',
             'Candidate generation is not rerun. No EDT, inward offset, NMS or Phase 06 is invoked.',
             f'Assumed GSD {gsd} m/px; hull-distance validation tolerance {cfg["tie_tolerance_px"]} px.',
             '', 'Paper p.10 describes grouping nearby candidates and retaining one representative; medoid is this implementation choice, not a mandatory paper rule.',
             'Edges use strict distance < tau_s; equality remains separate unless connected by another chain.',
             'Medoid minimizes total member distance. Exact score ties prefer lower residual, larger fourth-site margin, then smaller original ID.',
             '', '| tau_s px | Retained | Removed | Reduction % | Largest cluster | Max diameter px | Max removed-to-medoid px | Median ms |',
             '|---|---|---|---|---|---|---|---|']
    for r in rows:
        lines.append(f'| {r["threshold_px"]} | {r["retained_count"]} | {r["removed_count"]} | {r["reduction_percent"]:.2f} | {r["largest_cluster"]} | {r["max_cluster_diameter_px"]:.3f} | {r["max_removed_distance_to_medoid_px"]:.3f} | {r["runtime_median_ms"]:.3f} |')
    lines += ['', f'Timing: {cfg["benchmark_warmups"]} warmups and {cfg["benchmark_repetitions"]} repetitions; filtering only. Samples/min/P95 in JSON.',
              'Every candidate is accounted for, one original medoid per component, source coordinates and region IDs preserved; GeoJSON reloaded and source hashes checked.',
              'Connected chains can exceed tau_s in diameter and distance to their medoid. This is not a radius-limited filter.',
              'Source candidates are numerically refined roots on overlapping hulls; sampling completeness is not certified. No localization-accuracy claim.',
              '', '![Six thresholds](figures/cc_medoid_convex_hull_comparison.png)']
    (run/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Complete: all thresholds validated; source hashes unchanged.',flush=True)


if __name__ == '__main__':
    main()
