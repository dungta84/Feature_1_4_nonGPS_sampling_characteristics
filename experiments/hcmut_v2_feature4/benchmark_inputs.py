"""Typed, position-free inference inputs and one fixed exploratory calibration."""
from __future__ import annotations

import csv
from dataclasses import dataclass
import json
from pathlib import Path
import re

import numpy as np

POLICY_PATH = Path(__file__).resolve().parent/'configs/benchmark_exploratory_v1.json'
POSITION_FIELDS = frozenset(('latitude', 'longitude', 'easting_m', 'northing_m', 'xmp_latitude', 'xmp_longitude'))


def load_policy(path=POLICY_PATH):
    policy = json.loads(Path(path).read_text(encoding='utf-8'))
    required = json.loads(POLICY_PATH.read_text(encoding='utf-8'))
    if set(policy) != set(required) or policy['schema'] != required['schema']:
        raise ValueError('Unsupported benchmark policy schema')
    for key in ('gsd_policy', 'heading_policy', 'tie_policy', 'gallery_ranking', 'center_policy', 'scientific_status'):
        if policy[key] != required[key]:
            raise ValueError(f'Unsupported {key}')
    for key in ('equivalent_horizontal_width_mm', 'target_gsd_m_per_px', 'lambda_g', 'lambda_a'):
        if isinstance(policy[key], bool) or not np.isfinite(policy[key]) or policy[key] <= 0:
            raise ValueError(f'Invalid positive policy value {key}')
    for key in ('top_k', 'query_chunk', 'reference_chunk'):
        if isinstance(policy[key], bool) or not isinstance(policy[key], int) or policy[key] < 1:
            raise ValueError(f'Invalid positive integer {key}')
    if policy['top_k'] != 5:
        raise ValueError('Frozen benchmark exports Top-5')
    return policy


@dataclass(frozen=True)
class QueryInput:
    """Whitelist: geographic query target coordinates cannot enter this type."""
    query_id: str
    image_path: str
    map_sector: str
    width_px: int
    height_px: int
    orientation: int
    relative_altitude_m: float
    focal_length_35mm: float
    camera_heading_deg: float
    gimbal_pitch_deg: float
    gimbal_roll_deg: float
    source_sha256: str

    @classmethod
    def from_row(cls, row):
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', row['query_id']):
            raise ValueError('Unsafe or empty query ID')
        def number(key):
            try:
                return float(row[key])
            except (ValueError, TypeError):
                return float('nan')
        def integer(key):
            try:
                return int(row[key])
            except (ValueError, TypeError):
                return 0
        return cls(row['query_id'], row['image_path'], row['map_sector'],
                   integer('width_px'), integer('height_px'), integer('orientation'),
                   number('relative_altitude_m'), number('focal_length_35mm'),
                   number('camera_heading_deg'), number('gimbal_pitch_deg'),
                   number('gimbal_roll_deg'), row['output_sha256'])

    def frame_parameters(self, policy):
        values = [self.relative_altitude_m, self.focal_length_35mm, self.camera_heading_deg,
                  self.gimbal_pitch_deg, self.gimbal_roll_deg]
        if not np.isfinite(values).all() or min(self.width_px, self.height_px) <= 0:
            raise ValueError('Non-finite/invalid camera metadata')
        if self.relative_altitude_m <= 0 or self.focal_length_35mm <= 0 or self.orientation != 1:
            raise ValueError('Invalid scale inputs or unsupported EXIF orientation')
        if abs(self.gimbal_pitch_deg+90) > 5 or abs(self.gimbal_roll_deg) > 5:
            raise ValueError('Near-nadir exploratory model requires pitch/roll within 5 degrees')
        gsd = self.relative_altitude_m*policy['equivalent_horizontal_width_mm']/(self.focal_length_35mm*self.width_px)
        return dict(source_size_wh=(self.width_px, self.height_px), source_gsd_m_per_px=gsd,
                    target_gsd_m_per_px=policy['target_gsd_m_per_px'], heading_deg=self.camera_heading_deg)


def read_query_inputs(dataset_root, *, expected_count=112):
    """Read only the whitelist into inference objects; preserve every stable ID.

    Position columns in the CSV are ignored. Camera value errors are retained
    per-query as inference failures; structural/duplicate-ID errors fail closed.
    """
    path = Path(dataset_root)/'metadata/queries.csv'
    with path.open(newline='', encoding='utf-8-sig') as stream:
        rows = [QueryInput.from_row(row) for row in csv.DictReader(stream)]
    if len(rows) != expected_count or len({q.query_id for q in rows}) != expected_count:
        raise ValueError(f'Expected exactly {expected_count} distinct query IDs')
    return rows
