"""Original DJI queries -> frozen Feature 4 predictions -> separate evaluation.

Prediction workers receive QueryInput objects without query position fields.
The scoring module is imported/called only after prediction_manifest.json is
written. The Phase 3 database and all original inputs are read-only.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
from dataclasses import asdict
from datetime import datetime, timezone
import json
from importlib.metadata import version
from pathlib import Path
import platform
import sys
import time
from uuid import uuid4

import numpy as np
from PIL import Image

from .benchmark_inputs import POLICY_PATH, QueryInput, load_policy, read_query_inputs
from .benchmark_matching import match_candidates
from .build_reference import peak_rss_bytes, source_provenance
from .features import FeatureConfig, extract_features
from .gallery_index import DEFAULT_DATASET_ROOT, file_sha256
from .preprocessing import QueryFrame, prepare_rgb
from .reference_database import load_reference_database, write_json, write_npz

HERE = Path(__file__).resolve().parent
RUNS = HERE/'runs'
REFERENCE_RUN = RUNS/'run_phase3_02b5f4ae9b'
_WORKER = None


def write_csv(path, records, fields):
    with Path(path).open('x', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)


def inference_code_hashes():
    root = HERE.parents[1]
    paths = ['benchmark_inputs.py', 'benchmark_matching.py', 'run_benchmark.py', 'preprocessing.py',
             'features.py', 'gallery_index.py', 'georeference.py', 'reference_database.py']
    result = source_provenance()
    result.update({(HERE/name).relative_to(root).as_posix(): file_sha256(HERE/name) for name in paths})
    for name in ('07_matching/code/weighted_matching.py', '08_localization/code/localization.py'):
        path = root/'experiments/algo_1'/name
        result[path.relative_to(root).as_posix()] = file_sha256(path)
    return result


def _init_worker(reference_run, dataset_root, output, policy):
    global _WORKER
    reference, manifest = load_reference_database(reference_run)
    folder = Path(reference_run)
    config = json.loads((folder/'config.json').read_text(encoding='utf-8'))
    gallery_index = json.loads((folder/'gallery_index.json').read_text(encoding='utf-8'))
    summary = json.loads((folder/'summary.json').read_text(encoding='utf-8'))
    if manifest['gallery_count'] != 393 or manifest.get('gallery_processing_errors') != 0 or not summary['full_v2_gallery_build']:
        raise ValueError('Benchmark requires the complete saved 393-gallery reference database')
    feature_config = FeatureConfig(config['gsd_m_per_px'], config['tau_s_px'], config['radius_px'], tuple(config['steps_px']))
    if feature_config.as_dict()['descriptor'] != config['descriptor'] or policy['target_gsd_m_per_px'] != config['gsd_m_per_px']:
        raise ValueError('Query/reference descriptor or GSD configuration mismatch')
    _WORKER = dict(reference=reference, reference_config=config,
                   frames={g['gallery_id']: g for g in gallery_index['galleries']},
                   feature_config=feature_config, dataset_root=Path(dataset_root), output=Path(output), policy=policy)


def _process_query(query_input):
    state = _WORKER
    started = time.perf_counter()
    run = state['output']/'queries'/query_input.query_id
    run.mkdir(parents=True, exist_ok=False)
    write_json(run/'input.json', asdict(query_input))
    result = dict(schema='hcmut_feature4_query_prediction_v1', query_id=query_input.query_id,
                  status='processing_error', prediction=None, ranked_galleries=[], query_gps_used=False,
                  scientific_status=state['policy']['scientific_status'])
    try:
        image = (state['dataset_root']/query_input.image_path).resolve(strict=True)
        if not image.is_relative_to(state['dataset_root'].resolve()):
            raise ValueError('Query image path escapes dataset root')
        before = file_sha256(image)
        if before != query_input.source_sha256:
            raise ValueError('Original query bytes disagree with manifest SHA-256')
        frame = QueryFrame(**query_input.frame_parameters(state['policy']))
        tick = time.perf_counter()
        with Image.open(image) as source:
            if source.size != (query_input.width_px, query_input.height_px) or source.getexif().get(274, 1) != 1:
                raise ValueError('Query header dimensions/orientation disagree with manifest')
            rgb = np.asarray(source.convert('RGB'))
        prepared = prepare_rgb(rgb, frame)
        del rgb
        Image.fromarray(prepared).save(run/'prepared.png')
        write_json(run/'preprocessing.json', dict(frame=frame.as_dict(), policy=state['policy'], source_sha256=before))
        preprocessing_seconds = time.perf_counter()-tick
        query, details = extract_features(prepared, state['feature_config'])
        write_npz(run/'features.npz', query)
        write_json(run/'extraction.json', details)
        tick = time.perf_counter()
        matching = match_candidates(query, state['reference'], state['frames'], frame.output_size_wh,
                                    state['reference_config']['descriptor'], state['policy'])
        if file_sha256(image) != before:
            raise ValueError('Original query bytes changed during prediction')
        result.update(matching, query_candidate_count=len(query['S']),
            extraction_status=details['status'], frame=frame.as_dict(), source_sha256=before,
            preprocessing_seconds=preprocessing_seconds,
            extraction_seconds=details['timings_seconds']['total'], matching_seconds=time.perf_counter()-tick,
            reference_universe_count=len(state['frames']), source_unchanged=True,
            boundary_limited_descriptors=details['boundary_limited_count'], zero_descriptors=details['zero_descriptor_count'])
    except Exception as exc:
        result.update(status='processing_error', prediction=None, ranked_galleries=[], error_type=type(exc).__name__, error=str(exc))
    result.update(total_seconds=time.perf_counter()-started, process_peak_rss_bytes=peak_rss_bytes())
    write_json(run/'prediction.json', result)
    return result


def prediction_tables(results):
    """Primary failures remain in both tables; diagnostics retain tie representatives."""
    gallery_rows, center_rows, all_rows, statuses = [], [], [], []
    for result in results:
        qid, status = result['query_id'], result['status']
        statuses.append(dict(query_id=qid, status=status, query_candidate_count=result.get('query_candidate_count', 0),
            minimum_tie_count=result.get('minimum_tie_count', 0), total_seconds=result['total_seconds'],
            reason=result.get('error', result.get('extraction_status', status))))
        diagnostics = []
        for row in result['ranked_galleries']:
            diagnostics.append(dict(query_id=qid, rank=row['rank'], gallery_id=row['gallery_id'],
                status=status, distance=row['distance'], query_local_candidate_id=row['query_local_candidate_id'],
                reference_candidate_id=row['reference_candidate_id'], reference_local_candidate_id=row['reference_local_candidate_id'],
                gallery_easting_m=row['gallery_center_utm'][0], gallery_northing_m=row['gallery_center_utm'][1],
                estimated_query_easting_m=row['estimated_query_center_utm'][0], estimated_query_northing_m=row['estimated_query_center_utm'][1]))
        all_rows.extend(diagnostics)
        if status != 'matched':
            gallery_rows.append(dict(query_id=qid, rank=1, status='failure', failure_reason=status))
            center_rows.append(dict(query_id=qid, rank=1, status='failure', failure_reason=status))
        else:
            gallery_rows.extend(diagnostics[:5])
            center_rows.append(dict(query_id=qid, rank=1, status='matched', easting_m=result['prediction'][0],
                northing_m=result['prediction'][1], matched_gallery_id=result['ranked_galleries'][0]['gallery_id']))
    return gallery_rows, center_rows, all_rows, statuses


def run_benchmark(dataset_root=DEFAULT_DATASET_ROOT, *, reference_run=REFERENCE_RUN,
                  policy_path=POLICY_PATH, workers=4, smoke=False, inference_only=False, output=None):
    started = time.perf_counter()
    root, reference_run = Path(dataset_root).resolve(strict=True), Path(reference_run).resolve(strict=True)
    if not all((root/name).is_dir() for name in ('gallery', 'queries', 'metadata')):
        raise ValueError('Existing dataset must contain gallery/, queries/ and metadata/')
    if isinstance(workers, bool) or not isinstance(workers, int) or not 1 <= workers <= 8:
        raise ValueError('workers must be in [1,8]')
    policy = load_policy(policy_path)
    inputs = read_query_inputs(root)
    if smoke:
        sectors = {}
        for item in inputs:
            sectors.setdefault(item.map_sector, item)
        if set(sectors) != {f'Map_{i}' for i in range(1, 5)}:
            raise ValueError('Smoke test requires all four sectors')
        inputs = list(sectors.values())
    run = Path(output).resolve() if output is not None else RUNS/('run_benchmark_'+uuid4().hex[:10])
    if not run.resolve().is_relative_to(RUNS.resolve()) or run.resolve() == RUNS.resolve():
        raise ValueError('Benchmark output must be a fresh subdirectory of experiment runs/')
    # Verify saved reference and freeze code/config before any query processing.
    reference, reference_manifest = load_reference_database(reference_run)
    if len(reference['S']) != 2491:
        raise ValueError('This benchmark requires the saved 2,491-descriptor Phase 3 database')
    del reference
    code_hashes = inference_code_hashes()
    reference_manifest_sha = file_sha256(reference_run/'manifest.json')
    query_manifest_sha = file_sha256(root/'metadata/queries.csv')
    run.mkdir(parents=True, exist_ok=False)
    (run/'logs').mkdir()
    write_json(run/'config.json', dict(schema='hcmut_feature4_benchmark_v1', policy=policy,
        policy_sha256=file_sha256(Path(policy_path)), dataset_root=str(root), reference_run=str(reference_run),
        reference_manifest_sha256=reference_manifest_sha, reference_descriptor_count=reference_manifest['descriptor_count'],
        query_manifest_sha256=query_manifest_sha, query_ids=[q.query_id for q in inputs],
        full_benchmark=not smoke, workers=workers, source_sha256=code_hashes,
        started_utc=datetime.now(timezone.utc).isoformat(), python=sys.version, platform=platform.platform(),
        command=sys.argv, calibration_selection='one fixed policy before inference; no localization-error optimization'))
    write_json(run/'query_inputs.json', [asdict(q) for q in inputs])
    write_json(run/'runtime_versions.json', {name: version(name) for name in ('numpy', 'scipy', 'scikit-image', 'Pillow', 'shapely')})
    for relative in code_hashes:
        snapshot = run/'source_snapshot'/relative
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        with snapshot.open('xb') as stream:
            stream.write((HERE.parents[1]/relative).read_bytes())
    results = []
    executor = ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
        initargs=(str(reference_run), str(root), str(run), policy)) if workers > 1 else None
    try:
        if executor:
            completed = executor.map(_process_query, inputs)
        else:
            _init_worker(str(reference_run), str(root), str(run), policy)
            completed = map(_process_query, inputs)
        with (run/'logs/progress.jsonl').open('x', encoding='utf-8') as log:
            for number, result in enumerate(completed, 1):
                results.append(result)
                event = dict(sequence=number, query_id=result['query_id'], status=result['status'],
                    candidates=result.get('query_candidate_count', 0), seconds=result['total_seconds'])
                log.write(json.dumps(event, sort_keys=True)+'\n')
                log.flush()
                print(f'{number}/{len(inputs)} {event["query_id"]}: {event["status"]}; '
                      f'{event["candidates"]} candidates; {event["seconds"]:.2f}s', flush=True)
    finally:
        if executor:
            executor.shutdown()
    gallery_rows, center_rows, diagnostics, statuses = prediction_tables(results)
    gallery_fields = ['query_id', 'rank', 'gallery_id', 'status', 'failure_reason', 'distance',
        'query_local_candidate_id', 'reference_candidate_id', 'reference_local_candidate_id',
        'gallery_easting_m', 'gallery_northing_m', 'estimated_query_easting_m', 'estimated_query_northing_m']
    write_csv(run/'gallery_predictions.csv', gallery_rows, gallery_fields)
    write_csv(run/'center_predictions.csv', center_rows,
        ['query_id', 'rank', 'status', 'failure_reason', 'easting_m', 'northing_m', 'matched_gallery_id'])
    write_csv(run/'gallery_rankings_diagnostic.csv', diagnostics, gallery_fields)
    write_csv(run/'query_status.csv', statuses,
        ['query_id', 'status', 'query_candidate_count', 'minimum_tie_count', 'total_seconds', 'reason'])
    if (inference_code_hashes() != code_hashes or file_sha256(reference_run/'manifest.json') != reference_manifest_sha
            or file_sha256(root/'metadata/queries.csv') != query_manifest_sha):
        raise ValueError('Source code, query metadata or reference manifest changed during inference')
    # Recheck every saved reference artifact after all queries; never rebuild it.
    load_reference_database(reference_run)
    prediction_artifacts = {p.relative_to(run).as_posix(): file_sha256(p)
        for p in sorted(run.rglob('*')) if p.is_file()}
    write_json(run/'prediction_manifest.json', dict(schema='hcmut_feature4_predictions_v1', complete=True,
        query_count=len(inputs), query_ids=[q.query_id for q in inputs], full_benchmark=not smoke,
        gallery_count=393, artifact_sha256=prediction_artifacts,
        ground_truth_positions_used_for_inference=False, reference_rebuilt=False))
    write_json(run/'inference_summary.json', dict(query_count=len(inputs),
        statuses=dict(Counter(r['status'] for r in results)), seconds=time.perf_counter()-started,
        max_worker_peak_rss_bytes=max(r['process_peak_rss_bytes'] or 0 for r in results),
        parent_peak_rss_bytes=peak_rss_bytes(), prepared_query_count=sum('frame' in r for r in results),
        reference_rebuilt=False, predictions_frozen_before_scoring=True))
    print(f'Frozen predictions: {run}', flush=True)
    if not smoke and not inference_only:
        from .evaluate_benchmark import evaluate_run
        evaluate_run(run, root)
    return run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset-root', type=Path, default=DEFAULT_DATASET_ROOT)
    parser.add_argument('--reference-run', type=Path, default=REFERENCE_RUN)
    parser.add_argument('--policy', type=Path, default=POLICY_PATH)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--smoke', action='store_true', help='first manifest query in each sector; no scoring')
    parser.add_argument('--inference-only', action='store_true', help='freeze predictions without scoring')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    run_benchmark(args.dataset_root, reference_run=args.reference_run, policy_path=args.policy,
                  workers=args.workers, smoke=args.smoke, inference_only=args.inference_only, output=args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
