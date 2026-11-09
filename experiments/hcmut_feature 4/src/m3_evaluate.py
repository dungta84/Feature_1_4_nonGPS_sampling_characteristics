"""Feature 4 metrics only; opens query GT strictly after prediction freeze."""
from __future__ import annotations

from collections import Counter
import json
import math
from pathlib import Path
import time
import types

import numpy as np

from .common import PROJECT,contained,read_json,sha,write_csv,write_json
from . import m2_io,m3_io
from .m3_metrics import statistics,prediction_error,join_by_image


def load_ground_truth(root):
    queries=m2_io.rows(root/'metadata/queries.csv')
    gallery=m2_io.rows(root/'metadata/gallery.csv')
    if len(queries)!=112 or len(gallery)!=393:
        raise ValueError('Evaluation requires original 112-query/393-gallery manifests')
    for records,key in ((queries,'query_id'),(gallery,'gallery_id')):
        if len({r[key] for r in records})!=len(records):
            raise ValueError('Duplicate manifest IDs')
        for row in records:
            if not np.isfinite([float(row['easting_m']),float(row['northing_m'])]).all():
                raise ValueError('Nonfinite projected target')
    return queries,gallery


def load_shared_scorer(root):
    path=root/'tools/evaluate_predictions.py'
    module=types.ModuleType('hcmut_m3_packaged_geographic_scorer')
    module.__file__=str(path)
    exec(compile(path.read_text(encoding='utf-8'),str(path),'exec'),module.__dict__)
    return module,sha(path)


def recorded_timing(run,record):
    child=run/'per_query'/record['query_id']
    completion=read_json(child/'completion.json')
    diag_path=child/'diagnostics.json'
    if not diag_path.exists():
        return completion['seconds_in_worker'],'failed_attempt_worker_time',None
    diag=read_json(diag_path)
    seen=set()
    while diag.get('query_pipeline_reused'):
        original=contained(Path(diag['prepared_rgb_path']).parent/'diagnostics.json')
        if original in seen or not original.exists():
            raise ValueError('Cannot resolve original inference timing for cached query')
        seen.add(original)
        diag_path=original
        diag=read_json(original)
    if diag['query_sha256']!=record['query_sha256']:
        raise ValueError('Cached timing belongs to another image')
    source=('original_M2_fresh_inference' if 'm2_queries' in diag_path.parts
        else 'original_M3_fresh_inference' if seen else 'fresh_M3_inference')
    return diag['elapsed_seconds'],source,diag.get('peak_main_process_rss_bytes')


def render(metrics,folder,run):
    from matplotlib import pyplot as plt
    rows=m2_io.rows(folder/'per_query.csv')
    errors=np.array([float(r['proxy_error_m']) for r in rows])
    finite=errors[np.isfinite(errors)]
    fig,axes=plt.subplots(1,2,figsize=(11,4.5),constrained_layout=True)
    axes[0].hist(finite,bins=20,color='#3274a1',edgecolor='white')
    axes[0].set(xlabel='Candidate-to-query-GT proxy error (m)',ylabel='Queries',
                title=f'Finite predictions {len(finite)}/{len(errors)}')
    if len(finite):
        axes[1].step(np.sort(finite),np.arange(1,len(finite)+1)/len(errors),where='post',color='#3274a1')
    for threshold in (10,20,50):
        axes[1].axvline(threshold,color='gray',lw=.6,alpha=.5)
    axes[1].set(xlabel='Proxy error threshold (m)',ylabel='Fraction of all 112 queries',
                ylim=(0,1.02),title='Failure-inclusive empirical success curve')
    fig.suptitle('Feature 4: candidate proxy, provisional camera GPS; no corrected query center')
    fig.savefig(folder/'figures/proxy_error_distribution.png',dpi=160)
    plt.close(fig)
    h=metrics['requested_metrics']
    def number(value):
        return f'{value:.3f}' if isinstance(value,(float,int)) else str(value)
    all_queries=metrics['proxy_error']['all_queries']
    table=[('All-query mean error (m)',all_queries['mean_m']),
        ('All-query median error (m)',all_queries['median_m']),
        ('All-query P90 error (m)',all_queries['p90_m']),
        ('Finite-only mean error (m)',h['mean_error_m']),('Finite-only median error (m)',h['median_error_m']),
        ('Finite-only P90 error (m)',h['p90_error_m']),('Success@10m',f'{100*h["success_at_10m"]:.2f}%'),
        ('Success@20m',f'{100*h["success_at_20m"]:.2f}%'),('Success@50m',f'{100*h["success_at_50m"]:.2f}%'),
        ('Failure Rate (%)',h['failure_rate_percent']),('Inference Time (s/query)',h['inference_time_s_per_query'])]
    lines=['# Feature 4 — 112-query M3 output','',
        '**Position target: matched full-reference vertex, evaluated as proxy localization error.**',
        'Query centers remain null; these are not corrected image-center errors. Ground truth is provisional camera GPS.',
        '', '| Metric | Value |','|---|---:|',
        *[f'| {name} | {number(value)} |' for name,value in table], '',
        f'Finite-only rows use the {metrics["proxy_error"]["prediction_count"]} valid primary predictions. '
        'All-query rows and success/failure percentages retain all 112 queries; failed error = infinity.',
        '', f'Valid predictions: {metrics["proxy_error"]["prediction_count"]}/112. '
        f'Failures: {metrics["proxy_error"]["failure_count"]}/112. '
        f'Status counts: {json.dumps(metrics["matching_status_counts"],sort_keys=True)}.',
        '', 'A wrong position with a large finite error is not a missing-output failure. '
        'No candidates, exceptions or exact-minimum ambiguity are primary failures. '
        'Deterministic representatives for ties remain diagnostics only.',
        '', '## Inference timing','',
        'The headline is mean original per-query processing time, including query preparation, segmentation, '
        'candidates, descriptors, matching and verification, excluding database construction, Python startup, '
        'plot/export and geographic scoring. Cached development queries use their original fresh M2 timings, '
        'not their very short replay times. Concurrent batch throughput is reported separately.',
        '',f'Timing sources: {json.dumps(metrics["runtime"]["timing_source_counts"],sort_keys=True)}.',
        f'Batch wall time: {metrics["runtime"]["batch_wall_seconds"]:.3f}s; '
        f'workers={metrics["runtime"]["workers"]}; wall/112={metrics["runtime"]["batch_wall_seconds"]/112:.3f}s/query '
        '(parallel throughput, includes reuse; not serial per-image inference latency).',
        'Earlier interrupted-run wall time is not included in continuation throughput. Original fresh inference '
        'latencies are recovered through the complete checkpoint provenance chain.',
        '', '## Reference availability and query diagnostics','',
        'The GT-assisted nearest-vertex coverage below is an optimistic availability upper bound for the candidate '
        'position proxy. It is not an inference score or a query-center bound.',
        '', '| Radius | All 4,408 geometric vertices | 3,483 descriptor-eligible vertices |',
        '|---|---:|---:|',
        *[f'| {t} m | {metrics["diagnostics"]["all_geometric_vertices"]["coverage_at_m"][str(t)]["count"]}/112 | '
          f'{metrics["diagnostics"]["descriptor_eligible_vertices"]["coverage_at_m"][str(t)]["count"]}/112 |'
          for t in (10,20,50)],
        '', f'Queries with at most three usable descriptors: {metrics["diagnostics"]["queries_with_at_most_three_usable_descriptors"]}/112. '
        f'Queries with all-zero descriptors: {metrics["diagnostics"]["queries_with_zero_descriptors"]}/112. '
        f'Reference all-zero descriptors: {metrics["diagnostics"]["reference_zero_descriptors"]}.',
        'See diagnostics/query_geometry.csv for raw candidates, CC cluster counts and support exclusions. '
        'These observations do not independently establish which mechanism caused a wrong correspondence.',
        '', '## Frozen settings and limitations','',
        'Reference: 3,483 raw 128D descriptors at global M1 vertices, 0.20m/pixel analysis. '
        'Query images: 5472x3078 resized to 1024x576 for the declared unknown-geometry mode. '
        'R=80 working pixels; query CC-medoid tau_s=80 pixels; weights 1 and .5; no normalization or tuning.',
        'Query GSD/heading are unknown. Equal pixel radii do not establish equal physical support. '
        'CC chaining can reduce hundreds of candidates to a few. The global M1 GVD is a finite-grid approximation, '
        'not certified exhaustive native-resolution coverage. Cross-date registration and GPS uncertainty remain.',
        'Three images are development; the other 109 are the remainder. Historical V2 results have already '
        'influenced the broader project, so the study is exploratory, not fresh held-out confirmation.',
        'DenseUAV comparison is deferred at the owner\'s request. No DenseUAV inference or comparison was run. '
        'Milestone 4 was not started.',
        '', '## Files and reproduction','',
        f'Frozen inference: `{run.relative_to(PROJECT).as_posix()}`.',
        '`per_query.csv` contains every authoritative query ID, image path, split, predicted candidate, '
        'GT E/N, error/failure and original inference time. `metrics.json` includes failure-inclusive '
        'statistics, finite-only statistics, all denominators and split/sector results.',
        '', 'From repository root:', '', '```powershell',
        f"& '.\\experiments\\experiments\\hcmut_feature 4\\scripts\\run_m3.ps1' evaluate --run '{run.relative_to(PROJECT.parent).as_posix()}'",
        f"& '.\\experiments\\experiments\\hcmut_feature 4\\scripts\\run_m3.ps1' test --run '{run.relative_to(PROJECT.parent).as_posix()}' --evaluation '{folder.relative_to(PROJECT.parent).as_posix()}'",
        '```','', 'Commands create fresh evaluation/test runs without rerunning inference. '
        'Original dataset, old benchmarks and previous M1/M2 runs are unchanged.','']
    (folder/'report.md').write_text('\n'.join(lines),encoding='utf-8')


def evaluate(run,baseline=None):
    started=time.perf_counter()
    if baseline is not None:
        raise ValueError('DenseUAV comparison is deferred; Feature4-only metrics requested')
    run=contained(run)
    # This must succeed before any query positions or geographic QA are opened.
    frozen,predictions=m3_io.require_prediction_freeze(run)
    from .m3_coordinates import verify as verify_coordinates
    coordinates=verify_coordinates()
    plan=read_json(run/'inference_plan.json')
    root=m2_io.dataset_root(plan['dataset_root'])
    queries,gallery=load_ground_truth(root)
    joined=join_by_image(predictions,queries)
    folder=m3_io.fresh('m3_evaluation')
    for name in ('figures','diagnostics'):(folder/name).mkdir()
    primary,rows,errors,times=[],[],[],[]
    for record,target in joined:
        gt=[float(target['easting_m']),float(target['northing_m'])]
        error=prediction_error(record,gt)
        valid=math.isfinite(error)
        point=record.get('predicted_candidate_position')
        seconds,timing_source,peak=recorded_timing(run,record)
        errors.append(error);times.append(seconds)
        primary.append(dict(query_id=target['query_id'],rank=1,
            status='success' if valid else 'failure',easting_m=point[0] if valid else '',northing_m=point[1] if valid else ''))
        rows.append(dict(query_id=target['query_id'],inference_query_key=record['query_id'],
            image_path=record['relative_image_path'],split=record['split'],map_sector=target.get('map_sector',''),
            scene_label=target.get('scene_label',''),matching_status=record['matching_status'],
            valid_primary_position=valid,reason=record.get('reason'),reference_vertex_id=record.get('reference_vertex_id'),
            predicted_candidate_easting_m=point[0] if point is not None else '',
            predicted_candidate_northing_m=point[1] if point is not None else '',
            estimated_query_center=None,gt_easting_m=gt[0],gt_northing_m=gt[1],
            proxy_error_m=error if valid else 'inf',query_candidate_count=record.get('query_candidate_count',0),
            exact_minimum_tie_count=record.get('exact_minimum_tie_count',0),
            inference_seconds=seconds,timing_source=timing_source,recorded_process_peak_bytes=peak))
    shared,shared_sha=load_shared_scorer(root)
    score,shared_rows=shared.score(queries,gallery,primary)
    shared_by_id={r['query_id']:r for r in shared_rows}
    for row in rows:
        a,b=float(row['proxy_error_m']),float(shared_by_id[row['query_id']]['top1_error_m'])
        if not (math.isinf(a) and math.isinf(b)) and not math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-9):
            raise ValueError('Independent/shared geographic error disagreement')
    stats=statistics(errors)
    for threshold,detail in stats['success_at_m'].items():
        if detail['fraction']!=score['overall']['success_at_m'][threshold]:
            raise ValueError('Independent/shared success denominator disagreement')
    finite=stats['finite_only']
    summary=dict(mean_error_m=finite['mean_m'],median_error_m=finite['median_m'],p90_error_m=finite['p90_m'],
        success_at_10m=stats['success_at_m']['10']['fraction'],
        success_at_20m=stats['success_at_m']['20']['fraction'],
        success_at_50m=stats['success_at_m']['50']['fraction'],
        failure_rate_percent=100*stats['failure_count']/112,
        inference_time_s_per_query=float(np.mean(times)))
    groups={}
    for field in ('split','map_sector'):
        groups[field]={value:statistics([float(r['proxy_error_m']) for r in rows if r[field]==value])
            for value in sorted({r[field] for r in rows})}
    runtime=dict(mean_original_inference_seconds=float(np.mean(times)),median_original_inference_seconds=float(np.median(times)),
        p90_original_inference_seconds=float(np.percentile(times,90)),sum_original_inference_seconds=float(np.sum(times)),
        timing_source_counts=dict(Counter(r['timing_source'] for r in rows)),
        batch_wall_seconds=read_json(run/'inference_summary.json')['wall_seconds_this_invocation'],
        workers=plan['protocol']['workers'],database_build_excluded=True,
        timing_includes='prepare,segment,candidates,descriptors,matching,verification; before plotting/export',
        query_pipelines_reused=read_json(run/'inference_summary.json')['m2_query_pipelines_reused'],
        recorded_process_peak_bytes=max((r['recorded_process_peak_bytes'] or 0) for r in rows),
        known_limitations='Original inference may come from separate historical runs; current continuation uses concurrent workers. '
        'Reported peak is per inference process, not aggregate batch memory; continuation wall time excludes earlier runs')
    metrics=dict(schema='hcmut_m3_feature4_metrics_v1',query_count=112,crs='EPSG:32648',
        position_target='matched_reference_vertex',error_semantics='proxy_localization_error_not_corrected_query_center_error',
        ground_truth_status='PROVISIONAL_CAMERA_GPS',requested_metrics=summary,proxy_error=stats,
        matching_status_counts=dict(Counter(r['matching_status'] for r in rows)),
        corrected_query_center_count=sum(p.get('estimated_query_center') is not None for p in predictions),
        runtime=runtime,groups=groups,prediction_freeze_verified_before_gt=True,
        inference_used_query_GPS=False,inference_used_query_ground_truth=False,
        DenseUAV_comparison_executed=False,scientific_status=plan['protocol']['scientific_status'])
    write_csv(folder/'per_query.csv',rows,list(rows[0]))
    write_csv(folder/'primary_predictions_for_shared_scorer.csv',primary,['query_id','rank','status','easting_m','northing_m'])
    write_json(folder/'shared_scorer_metrics.json',score)
    write_csv(folder/'diagnostics/failure_cases.csv',[r for r in rows if not r['valid_primary_position']],list(rows[0]))
    from .m3_diagnostics import create
    metrics['diagnostics']=create(folder,run,plan,joined,rows)
    # Write the final metrics once, after all independent diagnostics complete.
    write_json(folder/'metrics.json',metrics)
    render(metrics,folder,run)
    write_json(folder/'verification.json',dict(status='passed',query_id_count=112,image_path_set_identical=True,
        coordinates=coordinates,
        independent_distance_and_success_checks=True,all_failures_retained=True,
        query_positions_read_only_after_prediction_freeze=True,
        prediction_manifest_sha256=sha(run/'prediction_manifest.json'),
        query_manifest_sha256=sha(root/'metadata/queries.csv'),gallery_manifest_sha256=sha(root/'metadata/gallery.csv'),
        shared_scorer_sha256=shared_sha,evaluator_seconds=time.perf_counter()-started))
    m3_io.freeze_manifest(folder,'manifest.json',source_sha256=m3_io.sources(),
        prediction_manifest_sha256=sha(run/'prediction_manifest.json'))
    print('M3_EVALUATION',folder,flush=True)
    print(json.dumps(summary,indent=2),flush=True)
    return folder
