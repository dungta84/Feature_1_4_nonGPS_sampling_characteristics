"""Versioned, checked raw two-block descriptor storage; pixel coordinates only."""
import csv

import numpy as np

from experiments.algorithm_1.common import (
    ROOT, load_source, long_path, read_json, sha256, write_json,
)
from experiments.algorithm_1.common import CANDIDATE_SOURCE as SOURCE, descriptor_config, validate_config

CONFIG = descriptor_config()
DEFAULT_CACHE = ('experiments/algorithm_1/testing/phase_06_descriptor/runs/trials/'
                 'run_20261018_100213_853199/tau_60_R60')
ARRAYS = ('candidate_ids', 'centers_px', 'W_geom', 'W_app', 'S')


def validate_arrays(arrays):
    if any(k not in arrays for k in ARRAYS):
        raise ValueError('Missing descriptor arrays')
    ids = np.asarray(arrays['candidate_ids'])
    n = len(ids) if ids.ndim == 1 else 0
    if (not n or ids.dtype.kind not in 'iu' or len(set(ids.tolist())) != n
            or (ids < 0).any()):
        raise ValueError('Candidate IDs must be unique nonnegative integers')
    for key, shape in [('centers_px', (n, 2)), ('W_geom', (n, 64)),
                       ('W_app', (n, 64)), ('S', (n, 128))]:
        a = np.asarray(arrays[key])
        if a.shape != shape or a.dtype.kind not in 'fiu' or not np.isfinite(a).all():
            raise ValueError(f'Invalid {key} shape or values')
    if (arrays['W_geom'] < 0).any() or (arrays['W_app'] < 0).any():
        raise ValueError('Example fields require nonnegative integrals')
    if not np.array_equal(arrays['S'], np.c_[arrays['W_geom'], arrays['W_app']]):
        raise ValueError('S must concatenate geometric then appearance blocks')


def load_cached(cache=DEFAULT_CACHE):
    """Verify cached descriptors against audited tau-60 coordinates and image."""
    cache = long_path(ROOT/cache)
    meta = read_json(cache/'metadata.json')
    config = meta.get('config') or descriptor_config(meta['tau_s_px'], meta['radius_px'])
    validate_config(config)
    expected = dict(tau_s_px=config['tau_s_px'], radius_px=config['radius_px'],
                    ring_edges_px=config['ring_edges_px'], radial_bins=4, angular_sectors=16,
                    pixel_area_px2=1, normalized=False)
    if any(meta.get(k) != v for k, v in expected.items()):
        raise ValueError('Cached descriptor configuration mismatch')
    rgb, records, _, provenance = load_source(dict(source_run=meta.get('candidate_source', SOURCE),
                                                  tau_s_px=config['tau_s_px']))
    with np.load(cache/'descriptors.npz', allow_pickle=False) as f:
        arrays = {k: f[k] for k in ARRAYS}
    validate_arrays(arrays)
    if (arrays['candidate_ids'].tolist() != [r['candidate_id'] for r in records]
            or not np.array_equal(arrays['centers_px'], [r['center_px'] for r in records])):
        raise ValueError('Cached candidates disagree with authoritative tau-60 source')
    if sha256(ROOT/meta['reference_image']) != meta['image_sha256']:
        raise ValueError('Reference image hash mismatch')
    with (cache/'candidates.csv').open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    if ([int(r['candidate_id']) for r in rows] != arrays['candidate_ids'].tolist()
            or not np.array_equal([[float(r['x_px']), float(r['y_px'])] for r in rows], arrays['centers_px'])):
        raise ValueError('Cached CSV/NPZ mismatch')
    for name in ('metadata.json', 'descriptors.npz', 'candidates.csv'):
        provenance[str(cache/name)] = sha256(cache/name)
    return rgb, records, arrays, meta, provenance


def write_database(folder, arrays, metadata, records):
    """A final metadata manifest is the completion marker; never overwrite."""
    validate_arrays(arrays)
    validate_config(metadata.get('config'))
    config = metadata['config']
    if len(records) != len(arrays['candidate_ids']):
        raise ValueError('Metadata/configuration mismatch')
    folder = long_path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(folder/'reference_descriptors.npz', **arrays)
    with (folder/'reference_candidates.csv').open('x', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['candidate_id', 'reference_image_id', 'x_ref', 'y_ref', 'candidate_type',
                         'tau_s', 'descriptor_radius', 'georeferenced'])
        for i, center, record in zip(arrays['candidate_ids'], arrays['centers_px'], records):
            if int(i) != record['candidate_id'] or list(center) != record['center_px']:
                raise ValueError('Record order/coordinates mismatch')
            writer.writerow([int(i), metadata['reference_image_id'], *center,
                             record['source_properties']['candidate_type'], config['tau_s_px'], config['radius_px'], False])
    meta = dict(metadata, schema_version=1, complete=True, count=len(records),
                dimension=128, candidate_order=arrays['candidate_ids'].tolist(),
                georeferenced=False, coordinate_units='pixels', crs=None,
                candidate_records=records)
    meta['artifact_sha256'] = {name: sha256(folder/name) for name in
                               ('reference_descriptors.npz', 'reference_candidates.csv')}
    write_json(folder/'metadata.json', meta)
    return load_database(folder)


def load_database(folder, expected_config=None):
    folder = long_path(folder)
    meta = read_json(folder/'metadata.json')
    if (meta.get('schema_version') != 1 or meta.get('complete') is not True
            or meta.get('dimension') != 128
            or meta.get('georeferenced') is not False or meta.get('coordinate_units') != 'pixels'
            or meta.get('crs') is not None):
        raise ValueError('Invalid database metadata')
    validate_config(meta.get('config'))
    if expected_config is not None and meta['config'] != expected_config:
        raise ValueError('Reference/query configuration mismatch')
    for name in ('reference_descriptors.npz', 'reference_candidates.csv'):
        if sha256(folder/name) != meta.get('artifact_sha256', {}).get(name):
            raise ValueError('Incomplete or corrupted database artifact')
    with np.load(folder/'reference_descriptors.npz', allow_pickle=False) as f:
        arrays = {k: f[k] for k in ARRAYS}
    validate_arrays(arrays)
    image_size = meta.get('image_size_wh')
    if (not isinstance(image_size, list) or len(image_size) != 2
            or any(not isinstance(v, int) or v <= 0 for v in image_size)
            or (arrays['centers_px'] < 0).any() or (arrays['centers_px'] >= image_size).any()
            or not isinstance(meta.get('reference_image_id'), str) or not meta['reference_image_id']):
        raise ValueError('Invalid reference image metadata/coordinates')
    if (meta['count'] != len(arrays['candidate_ids'])
            or meta['candidate_order'] != arrays['candidate_ids'].tolist()):
        raise ValueError('Database ordering/count mismatch')
    with (folder/'reference_candidates.csv').open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    if (len(rows) != meta['count'] or len(meta['candidate_records']) != meta['count']):
        raise ValueError('CSV/record count mismatch')
    for row, record, i, center in zip(rows, meta['candidate_records'], arrays['candidate_ids'], arrays['centers_px']):
        if (int(row['candidate_id']) != int(i) or record['candidate_id'] != int(i)
                or [float(row['x_ref']), float(row['y_ref'])] != center.tolist()
                or record['center_px'] != center.tolist()
                or row['reference_image_id'] != meta['reference_image_id']
                or row['candidate_type'] != record['source_properties']['candidate_type']
                or float(row['tau_s']) != meta['config']['tau_s_px']
                or float(row['descriptor_radius']) != meta['config']['radius_px']
                or row['georeferenced'] != 'False'):
            raise ValueError('CSV metadata/mapping mismatch')
    return arrays, meta
