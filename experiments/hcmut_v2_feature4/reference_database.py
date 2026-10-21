"""Deterministic raw-128D reference serialization, independent of source images."""
from __future__ import annotations

from io import BytesIO
import json
from pathlib import Path
import zipfile

import numpy as np

from .gallery_index import file_sha256
from .georeference import PixelUTMTransform

ARRAY_NAMES = ('candidate_ids', 'gallery_ids', 'local_candidate_ids', 'centers_px',
               'centers_utm', 'W_geom', 'W_app', 'S', 'boundary_limited')


def json_safe(value):
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_safe(item) for item in value]
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def write_json(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(json_safe(value), stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def write_npz(path, arrays):
    """Sorted NPY members, no pickle, fixed ZIP date/attributes for repeatable bytes."""
    with Path(path).open('xb') as stream, zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(arrays):
            buffer = BytesIO()
            np.lib.format.write_array(buffer, np.asarray(arrays[name]), allow_pickle=False)
            member = zipfile.ZipInfo(name+'.npy', date_time=(1980, 1, 1, 0, 0, 0))
            member.compress_type = zipfile.ZIP_DEFLATED
            member.create_system = 0
            archive.writestr(member, buffer.getvalue())


def validate_arrays(arrays, galleries):
    if set(arrays) != set(ARRAY_NAMES):
        raise ValueError('Database has missing or unexpected array columns')
    n = len(arrays['candidate_ids'])
    shapes = dict(candidate_ids=(n,), gallery_ids=(n,), local_candidate_ids=(n,),
                  centers_px=(n, 2), centers_utm=(n, 2), W_geom=(n, 64), W_app=(n, 64),
                  S=(n, 128), boundary_limited=(n,))
    for key, shape in shapes.items():
        a = arrays[key]
        if a.shape != shape or a.dtype.hasobject:
            raise ValueError(f'Invalid {key} shape/dtype')
        if key in ('candidate_ids', 'local_candidate_ids'):
            if a.dtype != np.dtype('int64') or (a < 0).any():
                raise ValueError(f'Invalid {key}')
        elif key == 'gallery_ids':
            if a.dtype.kind != 'U':
                raise ValueError('Gallery IDs must be Unicode strings without pickle')
        elif key == 'boundary_limited':
            if a.dtype != np.dtype('bool'):
                raise ValueError('Invalid boundary flags')
        elif a.dtype != np.dtype('float64') or not np.isfinite(a).all():
            raise ValueError(f'Invalid finite float64 {key}')
    if not np.array_equal(arrays['candidate_ids'], np.arange(n, dtype=np.int64)):
        raise ValueError('Global candidate row/ID order mismatch')
    if (arrays['W_geom'] < 0).any() or (arrays['W_app'] < 0).any() or not np.array_equal(arrays['S'], np.c_[arrays['W_geom'], arrays['W_app']]):
        raise ValueError('Invalid raw S=[W_geom,W_app]')
    identities = list(zip(arrays['gallery_ids'].tolist(), arrays['local_candidate_ids'].tolist()))
    if len(set(identities)) != n:
        raise ValueError('Duplicate source (gallery_id,local_candidate_id) identity')
    frames = {g['gallery_id']: g for g in galleries['galleries']}
    for gallery_id in np.unique(arrays['gallery_ids']):
        if gallery_id not in frames:
            raise ValueError('Unknown gallery in reference database')
        frame = frames[gallery_id]
        rows = arrays['gallery_ids'] == gallery_id
        pixels = arrays['centers_px'][rows]
        size = frame['image_size_wh']
        if (pixels < 0).any() or (pixels >= size).any():
            raise ValueError('Candidate outside original gallery pixel frame')
        expected = PixelUTMTransform(tuple(frame['pixel_to_utm_affine'])).lower_left_to_utm(pixels, image_height=size[1])
        if not np.allclose(expected, arrays['centers_utm'][rows], rtol=0, atol=1e-8):
            raise ValueError('Candidate UTM mapping disagrees with gallery affine')


def load_reference_database(folder):
    """Load/validate a completed Phase 3 database without opening the dataset.

    Returns (arrays, manifest). Matching can consume W_geom/W_app and unique
    candidate_ids; gallery_ids/local_candidate_ids preserve source identities.
    """
    folder = Path(folder)
    manifest = json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('schema') != 'hcmut_feature4_reference_v1' or manifest.get('complete') is not True:
        raise ValueError('Unsupported or incomplete reference database')
    for relative, digest in manifest['artifact_sha256'].items():
        path = (folder/relative).resolve()
        if not path.is_relative_to(folder.resolve()) or file_sha256(path) != digest:
            raise ValueError(f'Database artifact checksum mismatch: {relative}')
    for required in ('database.npz', 'gallery_index.json', 'config.json', 'summary.json'):
        if required not in manifest['artifact_sha256']:
            raise ValueError('Database manifest omits required artifact')
    with np.load(folder/'database.npz', allow_pickle=False) as saved:
        arrays = {key: saved[key] for key in saved.files}
    galleries = json.loads((folder/'gallery_index.json').read_text(encoding='utf-8'))
    validate_arrays(arrays, galleries)
    if len(arrays['candidate_ids']) != manifest['descriptor_count']:
        raise ValueError('Descriptor count mismatch')
    return arrays, manifest
