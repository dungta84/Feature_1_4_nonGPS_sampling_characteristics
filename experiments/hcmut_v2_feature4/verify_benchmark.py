"""Audit a completed benchmark from cached arrays without rerunning extraction."""
from __future__ import annotations

import argparse
from collections import Counter
from importlib import import_module
import json
from pathlib import Path
import time
from uuid import uuid4

import numpy as np

from .evaluate_benchmark import baseline_evidence, read_csv, verify_predictions
from .gallery_index import DEFAULT_DATASET_ROOT, file_sha256
from .reference_database import load_reference_database, write_json

HERE = Path(__file__).resolve().parent
rank_candidates = import_module('experiments.algo_1.07_matching.code.weighted_matching').rank_candidates


def verify_hashes(root, hashes):
    """Read only contained files; fail on missing files, traversal or changed bytes."""
    root = Path(root).resolve(strict=True)
    for name, digest in hashes.items():
        path = (root/name).resolve()
        if not path.is_relative_to(root) or file_sha256(path) != digest:
            raise ValueError(f'Checksum mismatch or unsafe path: {name}')
    return len(hashes)


def verify_cached_match(query, reference, frames, descriptor, policy, saved):
    """Compare streaming results with the original exhaustive implementation.

    Independently form the image-center translation and apply the affine. This
    invokes no extraction, pose search, geographic pruning or parameter fitting.
    """
    expected = rank_candidates(query, reference,
        query_ids=query['local_candidate_ids'], reference_ids=reference['candidate_ids'],
        lambda_g=policy['lambda_g'], lambda_a=policy['lambda_a'],
        query_config=descriptor, reference_config=descriptor)
    if saved['status'] != expected['status'] or saved['minimum_tie_count'] != expected['minimum_tie_count']:
        raise ValueError('Cached query outcome disagrees with exhaustive original matching')
    representatives = {}
    for pair in expected['pairs']:
        representatives.setdefault(str(reference['gallery_ids'][pair['reference_row']]), pair)
    if [r['gallery_id'] for r in saved['ranked_galleries']] != list(representatives):
        raise ValueError('Gallery ranking disagrees with exhaustive minimum-pair ordering')
    half_query = np.array(saved['frame']['output_size_wh'])/2
    for actual, (gid, pair) in zip(saved['ranked_galleries'], representatives.items()):
        if (actual['distance'] != pair['distance'] or actual['query_local_candidate_id'] != pair['query_id']
                or actual['reference_candidate_id'] != pair['reference_id']):
            raise ValueError('Gallery representative disagrees with exhaustive original pair')
        ll = reference['centers_px'][pair['reference_row']]+half_query-query['centers_px'][pair['query_row']]
        frame = frames[gid]
        a, b, c, d, e, f = frame['pixel_to_utm_affine']
        u, v = ll[0], frame['image_size_wh'][1]-ll[1]
        center = np.array([a*u+b*v+c, d*u+e*v+f])
        np.testing.assert_allclose(actual['estimated_query_center_utm'], center, rtol=0, atol=1e-8)
    if saved['status'] == 'matched':
        np.testing.assert_array_equal(saved['prediction'], saved['ranked_galleries'][0]['estimated_query_center_utm'])
    elif saved['prediction'] is not None:
        raise ValueError('Failed query has a primary position')
    return len(representatives)


def verify_benchmark(prediction_run, dataset_root=DEFAULT_DATASET_ROOT):
    started = time.perf_counter()
    run, root = Path(prediction_run).resolve(strict=True), Path(dataset_root).resolve(strict=True)
    manifest = verify_predictions(run)
    config = json.loads((run/'config.json').read_text(encoding='utf-8'))
    evaluation = run/'evaluation'
    em = json.loads((evaluation/'evaluation_manifest.json').read_text(encoding='utf-8'))
    if em.get('complete') is not True or em['prediction_manifest_sha256'] != file_sha256(run/'prediction_manifest.json'):
        raise ValueError('Evaluation is incomplete or refers to different predictions')
    evaluation_count = verify_hashes(evaluation, em['artifacts'])
    verify_hashes(HERE, em['evaluation_code_sha256'])
    verify_hashes(HERE.parents[1], config['source_sha256'])
    verify_hashes(root, {'metadata/queries.csv': em['query_manifest_sha256'],
                        'metadata/gallery.csv': em['gallery_manifest_sha256'],
                        'tools/evaluate_predictions.py': em['packaged_scorer_sha256']})
    # The dataset's original packaging manifest covers gallery/query image bytes
    # and other packaged artifacts. Do not create files or caches in the dataset.
    checksums = {}
    for line in (root/'metadata/output_checksums.sha256').read_text(encoding='utf-8-sig').splitlines():
        digest, name = line.split('  ', 1)
        if name in checksums:
            raise ValueError('Duplicate dataset checksum entry')
        checksums[name] = digest
    dataset_count = verify_hashes(root, checksums)
    reference_run = Path(config['reference_run'])
    if file_sha256(reference_run/'manifest.json') != config['reference_manifest_sha256']:
        raise ValueError('Saved reference manifest changed')
    reference, rm = load_reference_database(reference_run)
    reference_config = json.loads((reference_run/'config.json').read_text(encoding='utf-8'))
    index = json.loads((reference_run/'gallery_index.json').read_text(encoding='utf-8'))
    frames = {row['gallery_id']: row for row in index['galleries']}
    if len(frames) != 393 or len(reference['S']) != 2491 or index['metadata_sha256'] != em['gallery_manifest_sha256']:
        raise ValueError('Wrong reference universe')
    outcomes, rankings = {}, 0
    for qid in manifest['query_ids']:
        folder = run/'queries'/qid
        saved = json.loads((folder/'prediction.json').read_text(encoding='utf-8'))
        if saved['query_id'] != qid or saved.get('query_gps_used') is not False or saved.get('source_unchanged') is not True:
            raise ValueError('Invalid query identity or integrity record')
        with np.load(folder/'features.npz', allow_pickle=False) as source:
            query = {key: source[key] for key in source.files}
        count = verify_cached_match(query, reference, frames, reference_config['descriptor'], config['policy'], saved)
        if count not in (0, 393):
            raise ValueError('Incomplete gallery search')
        rankings += count
        outcomes[qid] = saved['status']
    ledger = read_csv(run/'query_status.csv')
    if len(ledger) != 112 or {r['query_id']: r['status'] for r in ledger} != outcomes:
        raise ValueError('Status ledger mismatch')
    centers = read_csv(run/'center_predictions.csv')
    if len(centers) != 112 or len({r['query_id'] for r in centers}) != 112:
        raise ValueError('Primary center table must contain exactly one row per query')
    truth = {r['query_id']: r for r in read_csv(root/'metadata/queries.csv')}
    per_query = {r['query_id']: r for r in read_csv(evaluation/'per_query.csv')}
    for row in centers:
        qid = row['query_id']
        if outcomes[qid] == 'matched':
            error = np.hypot(float(row['easting_m'])-float(truth[qid]['easting_m']),
                             float(row['northing_m'])-float(truth[qid]['northing_m']))
            np.testing.assert_allclose(float(per_query[qid]['predicted_image_center_error_m']), error, rtol=0, atol=1e-8)
        elif row['status'] != 'failure' or per_query[qid]['predicted_image_center_error_m'] != 'inf':
            raise ValueError('Failed query was excluded or scored as finite')
    baseline = json.loads((evaluation/'baseline_evidence.json').read_text(encoding='utf-8'))
    current_baseline = baseline_evidence(root)
    # The external notebook can be resaved independently of this experiment.
    # Preserve the original evidence and disclose byte changes; reject changes
    # to any extracted geographic baseline output instead of silently updating it.
    notebook_unchanged = current_baseline['notebook_sha256'] == baseline['notebook_sha256']
    if any(current_baseline.get(key) != value for key, value in baseline.items() if key != 'notebook_sha256'):
        raise ValueError('Current DenseUAV evidence differs from frozen geographic baseline output')
    output = HERE/'runs'/('run_benchmark_verification_'+uuid4().hex[:10])
    output.mkdir(parents=True, exist_ok=False)
    result = dict(status='passed', prediction_run=str(run), query_count=112, gallery_count=len(frames),
        reference_descriptors=len(reference['S']), dataset_checksum_count=dataset_count,
        dataset_checksums_sha256=file_sha256(root/'metadata/output_checksums.sha256'),
        prediction_artifact_count=len(manifest['artifact_sha256']), evaluation_artifact_count=evaluation_count,
        reference_artifact_count=len(rm['artifact_sha256']), exact_original_matching_queries=112,
        independently_checked_gallery_centers=rankings, status_counts=dict(Counter(outcomes.values())),
        independent_primary_error_check=True, inference_sources_unchanged=True,
        denseuav_notebook_bytes_unchanged=notebook_unchanged, denseuav_geographic_output_unchanged=True,
        denseuav_notebook_frozen_sha256=baseline['notebook_sha256'],
        denseuav_notebook_current_sha256=current_baseline['notebook_sha256'],
        warnings=[] if notebook_unchanged else ['External DenseUAV notebook bytes changed since evaluation; extracted geographic output is identical. Frozen evidence was preserved.'],
        extraction_rerun=False, reference_rebuilt=False, seconds=time.perf_counter()-started,
        verifier_sha256=file_sha256(Path(__file__)), prediction_manifest_sha256=file_sha256(run/'prediction_manifest.json'))
    write_json(output/'verification.json', result)
    print(json.dumps(result, indent=2))
    print(f'Verification: {output}')
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prediction-run', type=Path, required=True)
    parser.add_argument('--dataset-root', type=Path, default=DEFAULT_DATASET_ROOT)
    args = parser.parse_args(argv)
    verify_benchmark(args.prediction_run, args.dataset_root)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
