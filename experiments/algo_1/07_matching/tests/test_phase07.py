import json
from importlib import import_module

import numpy as np
import pytest

from experiments.algo_1.common import paper_example_fields
CONFIG = import_module('experiments.algo_1.07_matching.code.reference_database').CONFIG
load_cached = import_module('experiments.algo_1.07_matching.code.reference_database').load_cached
load_database = import_module('experiments.algo_1.07_matching.code.reference_database').load_database
validate_arrays = import_module('experiments.algo_1.07_matching.code.reference_database').validate_arrays
write_database = import_module('experiments.algo_1.07_matching.code.reference_database').write_database
compute_query = import_module('experiments.algo_1.07_matching.code.query_crop').compute_query
crop_coordinates = import_module('experiments.algo_1.07_matching.code.query_crop').crop_coordinates
inside_crop = import_module('experiments.algo_1.07_matching.code.query_crop').inside_crop
select_crop = import_module('experiments.algo_1.07_matching.code.query_crop').select_crop
weighted_distances = import_module('experiments.algo_1.07_matching.code.weighted_matching').weighted_distances


@pytest.fixture(scope='module')
def cached():
    return load_cached()


def test_cached_candidates_and_config(cached):
    rgb, records, arrays, meta, hashes = cached
    assert rgb.shape == (1095, 876, 3)
    assert len(records) == 41
    assert meta['raw_candidate_count'] == 171
    assert meta['tau_s_px'] == meta['radius_px'] == 60
    assert arrays['candidate_ids'].tolist() == [r['candidate_id'] for r in records]
    np.testing.assert_array_equal(arrays['centers_px'], [r['center_px'] for r in records])
    assert all(r['source_properties']['valid'] and r['source_properties']['retained'] for r in records)
    assert hashes


def test_missing_cache(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_cached(tmp_path/'missing')


def test_missing_candidate_file(cached, tmp_path):
    from experiments.algo_1.common import load_source
    (tmp_path/'metrics').mkdir()
    (tmp_path/'metrics/summary.json').write_text(json.dumps(dict(
        method='Connected Components + Original Medoid', geometry='unchanged convex hulls, no EDT')))
    with pytest.raises(FileNotFoundError):
        load_source(dict(source_run=str(tmp_path), tau_s_px=60))


def test_crop_deterministic_exactly_three_full_disks(cached):
    rgb, _, a, _, _ = cached
    selected = select_crop(a['centers_px'], a['candidate_ids'], rgb.shape)
    assert selected == select_crop(a['centers_px'], a['candidate_ids'], rgb.shape)
    assert selected['rect'] == [458, 421, 233, 299]
    assert selected['candidate_ids'] == [96, 105, 115]
    mask = inside_crop(a['centers_px'], len(rgb), selected['rect'])
    assert mask.sum() == 3
    local = crop_coordinates(a['centers_px'][mask], len(rgb), selected['rect'])
    assert ((local >= 60) & (local+60 < [233, 299])).all()


def test_coordinate_axes_roundtrip():
    ref = np.array([[100.25, 175.75]])
    rect = [20, 30, 200, 100]
    local = crop_coordinates(ref, 300, rect)
    np.testing.assert_array_equal(local, [[80.25, 5.75]])
    assert 100-local[0, 1] == (300-ref[0, 1])-30
    np.testing.assert_array_equal(local+[20, 170], ref)


@pytest.mark.parametrize('centers', [[], [[100, 100], [200, 200]], [[1, 1], [2, 2], [3, 3]]])
def test_no_valid_crop(centers):
    xy = np.array(centers, dtype=float).reshape(-1, 2)
    with pytest.raises(ValueError, match='No rectangle'):
        select_crop(xy, np.arange(len(xy)), (300, 300))


def test_crop_full_reference_and_repeat(cached):
    rgb, _, a, _, _ = cached
    sel = select_crop(a['centers_px'], a['candidate_ids'], rgb.shape)
    l, t, w, h = sel['rect']
    points = a['centers_px'][sel['indices']]
    phi, g = paper_example_fields(rgb)
    cp, cg = paper_example_fields(rgb[t:t+h, l:l+w])
    full = compute_query(points, phi, g, CONFIG)
    crop = compute_query(crop_coordinates(points, len(rgb), sel['rect']), cp, cg, CONFIG)
    repeat = compute_query(crop_coordinates(points, len(rgb), sel['rect']), cp, cg, CONFIG)
    for k in full:
        assert crop[k].shape == (3, 128 if k == 'S' else 64)
        assert np.isfinite(crop[k]).all()
        np.testing.assert_array_equal(full[k], crop[k])
        np.testing.assert_array_equal(full[k], a[k][sel['indices']])
        np.testing.assert_array_equal(crop[k], repeat[k])
    np.testing.assert_array_equal(crop['S'], np.c_[crop['W_geom'], crop['W_app']])


def make_database(cached, folder):
    rgb, records, a, meta, provenance = cached
    return write_database(folder, a, dict(config=CONFIG, reference_image_id=meta['reference_image'],
                                         image_size_wh=[876, 1095], provenance=provenance), records)


def test_database_roundtrip(cached, tmp_path):
    original = cached[2]
    loaded, meta = make_database(cached, tmp_path/'db')
    for key in original:
        np.testing.assert_array_equal(loaded[key], original[key])
    assert meta['count'] == 41 and meta['dimension'] == 128
    assert not meta['georeferenced'] and meta['crs'] is None
    load_database(tmp_path/'db', CONFIG)
    with pytest.raises(FileExistsError):
        make_database(cached, tmp_path/'db')


@pytest.mark.parametrize('key,value', [('count', 40), ('dimension', 64), ('complete', False),
                                      ('config', {}), ('candidate_order', [999]),
                                      ('georeferenced', True), ('coordinate_units', 'metres'),
                                      ('image_size_wh', [1, 1]), ('reference_image_id', '')])
def test_invalid_metadata(cached, tmp_path, key, value):
    folder = tmp_path/'db'
    make_database(cached, folder)
    p = folder/'metadata.json'
    meta = json.loads(p.read_text())
    meta[key] = value
    p.write_text(json.dumps(meta))
    with pytest.raises(ValueError):
        load_database(folder)


@pytest.mark.parametrize('missing', ['metadata.json', 'reference_candidates.csv', 'reference_descriptors.npz'])
def test_partial_database(cached, tmp_path, missing):
    folder = tmp_path/'db'
    make_database(cached, folder)
    (folder/missing).unlink()
    with pytest.raises(FileNotFoundError):
        load_database(folder)


@pytest.mark.parametrize('artifact', ['reference_candidates.csv', 'reference_descriptors.npz'])
def test_corrupted_database(cached, tmp_path, artifact):
    folder = tmp_path/'db'
    make_database(cached, folder)
    with (folder/artifact).open('ab') as f:
        f.write(b'corrupted')
    with pytest.raises(ValueError, match='corrupted'):
        load_database(folder)


@pytest.mark.parametrize('fault', ['shape', 'nan', 'inf', 'duplicate', 'concat', 'negative', 'id_shape'])
def test_invalid_arrays(cached, fault):
    arrays = {k: v.copy() for k, v in cached[2].items()}
    if fault == 'shape': arrays['W_geom'] = arrays['W_geom'][:, :63]
    if fault == 'nan': arrays['W_geom'][0, 0] = np.nan
    if fault == 'inf': arrays['W_app'][0, 0] = np.inf
    if fault == 'duplicate': arrays['candidate_ids'][1] = arrays['candidate_ids'][0]
    if fault == 'concat': arrays['S'][0, 0] += 1
    if fault == 'negative': arrays['W_geom'][0, 0] = -1
    if fault == 'id_shape': arrays['candidate_ids'] = arrays['candidate_ids'][:, None]
    with pytest.raises(ValueError): validate_arrays(arrays)


@pytest.mark.parametrize('phi,g', [(None, np.ones((4, 4))), (np.ones((4, 4)), None),
                                  (np.ones((4, 4)), np.ones((3, 4)))])
def test_missing_or_invalid_fields(phi, g):
    with pytest.raises(ValueError): compute_query([[2, 2]], phi, g, CONFIG)


def test_config_mismatch(cached, tmp_path):
    make_database(cached, tmp_path/'db')
    bad = dict(CONFIG, radius_px=80)  # inconsistent with its R60 ring edges
    with pytest.raises(ValueError): load_database(tmp_path/'db', bad)
    with pytest.raises(ValueError): compute_query([[1, 1]], np.ones((2, 2)), np.ones((2, 2)), bad)


def test_explicit_weighted_metric():
    q = dict(W_geom=np.zeros((1, 64)), W_app=np.zeros((1, 64)))
    r = dict(W_geom=np.ones((2, 64)), W_app=np.full((2, 64), 2.))
    result = weighted_distances(q, r, lambda_g=2, lambda_a=3,
                                query_config=CONFIG, reference_config=CONFIG)
    np.testing.assert_array_equal(result, np.full((1, 2), np.sqrt(2*64+3*4*64)))
    with pytest.raises(TypeError): weighted_distances(q, r, query_config=CONFIG, reference_config=CONFIG)
    for invalid in [0, -1, np.nan, np.inf, True]:
        with pytest.raises(ValueError):
            weighted_distances(q, r, lambda_g=invalid, lambda_a=1, query_config=CONFIG, reference_config=CONFIG)
    with pytest.raises(ValueError):
        weighted_distances(q, r, lambda_g=1, lambda_a=1, query_config={}, reference_config=CONFIG)
