"""Verify a saved reference database and optionally compare original extraction."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
from uuid import uuid4

import numpy as np

from .gallery_index import file_sha256
from .reference_database import load_reference_database, write_json

RUNS = Path(__file__).resolve().parent/'runs'


def verify_reference(reference_run, *, compare_run=None, compare_original=False):
    source = Path(reference_run).resolve(strict=True)
    arrays, manifest = load_reference_database(source)
    config = json.loads((source/'config.json').read_text(encoding='utf-8'))
    summary = json.loads((source/'summary.json').read_text(encoding='utf-8'))
    reports = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((source/'galleries').glob('*.json'))]
    if len(reports) != manifest['gallery_count'] or sum(r['descriptor_count'] for r in reports) != len(arrays['S']):
        raise ValueError('Per-gallery reports do not account for the database')
    seed_rejections = Counter()
    for report in reports:
        for grid in report.get('candidate_search_passes', []):
            seed_rejections.update(grid['rejection_counts'])
    run = RUNS/('run_phase3_verification_'+uuid4().hex[:10])
    run.mkdir(parents=True, exist_ok=False)
    result = dict(status='passed', reference_run=str(source), descriptor_count=len(arrays['S']),
        gallery_report_count=len(reports), seed_attempt_rejection_counts=dict(seed_rejections),
        candidate_rejection_counts=summary['rejection_counts'],
        database_npz_bytes=(source/'database.npz').stat().st_size,
        complete_bundle_bytes=sum(p.stat().st_size for p in source.rglob('*') if p.is_file()),
        artifact_count=len(manifest['artifact_sha256']), query_positions_used=False,
        localization_executed=False)
    if compare_run is not None:
        other = Path(compare_run).resolve(strict=True)
        _, previous = load_reference_database(other)
        compared = []
        for relative in previous['artifact_sha256']:
            if relative.startswith('galleries/') and relative.endswith('.npz'):
                if file_sha256(other/relative) != file_sha256(source/relative):
                    raise ValueError(f'Non-deterministic extraction/serialization: {relative}')
                compared.append(relative)
        result['bitwise_identical_shards_against_run'] = dict(run=str(other), count=len(compared))
    if compare_original:
        # Reference-only original entrypoint; no localization or query images.
        from experiments.algo_1.run_pipeline import run_pipeline
        from gvd_uav.image_io import SegmentationParams
        index = json.loads((source/'gallery_index.json').read_text(encoding='utf-8'))
        gallery_id = str(arrays['gallery_ids'][0]) if len(arrays['S']) else None
        if gallery_id is None:
            raise ValueError('Need one nonempty gallery for extraction equivalence check')
        frame = next(row for row in index['galleries'] if row['gallery_id'] == gallery_id)
        original = run_pipeline(dict(image=str(Path(index['dataset_root'])/frame['image_path']),
            tau_values_px=[config['tau_s_px']], radii_px=[config['radius_px']],
            gsd_m_per_px=config['gsd_m_per_px'], steps_px=config['steps_px'], figures=False, audit=False,
            segmentation=asdict(SegmentationParams(veg_feature='lab', region_mode='crowns'))),
            output=run/'original_pipeline')
        path = original/f'06_descriptor/tau_{config["tau_s_px"]:g}/R_{config["radius_px"]:g}/descriptors.npz'
        selected = arrays['gallery_ids'] == gallery_id
        with np.load(path, allow_pickle=False) as expected:
            np.testing.assert_array_equal(arrays['local_candidate_ids'][selected], expected['candidate_ids'])
            for key in ('centers_px', 'W_geom', 'W_app', 'S'):
                np.testing.assert_array_equal(arrays[key][selected], expected[key])
        result['original_pipeline_equivalence'] = dict(gallery_id=gallery_id,
            descriptor_count=int(selected.sum()), arrays_bitwise_equal=True)
    write_json(run/'verification.json', result)
    print(json.dumps(result, indent=2))
    print(f'Verification report: {run}')
    return run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-run', type=Path, required=True)
    parser.add_argument('--compare-run', type=Path)
    parser.add_argument('--compare-original', action='store_true')
    args = parser.parse_args(argv)
    verify_reference(args.reference_run, compare_run=args.compare_run, compare_original=args.compare_original)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
