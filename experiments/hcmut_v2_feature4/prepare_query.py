"""Prepare one query using explicit externally justified GSD and grid heading."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image

from .gallery_index import DEFAULT_DATASET_ROOT, file_sha256
from .preprocessing import QueryFrame, prepare_rgb
from .reference_database import write_json

RUNS = Path(__file__).resolve().parent/'runs'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset-root', type=Path, default=DEFAULT_DATASET_ROOT)
    parser.add_argument('--query-id', required=True)
    parser.add_argument('--source-gsd', required=True, type=float, help='metres/source pixel; independently established')
    parser.add_argument('--grid-heading', required=True, type=float, help='clockwise from UTM grid north to image top')
    parser.add_argument('--calibration-note', required=True, help='source/method for the explicit scale and heading')
    args = parser.parse_args(argv)
    if not args.calibration_note.strip():
        parser.error('A calibration provenance note is required')
    root = args.dataset_root.resolve(strict=True)
    with (root/'metadata/queries.csv').open(newline='', encoding='utf-8-sig') as stream:
        # Position fields are neither selected nor used in preprocessing.
        matches = [{key: row[key] for key in ('query_id', 'image_path', 'width_px', 'height_px', 'orientation', 'output_sha256')}
                   for row in csv.DictReader(stream) if row['query_id'] == args.query_id]
    if len(matches) != 1:
        raise ValueError('Query ID must select exactly one manifest image')
    row = matches[0]
    image = (root/row['image_path']).resolve(strict=True)
    if not image.is_relative_to(root) or int(row['orientation']) != 1:
        raise ValueError('Query path or EXIF orientation unsupported')
    before = file_sha256(image)
    if before != row['output_sha256']:
        raise ValueError('Query source hash mismatch')
    frame = QueryFrame((int(row['width_px']), int(row['height_px'])), args.source_gsd, .1953125, args.grid_heading)
    with Image.open(image) as source:
        rgb = np.asarray(source.convert('RGB'))
    prepared = prepare_rgb(rgb, frame)
    if file_sha256(image) != before:
        raise ValueError('Query source changed during preprocessing')
    run = RUNS/('run_phase3_query_'+uuid4().hex[:10])
    run.mkdir(parents=True, exist_ok=False)
    Image.fromarray(prepared).save(run/'query.png')
    write_json(run/'preprocessing.json', dict(query_id=args.query_id, source_image_path=row['image_path'],
        source_sha256=before, output_sha256=file_sha256(run/'query.png'), frame=frame.as_dict(),
        calibration_note=args.calibration_note, calibration_independently_verified_by_adapter=False,
        query_gps_used=False, features_extracted=False, localization_run=False))
    print(f'Prepared query only: {run}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
