"""Inspect scale/orientation evidence; retain only non-position query fields."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image

from .gallery_index import DEFAULT_DATASET_ROOT, file_sha256
from .reference_database import write_json

FIELDS = ('query_id', 'image_path', 'width_px', 'height_px', 'orientation',
          'relative_altitude_m', 'focal_length_mm', 'focal_length_35mm',
          'camera_heading_deg', 'gimbal_pitch_deg', 'gimbal_roll_deg', 'camera_model_exif')
RUNS = Path(__file__).resolve().parent/'runs'


def inspect_metadata(dataset_root=DEFAULT_DATASET_ROOT):
    """Read whitelist and image headers; never use/store camera GPS or gallery scores."""
    root = Path(dataset_root).resolve(strict=True)
    manifest = root/'metadata/queries.csv'
    rows = []
    with manifest.open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError('Query manifest lacks required scale/orientation evidence')
        for source in reader:
            row = {key: source[key] for key in FIELDS}
            image = (root/row['image_path']).resolve(strict=True)
            if not image.is_relative_to(root):
                raise ValueError('Query image path escapes dataset')
            with Image.open(image) as rgb:
                if rgb.size != (int(row['width_px']), int(row['height_px'])) or int(row['orientation']) != 1:
                    raise ValueError('Query dimensions or EXIF orientation unsupported')
                exif = rgb.getexif().get_ifd(34665)
                # These EXIF tags would permit a sensor pitch estimate if present.
                row['focal_plane_resolution_present'] = all(tag in exif for tag in (41486, 41487, 41488))
            rows.append(row)
    if len(rows) != 112 or len({r['query_id'] for r in rows}) != 112:
        raise ValueError('Expected all 112 unique V2 queries')
    ranges = {}
    for key in ('relative_altitude_m', 'focal_length_mm', 'focal_length_35mm', 'camera_heading_deg', 'gimbal_pitch_deg', 'gimbal_roll_deg'):
        values = np.array([float(r[key]) for r in rows])
        if not np.isfinite(values).all():
            raise ValueError(f'Non-finite {key}')
        ranges[key] = dict(min=float(values.min()), median=float(np.median(values)), max=float(values.max()))
    return dict(schema='hcmut_feature4_query_preprocessing_evidence_v1', query_count=len(rows),
        allowed_fields=list(FIELDS), ranges=ranges, queries=rows,
        calibrated_gsd_available=False, verified_grid_heading_available=False,
        preprocessing_readiness='requires explicit source GSD and heading calibration',
        unresolved=['Active sensor width/pixel pitch is not supplied in the manifest.',
                    'Relative altitude is above takeoff, not established height above the imaged plane.',
                    '35mm-equivalent focal length does not establish active 16:9 sensor dimensions.',
                    'DJI yaw true/magnetic/grid reference and camera-top alignment are unverified.',
                    'No GPS-based convergence correction or image registration is inferred.'],
        query_positions_used=False, localization_run=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset-root', type=Path, default=DEFAULT_DATASET_ROOT)
    args = parser.parse_args(argv)
    report = inspect_metadata(args.dataset_root)
    run = RUNS/('run_phase3_metadata_'+uuid4().hex[:10])
    run.mkdir(parents=True, exist_ok=False)
    write_json(run/'query_metadata.json', report)
    print(f'Inspected {report["query_count"]} query headers; calibration gaps recorded: {run}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
