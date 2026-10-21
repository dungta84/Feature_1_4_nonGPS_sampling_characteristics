"""Evaluation-only ground truth join after checksummed predictions are frozen."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import re
import types

import numpy as np

from .gallery_index import DEFAULT_DATASET_ROOT, file_sha256
from .reference_database import write_json

HERE = Path(__file__).resolve().parent


def read_csv(path):
    with Path(path).open(newline='', encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))


def verify_predictions(run):
    """Reject incomplete, tampered, missing-ID or non-full benchmark predictions."""
    run = Path(run).resolve(strict=True)
    manifest = json.loads((run/'prediction_manifest.json').read_text(encoding='utf-8'))
    if (manifest.get('schema') != 'hcmut_feature4_predictions_v1' or manifest.get('complete') is not True
            or manifest.get('full_benchmark') is not True or manifest.get('query_count') != 112
            or manifest.get('gallery_count') != 393 or manifest.get('ground_truth_positions_used_for_inference') is not False):
        raise ValueError('Scoring requires a complete position-free 112-query/393-gallery prediction run')
    if len(set(manifest['query_ids'])) != 112:
        raise ValueError('Duplicate/missing stable query IDs in prediction manifest')
    required = {'config.json', 'gallery_predictions.csv', 'center_predictions.csv', 'query_status.csv'}
    if not required.issubset(manifest['artifact_sha256']):
        raise ValueError('Prediction manifest lacks required artifacts')
    for name, digest in manifest['artifact_sha256'].items():
        path = (run/name).resolve()
        if not path.is_relative_to(run) or file_sha256(path) != digest:
            raise ValueError(f'Prediction artifact checksum mismatch: {name}')
    return manifest


def load_shared_scorer(dataset_root):
    """Execute packaged geographic scorer in memory: no sys.path edits or .pyc writes."""
    path = Path(dataset_root)/'tools/evaluate_predictions.py'
    module = types.ModuleType('hcmut_v2_shared_geographic_scorer')
    module.__file__ = str(path)
    exec(compile(path.read_text(encoding='utf-8'), str(path), 'exec'), module.__dict__)
    return module, file_sha256(path)


def load_ground_truth(dataset_root):
    """This function is called only after verify_predictions passes."""
    root = Path(dataset_root)
    queries = read_csv(root/'metadata/queries.csv')
    gallery = read_csv(root/'metadata/gallery.csv')
    if len(queries) != 112 or len(gallery) != 393:
        raise ValueError('Ground truth must use all 112 queries and 393 galleries')
    if len({q['query_id'] for q in queries}) != 112 or len({g['gallery_id'] for g in gallery}) != 393:
        raise ValueError('Duplicate geographic manifest IDs')
    for row in queries+gallery:
        if not np.isfinite([float(row['easting_m']), float(row['northing_m'])]).all():
            raise ValueError('Non-finite EPSG:32648 target coordinate')
    return queries, gallery


def error_statistics(errors):
    """All-query failures are infinity; additionally label conditional finite stats."""
    values = np.asarray(errors, dtype=np.float64)
    if values.ndim != 1 or not len(values) or np.isnan(values).any() or (values < 0).any():
        raise ValueError('Errors must be nonempty nonnegative finite values or positive infinity')
    ordered = np.sort(values)
    def percentile(p):
        index = (len(ordered)-1)*p/100
        lo, hi = math.floor(index), math.ceil(index)
        return 'inf' if not np.isfinite(ordered[hi]) else float(ordered[lo]+(ordered[hi]-ordered[lo])*(index-lo))
    finite = values[np.isfinite(values)]
    conditional = dict(count=len(finite), mean_m=float(finite.mean()), median_m=float(np.median(finite)),
                       p90_m=float(np.percentile(finite, 90)), max_m=float(finite.max())) if len(finite) else dict(count=0)
    return dict(query_count=len(values), failure_count=int(np.count_nonzero(~np.isfinite(values))),
        failure_rate=float(np.mean(~np.isfinite(values))), mean_top1_error_m=float(values.mean()) if np.isfinite(values).all() else 'inf',
        median_top1_error_m=percentile(50), p90_top1_error_m=percentile(90),
        max_top1_error_m=float(values.max()) if np.isfinite(values).all() else 'inf',
        success_at_m={str(t): float(np.mean(values <= t)) for t in (10, 20, 50)},
        conditional_on_finite_predictions=conditional)


def nearest_gallery_recall(queries, gallery, predictions):
    """Declared identity retrieval target: all exactly nearest centers within 1e-8m.

    This is distinct from threshold-based spatial Recall@K. Its equivalence to
    DenseUAV's supplied unqualified recall figures is NOT assumed.
    """
    by_query = defaultdict(list)
    gallery_ids = [g['gallery_id'] for g in gallery]
    gxy = np.array([[float(g['easting_m']), float(g['northing_m'])] for g in gallery])
    for row in predictions:
        if row.get('status') != 'failure':
            by_query[row['query_id']].append((int(row['rank']), row['gallery_id']))
    hits, per_query = {1: 0, 5: 0}, []
    for query in queries:
        target = np.array([float(query['easting_m']), float(query['northing_m'])])
        distances = np.linalg.norm(gxy-target, axis=1)
        positives = {gallery_ids[i] for i in np.flatnonzero(distances <= distances.min()+1e-8)}
        ranked = [gid for _, gid in sorted(by_query[query['query_id']])]
        flags = {k: bool(positives.intersection(ranked[:k])) for k in (1, 5)}
        for k, hit in flags.items():
            hits[k] += int(hit)
        per_query.append(dict(query_id=query['query_id'], nearest_gallery_ids=sorted(positives),
                              recall_at_1=flags[1], recall_at_5=flags[5]))
    return dict(definition='identity of nearest fixed gallery center to query camera GPS; ties within 1e-8m',
        query_count=len(queries), recall_at_1=hits[1]/len(queries), recall_at_5=hits[5]/len(queries),
        hits_at_1=hits[1], hits_at_5=hits[5], denominator_includes_failures=True), per_query


def baseline_evidence(dataset_root):
    source = HERE/'configs/denseuav_baseline.json'
    baseline = json.loads(source.read_text(encoding='utf-8'))
    notebook = Path(dataset_root).parent/'Comparison/DenseUAV/DenseUAV_Baseline_Evaluation.ipynb'
    baseline['baseline_config_sha256'] = file_sha256(source)
    if notebook.is_file():
        book = json.loads(notebook.read_text(encoding='utf-8'))
        texts = [''.join(out.get('text', [])) for cell in book['cells'] for out in cell.get('outputs', [])]
        text = next((t for t in texts if 'HCMUT V2 ZERO-SHOT EVALUATION' in t), '')
        recalls = re.findall(r'Threshold:\s*(10|20|50) m.*?Recall@1:\s*([\d.]+)%.*?Recall@5:\s*([\d.]+)%', text, flags=re.S)
        if len(recalls) != 3:
            raise ValueError('Cannot verify saved DenseUAV V2 geographic recall definitions')
        baseline['verified_spatial_recall_at_1'] = {t: float(a)/100 for t, a, b in recalls}
        baseline['verified_spatial_recall_at_5'] = {t: float(b)/100 for t, a, b in recalls}
        baseline['notebook_path'] = str(notebook)
        baseline['notebook_sha256'] = file_sha256(notebook)
        baseline['notebook_geographic_output'] = text
    else:
        baseline['notebook_available'] = False
    return baseline


def evaluate_run(prediction_run, dataset_root=DEFAULT_DATASET_ROOT, *, output=None):
    run = Path(prediction_run).resolve(strict=True)
    manifest = verify_predictions(run)  # before target positions are selected/opened
    config = json.loads((run/'config.json').read_text(encoding='utf-8'))
    root = Path(dataset_root).resolve(strict=True)
    if (file_sha256(root/'metadata/queries.csv') != config['query_manifest_sha256']):
        raise ValueError('Evaluation query manifest differs from frozen inference manifest')
    reference_index = json.loads((Path(config['reference_run'])/'gallery_index.json').read_text(encoding='utf-8'))
    if file_sha256(root/'metadata/gallery.csv') != reference_index['metadata_sha256']:
        raise ValueError('Evaluation gallery universe differs from the saved Phase 3 reference manifest')
    queries, gallery = load_ground_truth(dataset_root)
    if set(manifest['query_ids']) != {q['query_id'] for q in queries}:
        raise ValueError('Prediction query set differs from the complete evaluation set')
    shared, scorer_sha = load_shared_scorer(root)
    gallery_predictions, centers = read_csv(run/'gallery_predictions.csv'), read_csv(run/'center_predictions.csv')
    gallery_result, gallery_errors = shared.score(queries, gallery, gallery_predictions)
    center_result, center_errors = shared.score(queries, gallery, centers)
    identities, identity_rows = nearest_gallery_recall(queries, gallery, gallery_predictions)
    statuses = read_csv(run/'query_status.csv')
    if len(statuses) != 112 or {s['query_id'] for s in statuses} != set(manifest['query_ids']):
        raise ValueError('Query status ledger does not account for every query')
    status_by_id = {row['query_id']: row['status'] for row in statuses}
    errors_by_id = {row['query_id']: row for row in center_errors}
    rows = []
    for row, identity in zip(gallery_errors, identity_rows):
        other = errors_by_id[row['query_id']]
        if (row['top1_error_m'] == 'inf') != (other['top1_error_m'] == 'inf'):
            raise ValueError('Gallery/center primary failure policies disagree')
        if (row['top1_error_m'] != 'inf') != (status_by_id[row['query_id']] == 'matched'):
            raise ValueError('Primary prediction disagrees with query outcome ledger')
        rows.append(dict(query_id=row['query_id'], map_sector=row['map_sector'], scene_label=row['scene_label'],
            gallery_center_error_m=row['top1_error_m'], gallery_best_top5_error_m=row['best_top5_error_m'],
            predicted_image_center_error_m=other['top1_error_m'], nearest_gallery_hit_at_1=identity['recall_at_1'],
            nearest_gallery_hit_at_5=identity['recall_at_5']))
    numeric = lambda values: [float(x) for x in values]
    metrics = dict(schema='hcmut_feature4_benchmark_metrics_v1', scientific_status=config['policy']['scientific_status'],
        query_count=112, gallery_count=393, crs='EPSG:32648', ground_truth='PROVISIONAL_CAMERA_GPS',
        primary_status_counts=dict(Counter(s['status'] for s in statuses)),
        nearest_gallery_identity_retrieval=identities,
        gallery_center_localization=error_statistics(numeric([r['gallery_center_error_m'] for r in rows])),
        predicted_image_center_localization=error_statistics(numeric([r['predicted_image_center_error_m'] for r in rows])),
        spatial_recall_at_1=gallery_result['overall']['recall_at_1'],
        spatial_recall_at_5=gallery_result['overall']['recall_at_5'],
        nearest_gallery_oracle=gallery_result['nearest_gallery_oracle'],
        continuous_top5_definition=None, spatial_recall_coordinates='fixed gallery centers; continuous errors reported separately',
        failures='No candidates, processing errors and exact-minimum ambiguities count as failures; error=inf', groups={})
    for field in ('map_sector', 'scene_label'):
        metrics['groups'][field] = {}
        for group in sorted({r[field] for r in rows}):
            selected = [r for r in rows if r[field] == group]
            metrics['groups'][field][group] = dict(query_count=len(selected),
                gallery_centers=error_statistics(numeric([r['gallery_center_error_m'] for r in selected])),
                predicted_image_centers=error_statistics(numeric([r['predicted_image_center_error_m'] for r in selected])))
    baseline = baseline_evidence(root)
    folder = Path(output).resolve() if output is not None else run/'evaluation'
    allowed = (HERE/'runs').resolve()
    if not folder.is_relative_to(allowed) or folder == allowed:
        raise ValueError('Evaluation outputs must stay in a fresh experiment runs/ directory')
    folder.mkdir(parents=True, exist_ok=False)
    write_json(folder/'metrics.json', metrics)
    write_json(folder/'shared_gallery_scoring.json', gallery_result)
    write_json(folder/'shared_center_scoring.json', center_result)
    write_json(folder/'baseline_evidence.json', baseline)
    with (folder/'per_query.csv').open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    from .comparison_report import write_comparison_report
    write_comparison_report(folder, metrics, baseline, config, run)
    provenance = dict(prediction_manifest_sha256=file_sha256(run/'prediction_manifest.json'),
        packaged_scorer_sha256=scorer_sha, query_manifest_sha256=file_sha256(root/'metadata/queries.csv'),
        gallery_manifest_sha256=file_sha256(root/'metadata/gallery.csv'),
        evaluation_code_sha256={name: file_sha256(HERE/name) for name in ('evaluate_benchmark.py', 'comparison_report.py')},
        artifacts={p.name: file_sha256(p) for p in sorted(folder.iterdir()) if p.is_file()})
    write_json(folder/'evaluation_manifest.json', dict(schema='hcmut_feature4_evaluation_v1', complete=True, **provenance))
    print(f'Evaluation: {folder}', flush=True)
    print(json.dumps(dict(gallery_centers=metrics['gallery_center_localization'],
        predicted_image_centers=metrics['predicted_image_center_localization'],
        nearest_gallery_recall=identities, spatial_recall_at_5=metrics['spatial_recall_at_5']), indent=2), flush=True)
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prediction-run', type=Path, required=True)
    parser.add_argument('--dataset-root', type=Path, default=DEFAULT_DATASET_ROOT)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    evaluate_run(args.prediction_run, args.dataset_root, output=args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
