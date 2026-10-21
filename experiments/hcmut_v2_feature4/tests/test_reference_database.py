"""Portable deterministic database storage, source identities and UTM validation."""
import json

import numpy as np
import pytest

from experiments.hcmut_v2_feature4.gallery_index import file_sha256
from experiments.hcmut_v2_feature4.reference_database import (
    load_reference_database, validate_arrays, write_json, write_npz,
)


def example():
    arrays = dict(candidate_ids=np.arange(2, dtype=np.int64), gallery_ids=np.array(['a', 'b']),
        local_candidate_ids=np.array([7, 7], dtype=np.int64), centers_px=np.array([[256., 256.], [256., 256.]]),
        centers_utm=np.array([[681320., 1191100.], [681320., 1191100.]]),
        W_geom=np.ones((2, 64)), W_app=np.full((2, 64), .5), boundary_limited=np.array([False, False]))
    arrays['S'] = np.c_[arrays['W_geom'], arrays['W_app']]
    galleries = dict(galleries=[dict(gallery_id=gid, image_size_wh=[512, 512],
        pixel_to_utm_affine=[.1953125, 0, 681270, 0, -.1953125, 1191150]) for gid in ['a', 'b']])
    return arrays, galleries


def write_example(folder, arrays, galleries):
    folder.mkdir()
    write_npz(folder/'database.npz', arrays)
    write_json(folder/'gallery_index.json', galleries)
    write_json(folder/'config.json', dict(normalized=False, pixel_area_px2=1))
    write_json(folder/'summary.json', dict(descriptor_count=len(arrays['candidate_ids'])))
    write_json(folder/'manifest.json', dict(schema='hcmut_feature4_reference_v1', complete=True,
        descriptor_count=len(arrays['candidate_ids']), artifact_sha256={p.name: file_sha256(p) for p in folder.iterdir()}))


def test_deterministic_serialization_and_reload_without_source_images(tmp_path):
    arrays, galleries = example()
    write_example(tmp_path/'first', arrays, galleries)
    write_example(tmp_path/'second', arrays, galleries)
    assert (tmp_path/'first/database.npz').read_bytes() == (tmp_path/'second/database.npz').read_bytes()
    loaded, metadata = load_reference_database(tmp_path/'first')
    assert metadata['complete']
    for key in arrays:
        np.testing.assert_array_equal(loaded[key], arrays[key])
    # Exact geographic duplicates retain both gallery/local identities.
    assert len(loaded['candidate_ids']) == 2
    assert list(zip(loaded['gallery_ids'], loaded['local_candidate_ids'])) == [('a', 7), ('b', 7)]


def test_empty_database_can_be_loaded(tmp_path):
    arrays, galleries = example()
    arrays = {key: value[:0] for key, value in arrays.items()}
    write_example(tmp_path/'empty', arrays, galleries)
    loaded, _ = load_reference_database(tmp_path/'empty')
    assert loaded['S'].shape == (0, 128)


@pytest.mark.parametrize('field', ['centers_utm', 'S', 'candidate_ids', 'local_candidate_ids'])
def test_corrupt_arrays_rejected(field):
    arrays, galleries = example()
    if field == 'centers_utm':
        arrays[field][0, 0] += 1
    elif field == 'S':
        arrays[field][0, 0] = np.nan
    elif field == 'candidate_ids':
        arrays[field][1] = 0
    else:
        arrays['gallery_ids'][1] = 'a'  # duplicate source identity
    with pytest.raises(ValueError):
        validate_arrays(arrays, galleries)


def test_tampered_and_incomplete_database_fail_closed(tmp_path):
    arrays, galleries = example()
    write_example(tmp_path/'database', arrays, galleries)
    (tmp_path/'database/config.json').write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='checksum'):
        load_reference_database(tmp_path/'database')
    manifest_path = tmp_path/'database/manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    manifest['complete'] = False
    manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
    with pytest.raises(ValueError, match='incomplete'):
        load_reference_database(tmp_path/'database')
