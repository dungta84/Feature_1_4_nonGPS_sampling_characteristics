"""Offline gallery feature preparation only. No query, matching or scoring input."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import ctypes
from dataclasses import asdict
from importlib.metadata import version
import json
from pathlib import Path
import time
from uuid import uuid4

import numpy as np
from PIL import Image

from .features import FeatureConfig, extract_features
from .gallery_index import DEFAULT_DATASET_ROOT, GalleryIndex, file_sha256
from .reference_database import load_reference_database, validate_arrays, write_json, write_npz

HERE = Path(__file__).resolve().parent
RUNS = HERE/'runs'


def peak_rss_bytes():
    """Windows native process peak working set, including NumPy/GEOS allocations."""
    class Counters(ctypes.Structure):
        _fields_ = [('cb', ctypes.c_ulong), ('PageFaultCount', ctypes.c_ulong)] + [
            (name, ctypes.c_size_t) for name in ('PeakWorkingSetSize', 'WorkingSetSize',
            'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage',
            'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage')]
    if not hasattr(ctypes, 'windll'):
        return None
    values = Counters()
    values.cb = ctypes.sizeof(values)
    handle = ctypes.windll.kernel32.GetCurrentProcess
    handle.restype = ctypes.c_void_p
    call = ctypes.windll.psapi.GetProcessMemoryInfo
    call.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
    return int(values.PeakWorkingSetSize) if call(handle(), ctypes.byref(values), values.cb) else None


def source_provenance():
    root = HERE.parents[1]
    paths = [HERE/'features.py', HERE/'reference_database.py', HERE/'build_reference.py',
             HERE/'gallery_index.py', HERE/'georeference.py']
    paths += [root/p for p in [
        'python/gvd_uav/image_io.py', 'python/gvd_uav/canopy_regions.py',
        'python/gvd_uav/uav_localization.py', 'experiments/algo_1/common.py',
        'experiments/algo_1/04_gvd/code/geometry.py',
        'experiments/algo_1/05_candidates/code/hull_distance_candidates.py',
        'experiments/algo_1/05_candidates/code/filter_candidates.py',
        'experiments/algo_1/06_descriptor/code/descriptor.py',
        'experiments/algo_1/06_descriptor/code/bins.py']]
    return {p.relative_to(root).as_posix(): file_sha256(p) for p in paths}


def _process_gallery(arguments):
    dataset_root, frame, config = arguments
    image = Path(dataset_root)/frame['image_path']
    tick = time.perf_counter()
    try:
        before = file_sha256(image)
        if before != frame['source_metadata'].get('output_sha256'):
            raise ValueError('Source gallery SHA-256 disagrees with dataset manifest')
        with Image.open(image) as source:
            rgb = np.asarray(source.convert('RGB'))
        arrays, detail = extract_features(rgb, config)
        if file_sha256(image) != before:
            raise ValueError('Source gallery changed during extraction')
        detail.update(gallery_id=frame['gallery_id'], source_sha256=before, input_unchanged=True)
    except Exception as exc:
        arrays = None
        detail = dict(gallery_id=frame['gallery_id'], status='error', descriptor_count=0,
                      error_type=type(exc).__name__, error=str(exc),
                      rejection_counts={'gallery_processing_error': 1})
    detail.update(elapsed_seconds=time.perf_counter()-tick, process_peak_rss_bytes=peak_rss_bytes())
    return arrays, detail


def build_reference(dataset_root=DEFAULT_DATASET_ROOT, *, config=FeatureConfig(), limit=None, output=None, workers=1):
    started = time.perf_counter()
    index = GalleryIndex.load(dataset_root)
    if isinstance(workers, bool) or not isinstance(workers, int) or not 1 <= workers <= 16:
        raise ValueError('workers must be an integer in [1,16]')
    records = list(index.values())
    if limit is not None:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= len(records):
            raise ValueError('limit must be a positive gallery count')
        records = records[:limit]  # fixed manifest order, no queries or results
    for record in records:
        a, b, _, d, e, _ = record.transform.affine
        if (b != 0 or d != 0 or not np.allclose([a, -e], config.gsd_m_per_px, rtol=0, atol=1e-12)):
            raise ValueError('Reference GSD/north-up affine disagrees with extraction configuration')
    run = Path(output).resolve() if output is not None else RUNS/('run_phase3_'+uuid4().hex[:10])
    if not run.resolve().is_relative_to(RUNS.resolve()) or run.resolve() == RUNS.resolve():
        raise ValueError('Reference outputs must be in a fresh directory under this experiment runs/')
    run.mkdir(parents=True, exist_ok=False)
    (run/'galleries').mkdir()
    sources = source_provenance()
    write_json(run/'config.json', dict(schema='hcmut_feature4_config_v1', **config.as_dict(),
        source_sha256=sources, versions={p: version(p) for p in ('numpy', 'scipy', 'scikit-image', 'Pillow', 'shapely')},
        gallery_selection='all manifest rows' if limit is None else f'first {limit} manifest rows; smoke only',
        query_inputs_used=False, matching_executed=False, workers=workers))
    write_json(run/'gallery_index.json', index.as_dict())
    collected, reports, rejection_counts = [], [], Counter()
    arguments = [(str(index.dataset_root), r.as_dict(), config) for r in records]
    executor = ProcessPoolExecutor(max_workers=workers) if workers > 1 else None
    try:
        results = executor.map(_process_gallery, arguments) if executor else map(_process_gallery, arguments)
        # Executor.map preserves manifest order despite independent worker completion.
        for number, (record, (arrays, detail)) in enumerate(zip(records, results), 1):
            if arrays is not None:
                arrays['centers_utm'] = record.feature4_to_utm(arrays['centers_px'])
                arrays['gallery_ids'] = np.full(len(arrays['local_candidate_ids']), record.gallery_id)
                write_npz(run/'galleries'/f'{record.gallery_id}.npz', arrays)
                collected.append(arrays)
            write_json(run/'galleries'/f'{record.gallery_id}.json', detail)
            reports.append(detail)
            rejection_counts.update(detail.get('rejection_counts', {}))
            print(f'{number}/{len(records)} {record.gallery_id}: {detail["status"]}; '
                  f'{detail["descriptor_count"]} descriptors; {detail["elapsed_seconds"]:.2f}s', flush=True)
    finally:
        if executor:
            executor.shutdown()
    if collected:
        arrays = {key: np.concatenate([a[key] for a in collected]) for key in collected[0]}
    else:
        from .features import empty_arrays
        arrays = dict(empty_arrays(), gallery_ids=np.empty(0, dtype='<U1'), centers_utm=np.empty((0, 2)))
    arrays['candidate_ids'] = np.arange(len(arrays['local_candidate_ids']), dtype=np.int64)
    validate_arrays(arrays, index.as_dict())
    write_npz(run/'database.npz', arrays)
    identities = {}
    for gid, ident, xy in zip(arrays['gallery_ids'], arrays['local_candidate_ids'], arrays['centers_utm']):
        identities.setdefault(tuple(xy), []).append([str(gid), int(ident)])
    duplicate_groups = [dict(utm=list(xy), source_identities=ids) for xy, ids in identities.items() if len(ids) > 1]
    write_json(run/'overlap_duplicates.json', dict(policy='retain all identities; exact-coordinate groups only; no snapping', groups=duplicate_groups))
    statuses = Counter(r['status'] for r in reports)
    summary = dict(schema='hcmut_feature4_reference_summary_v1', requested_gallery_count=len(records),
        processed_gallery_count=len(reports), statuses=dict(statuses),
        descriptor_count=len(arrays['candidate_ids']), raw_candidate_count=sum(r.get('raw_candidate_count', 0) for r in reports),
        selected_candidate_count=sum(r.get('selected_candidate_count', 0) for r in reports),
        boundary_limited_count=int(arrays['boundary_limited'].sum()),
        zero_descriptor_count=int(np.count_nonzero(~np.any(arrays['S'], axis=1))),
        rejection_counts=dict(rejection_counts), exact_overlap_duplicate_groups=len(duplicate_groups),
        matching_executed=False, query_gps_used=False, full_v2_gallery_build=limit is None,
        seconds=time.perf_counter()-started, parent_peak_rss_bytes=peak_rss_bytes(), workers=workers,
        max_worker_peak_rss_bytes=max((r['process_peak_rss_bytes'] or 0 for r in reports), default=0),
        all_input_hashes_verified=statuses.get('error', 0) == 0)
    write_json(run/'summary.json', summary)
    if file_sha256(index.metadata_path) != index.metadata_sha256 or source_provenance() != sources:
        raise ValueError('Source code or gallery metadata changed during build; run remains incomplete')
    artifacts = {p.relative_to(run).as_posix(): file_sha256(p) for p in sorted(run.rglob('*')) if p.is_file()}
    write_json(run/'manifest.json', dict(schema='hcmut_feature4_reference_v1', complete=True,
        descriptor_count=len(arrays['candidate_ids']), gallery_count=len(records),
        gallery_processing_errors=statuses.get('error', 0), artifact_sha256=artifacts))
    load_reference_database(run)
    print(f'Database: {run}; {summary["descriptor_count"]} descriptors; statuses={dict(statuses)}', flush=True)
    return run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset-root', type=Path, default=DEFAULT_DATASET_ROOT)
    parser.add_argument('--limit', type=int, help='first N galleries, smoke test only')
    parser.add_argument('--output', type=Path, help='fresh directory under experiments/hcmut_v2_feature4/runs/')
    parser.add_argument('--workers', type=int, default=1, help='independent CPU processes; manifest order is preserved')
    args = parser.parse_args(argv)
    run = build_reference(args.dataset_root, limit=args.limit, output=args.output, workers=args.workers)
    summary = json.loads((run/'summary.json').read_text(encoding='utf-8'))
    return 2 if summary['statuses'].get('error', 0) else 0


if __name__ == '__main__':
    raise SystemExit(main())
