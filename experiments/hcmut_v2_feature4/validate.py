"""Validate the 393 reference frames and save evidence; no localization or query GPS."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from uuid import uuid4

import numpy as np

from .gallery_index import DEFAULT_DATASET_ROOT, GalleryIndex, METADATA_ATOL_M

RUNS = Path(__file__).resolve().parent / 'runs'


def validate_v2(index: GalleryIndex) -> dict:
    """Check frozen V2 dimensions, footprint, center, inverse and shared frames.

    Numeric limits concern coordinate arithmetic, not ground-truth accuracy:
    1e-8 metres and 1e-8 pixels (absolute, rtol=0).
    """
    if len(index) != 393:
        raise ValueError('V2 requires exactly 393 gallery records')
    centers, pixels, utm_errors = [], [], []
    for record in index.values():
        if (record.width_px, record.height_px) != (512, 512):
            raise ValueError(f'{record.gallery_id}: expected 512x512 V2 gallery')
        if record.source_metadata['orientation'] != 'UTM grid north-up':
            raise ValueError(f'{record.gallery_id}: expected V2 north-up orientation')
        left, bottom, right, top = record.bounds_utm
        if not np.allclose([right-left, top-bottom], [100, 100], rtol=0, atol=METADATA_ATOL_M):
            raise ValueError(f'{record.gallery_id}: expected 100x100 metre V2 footprint')
        points = np.array([[0, 0], [512, 0], [512, 512], [0, 512], [256, 256],
                           [.5, .5], [123.25, 456.75]], dtype=np.float64)
        expected_corners = np.array([[left, top], [right, top], [right, bottom], [left, bottom]])
        positions = record.transform.upper_left_to_utm(points)
        np.testing.assert_allclose(positions[:4], expected_corners, rtol=0, atol=METADATA_ATOL_M)
        np.testing.assert_allclose(positions[4], record.center_utm, rtol=0, atol=METADATA_ATOL_M)
        # Both origins must describe the same geographic pixel centers/edges.
        lower = np.column_stack((points[:, 0], 512-points[:, 1]))
        np.testing.assert_allclose(record.feature4_to_utm(lower), positions, rtol=0, atol=METADATA_ATOL_M)
        restored = record.transform.utm_to_upper_left(positions)
        pixels.append(float(np.max(np.abs(restored-points))))
        utm_errors.append(float(np.max(np.abs(record.transform.upper_left_to_utm(restored)-positions))))
        centers.append(float(np.max(np.abs(positions[4]-record.center_utm))))
    if max(pixels) > 1e-8 or max(utm_errors) > METADATA_ATOL_M:
        raise ValueError('V2 coordinate round trip exceeds arithmetic tolerance')

    by_center = {r.center_utm: r for r in index.values()}
    if len(by_center) != len(index):
        raise ValueError('Frozen V2 gallery contains duplicate centers (no deduplication applied)')
    pairs, shared_error, overlap_example = 0, 0., None
    for first in index.values():
        east, north = first.center_utm
        for neighbor in ((east+20, north), (east, north+20)):
            if neighbor not in by_center:
                continue
            second = by_center[neighbor]
            shared = (np.array(first.center_utm)+second.center_utm)/2
            # Analytic LL coordinates are independent of the inverse implementation.
            local_first = 256+(shared-first.center_utm)/.1953125
            local_second = 256+(shared-second.center_utm)/.1953125
            a, b = first.feature4_to_utm(local_first), second.feature4_to_utm(local_second)
            error = float(np.max(np.abs(a-b)))
            np.testing.assert_allclose(a, shared, rtol=0, atol=METADATA_ATOL_M)
            np.testing.assert_allclose(b, shared, rtol=0, atol=METADATA_ATOL_M)
            pairs += 1
            shared_error = max(shared_error, error)
            if overlap_example is None:
                overlap_example = dict(gallery_ids=[first.gallery_id, second.gallery_id],
                    feature4_pixels=[local_first.tolist(), local_second.tolist()],
                    shared_utm=shared.tolist(), maximum_disagreement_m=error)
    if not pairs:
        raise ValueError('No adjacent 20 metre gallery pair found')
    first = next(iter(index.values()))
    candidate = np.array([123.25, 456.75])
    position = first.feature4_to_utm(candidate)
    return dict(status='passed', scope='Phase 2 gallery coordinate arithmetic and metadata only',
                gallery_count=len(index), crs='EPSG:32648',
                tolerances=dict(absolute_m=METADATA_ATOL_M, absolute_px=1e-8, relative=0),
                max_center_error_m=max(centers), max_roundtrip_error_px=max(pixels),
                max_roundtrip_error_m=max(utm_errors), adjacent_pairs_checked=pairs,
                max_overlap_disagreement_m=shared_error, overlap_example=overlap_example,
                example=dict(gallery_id=first.gallery_id, affine=list(first.transform.affine),
                    upper_left_center_px=[256, 256], center_utm=list(first.center_utm),
                    feature4_candidate_px=candidate.tolist(), candidate_utm=position.tolist(),
                    inverse_feature4_px=first.utm_to_feature4(position).tolist()),
                metadata_sha256=index.metadata_sha256,
                image_headers_validated=index.images_validated,
                ground_truth_accuracy_validated=False,
                limitations=['No surveyed map accuracy or cross-date registration validation.',
                             'No query GPS, GSD/heading estimation, descriptors or inference.',
                             'Conversions require coordinates in the original gallery frame.'])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset-root', type=Path, default=DEFAULT_DATASET_ROOT)
    args = parser.parse_args(argv)
    # Finish validation before creating a report directory; never write to dataset.
    index = GalleryIndex.load(args.dataset_root)
    report = validate_v2(index)
    run = RUNS / ('run_phase2_' + uuid4().hex[:10])
    run.mkdir(parents=True, exist_ok=False)
    for name, content in (('gallery_index.json', index.as_dict()), ('validation.json', report)):
        with (run/name).open('x', encoding='utf-8') as stream:
            json.dump(content, stream, indent=2, allow_nan=False)
            stream.write('\n')
    print(f'Validated {len(index)} galleries; {report["adjacent_pairs_checked"]} adjacent pairs.')
    print(f'Output: {run}')
    print(json.dumps(report['example'], indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
