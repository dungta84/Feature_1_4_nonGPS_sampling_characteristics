"""Read-only, fail-closed gallery metadata index; never reads query metadata."""
from __future__ import annotations

from collections.abc import Iterator, Mapping
import csv
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
from types import MappingProxyType
from typing import Any

import numpy as np
from numpy.typing import ArrayLike
from PIL import Image
from shapely import wkt
from shapely.geometry import Polygon

from .georeference import Coordinates, PixelUTMTransform

DEFAULT_DATASET_ROOT = Path(__file__).resolve().parents[2].parent / 'Dataset/HCMUT_DenseUAV_Eval_V2'
CRS = 'EPSG:32648'
METADATA_ATOL_M = 1e-8
REQUIRED_COLUMNS = frozenset({
    'gallery_id', 'image_path', 'width_px', 'height_px', 'easting_m', 'northing_m',
    'crs', 'crop_width_m', 'crop_height_m', 'pixel_size_m', 'orientation',
    'utm_left', 'utm_bottom', 'utm_right', 'utm_top', 'footprint_wkt',
    'output_transform_json',
})


def file_sha256(path: Path) -> str:
    """Hash a source read-only in bounded chunks, without a whole-file buffer."""
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def _number(row: Mapping[str, str], key: str, *, positive: bool = False) -> float:
    value = float(row[key])
    if not np.isfinite(value) or (positive and value <= 0):
        raise ValueError(f'{key} must be finite' + (' and positive' if positive else ''))
    return value


def _dimension(row: Mapping[str, str], key: str) -> int:
    value = int(row[key])
    if value <= 0:
        raise ValueError(f'{key} must be a positive integer')
    return value


def _image_path(root: Path, relative: str) -> Path:
    # Manifest paths are portable POSIX relative paths; reject Windows drives,
    # traversal and symlink escapes, even on a non-Windows reader.
    path = PurePosixPath(relative)
    if (not relative or '\\' in relative or path.is_absolute()
            or PureWindowsPath(relative).drive or '..' in path.parts
            or path.as_posix() != relative):
        raise ValueError('image_path must be a normalized relative POSIX path')
    resolved = (root / relative).resolve(strict=True)
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ValueError('image_path must identify a file inside the dataset root')
    return resolved


@dataclass(frozen=True)
class GalleryRecord:
    """One gallery's original local frame and independently supplied UTM frame.

    Dimensions are (width,height); bounds are (left,bottom,right,top) metres.
    source_metadata preserves every original CSV field, including source raster,
    native offsets, coverage, resampling and image hashes when supplied.
    """

    gallery_id: str
    image_path: str
    width_px: int
    height_px: int
    center_utm: tuple[float, float]
    bounds_utm: tuple[float, float, float, float]
    footprint_wkt: str
    crs: str
    transform: PixelUTMTransform
    source_metadata: Mapping[str, str]
    metadata_row: int

    def feature4_to_utm(self, centers_px: ArrayLike) -> Coordinates:
        """Point or batch of LL Feature 4 coordinates -> UTM, without deduplication."""
        return self.transform.lower_left_to_utm(centers_px, image_height=self.height_px)

    def utm_to_feature4(self, positions_utm: ArrayLike) -> Coordinates:
        """Point or batch of UTM coordinates -> LL Feature 4 coordinates."""
        return self.transform.utm_to_lower_left(positions_utm, image_height=self.height_px)

    def as_dict(self) -> dict[str, Any]:
        """JSON-compatible sidecar; does not alter Feature 4's pixel database schema."""
        return dict(gallery_id=self.gallery_id, image_path=self.image_path,
                    image_size_wh=[self.width_px, self.height_px], crs=self.crs,
                    center_utm=list(self.center_utm), bounds_utm=list(self.bounds_utm),
                    footprint_wkt=self.footprint_wkt,
                    pixel_to_utm_affine=list(self.transform.affine),
                    utm_to_pixel_affine=list(self.transform.inverse_affine),
                    metadata_row=self.metadata_row, source_metadata=dict(self.source_metadata))


def _record(row: dict[str, str], row_number: int, root: Path,
            validate_images: bool) -> GalleryRecord:
    if None in row or any(value is None for value in row.values()):
        raise ValueError('CSV row has extra or missing fields')
    if any(not row[key].strip() for key in REQUIRED_COLUMNS):
        raise ValueError('Required metadata field is empty')
    gallery_id = row['gallery_id']
    if gallery_id != gallery_id.strip():
        raise ValueError('gallery_id must not contain surrounding whitespace')
    crs = row['crs'].strip().upper()
    if crs != CRS:
        raise ValueError(f'Unsupported CRS {row["crs"]!r}; expected {CRS}; no reprojection is performed')
    width, height = (_dimension(row, key) for key in ('width_px', 'height_px'))
    center = tuple(_number(row, key) for key in ('easting_m', 'northing_m'))
    bounds = tuple(_number(row, key) for key in ('utm_left', 'utm_bottom', 'utm_right', 'utm_top'))
    if bounds[0] >= bounds[2] or bounds[1] >= bounds[3]:
        raise ValueError('UTM footprint bounds must have positive width and height')
    transform = PixelUTMTransform(json.loads(row['output_transform_json']))
    # All spatial assertions use absolute metre tolerances, never relative UTM
    # tolerances that could conceal metre-scale offsets at million-metre northings.
    def close(actual: ArrayLike, expected: ArrayLike, label: str) -> None:
        if not np.allclose(actual, expected, rtol=0, atol=METADATA_ATOL_M):
            raise ValueError(f'{label} disagrees with output_transform_json')

    close(transform.upper_left_to_utm([width / 2, height / 2]), center, 'Gallery center')
    corners = transform.upper_left_to_utm([[0, 0], [width, 0], [width, height], [0, height]])
    polygon = Polygon(corners)
    footprint = wkt.loads(row['footprint_wkt'])
    if (footprint.geom_type != 'Polygon' or footprint.is_empty or not footprint.is_valid
            or len(footprint.interiors) != 0):
        raise ValueError('footprint_wkt must be a valid nonempty polygon without holes')
    if footprint.exterior.hausdorff_distance(polygon.exterior) > METADATA_ATOL_M:
        raise ValueError('footprint_wkt disagrees with affine pixel-edge corners')
    close(polygon.bounds, bounds, 'UTM bounds')
    close(footprint.bounds, bounds, 'WKT bounds')
    side_lengths = np.linalg.norm(corners[[1, 3]] - corners[0], axis=1)
    close(side_lengths, [_number(row, key, positive=True)
                         for key in ('crop_width_m', 'crop_height_m')], 'Footprint dimensions')
    scale = _number(row, 'pixel_size_m', positive=True)
    close(side_lengths / [width, height], [scale, scale], 'Pixel size')
    orientation = row['orientation']
    if orientation == 'UTM grid north-up':
        a, b, _, d, e, _ = transform.affine
        if a <= 0 or e >= 0 or b != 0 or d != 0:
            raise ValueError('North-up orientation contradicts affine axis directions')
    elif orientation != 'affine':
        raise ValueError(f'Unsupported orientation {orientation!r}; use north-up or explicit affine')
    image = _image_path(root, row['image_path'])
    if validate_images:
        with Image.open(image) as source:
            if source.size != (width, height) or source.mode != 'RGB' or source.format != 'PNG':
                raise ValueError('Gallery PNG header dimensions/mode disagree with metadata')
    return GalleryRecord(gallery_id, row['image_path'], width, height, center, bounds,
                         row['footprint_wkt'], crs, transform, MappingProxyType(dict(row)), row_number)


class GalleryIndex(Mapping[str, GalleryRecord]):
    """Immutable ID lookup; no coordinate merging, queries, or candidate selection."""

    def __init__(self, records: Mapping[str, GalleryRecord], dataset_root: Path,
                 metadata_path: Path, metadata_sha256: str, images_validated: bool):
        self._records = MappingProxyType(dict(records))
        self.dataset_root = dataset_root
        self.metadata_path = metadata_path
        self.metadata_sha256 = metadata_sha256
        self.images_validated = images_validated

    @classmethod
    def load(cls, dataset_root: str | Path = DEFAULT_DATASET_ROOT, *,
             expected_count: int | None = 393, validate_images: bool = True) -> GalleryIndex:
        """Validate every row of metadata/gallery.csv; malformed rows raise with context.

        Default count is the frozen V2 count. Set expected_count=None for another
        explicitly supplied reference manifest. Paths always exist and stay in
        dataset_root; validate_images additionally checks RGB PNG headers, not
        a full decoded-image/hash audit. Only EPSG:32648 is supported here.
        """
        if (expected_count is not None and (isinstance(expected_count, bool)
                or not isinstance(expected_count, int) or expected_count <= 0)):
            raise ValueError('expected_count must be a positive integer or None')
        root = Path(dataset_root).resolve(strict=True)
        metadata = root / 'metadata/gallery.csv'
        before = file_sha256(metadata)
        records: dict[str, GalleryRecord] = {}
        with metadata.open(newline='', encoding='utf-8-sig') as stream:
            reader = csv.DictReader(stream)
            columns = reader.fieldnames or []
            missing = REQUIRED_COLUMNS - set(columns)
            if missing or len(columns) != len(set(columns)):
                raise ValueError(f'Invalid gallery CSV header; missing={sorted(missing)} or duplicate columns')
            for row in reader:
                # DictReader skips blank lines; all actual records are validated.
                number = reader.line_num
                try:
                    record = _record(row, number, root, validate_images)
                    if record.gallery_id in records:
                        raise ValueError(f'Duplicate gallery ID {record.gallery_id!r}')
                    records[record.gallery_id] = record
                except Exception as exc:
                    raise ValueError(f'{metadata}, row {number}, gallery {row.get("gallery_id")!r}: {exc}') from exc
        if not records or (expected_count is not None and len(records) != expected_count):
            raise ValueError(f'Gallery count {len(records)} disagrees with expected {expected_count}')
        if file_sha256(metadata) != before:
            raise ValueError('Gallery metadata changed while loading')
        return cls(records, root, metadata, before, validate_images)

    def __getitem__(self, gallery_id: str) -> GalleryRecord:
        return self._records[gallery_id]

    def __iter__(self) -> Iterator[str]:
        return iter(self._records)

    def __len__(self) -> int:
        return len(self._records)

    def candidates_to_utm(self, gallery_id: str, centers_px: ArrayLike) -> Coordinates:
        """Convert LL centers from one gallery; original IDs/order remain caller-owned."""
        return self[gallery_id].feature4_to_utm(centers_px)

    def utm_to_candidates(self, gallery_id: str, positions_utm: ArrayLike) -> Coordinates:
        """Convert UTM positions to the named gallery's LL frame."""
        return self[gallery_id].utm_to_feature4(positions_utm)

    def as_dict(self) -> dict[str, Any]:
        return dict(schema='hcmut_v2_gallery_georeference_v1', crs=CRS,
                    dataset_root=str(self.dataset_root), metadata_path=str(self.metadata_path),
                    metadata_sha256=self.metadata_sha256, gallery_count=len(self),
                    image_headers_validated=self.images_validated,
                    coordinate_conventions=dict(upper_left='continuous pixel edges; u right, v down',
                        feature4='continuous pixel edges; x right, y up; UL=(x,H-y)',
                        pixel_center='UL=(col+.5,row+.5); LL=(col+.5,H-row-.5)',
                        affine_order='[a,b,c,d,e,f]; E=a*u+b*v+c; N=d*u+e*v+f'),
                    galleries=[record.as_dict() for record in self.values()])
