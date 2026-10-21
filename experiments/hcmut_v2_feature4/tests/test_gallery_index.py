"""Synthetic malformed metadata and complete, mandatory real V2 gallery checks."""
import csv
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image
import pytest

from experiments.hcmut_v2_feature4.gallery_index import (
    DEFAULT_DATASET_ROOT, GalleryIndex, file_sha256,
)
from experiments.hcmut_v2_feature4.validate import validate_v2


def synthetic_row(gallery_id='first', east=681320, north=1191100):
    left, bottom, right, top = east-50, north-50, east+50, north+50
    return dict(gallery_id=gallery_id, image_path=f'gallery/{gallery_id}.png',
        width_px='512', height_px='512', easting_m=str(east), northing_m=str(north),
        crs='EPSG:32648', crop_width_m='100', crop_height_m='100', pixel_size_m=str(100/512),
        orientation='UTM grid north-up', utm_left=str(left), utm_bottom=str(bottom),
        utm_right=str(right), utm_top=str(top),
        footprint_wkt=f'POLYGON (({left} {bottom}, {right} {bottom}, {right} {top}, {left} {top}, {left} {bottom}))',
        output_transform_json=json.dumps([100/512, 0, left, 0, -100/512, top]),
        source_raster='original.png', arbitrary_provenance='preserve this field')


def write_dataset(root, rows, *, columns=None, image_size=(512, 512)):
    (root/'metadata').mkdir(parents=True, exist_ok=True)
    (root/'gallery').mkdir(exist_ok=True)
    for row in rows:
        # Never use possibly malformed test image_path as a write target.
        Image.new('RGB', image_size).save(root/'gallery'/f'{row["gallery_id"]}.png', format='PNG')
    with (root/'metadata/gallery.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns or list(rows[0]), extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def test_metadata_index_preserves_frames_provenance_and_source_bytes(tmp_path):
    rows = [synthetic_row(), synthetic_row('second', east=681340)]
    write_dataset(tmp_path, rows)
    paths = [tmp_path/'metadata/gallery.csv', tmp_path/'gallery/first.png', tmp_path/'gallery/second.png']
    before = {p: file_sha256(p) for p in paths}
    index = GalleryIndex.load(tmp_path, expected_count=2)
    assert list(index) == ['first', 'second']
    first = index['first']
    assert first.image_path == 'gallery/first.png'
    assert first.source_metadata['arbitrary_provenance'] == 'preserve this field'
    assert first.metadata_row == 2 and index['second'].metadata_row == 3
    assert first.source_metadata['source_raster'] == 'original.png'
    with pytest.raises(TypeError):
        first.source_metadata['source_raster'] = 'changed'
    np.testing.assert_array_equal(index.candidates_to_utm('first', [[256, 256]]), [[681320, 1191100]])
    np.testing.assert_array_equal(index.utm_to_candidates('first', [[681320, 1191100]]), [[256, 256]])
    # Shared location; 20m = 102.4px, not 20px. Keep both local candidate IDs.
    first_local, second_local = [307.2, 256], [204.8, 256]
    np.testing.assert_allclose(index.candidates_to_utm('first', first_local), [681330, 1191100], rtol=0, atol=1e-8)
    np.testing.assert_allclose(index.candidates_to_utm('second', second_local), [681330, 1191100], rtol=0, atol=1e-8)
    encoded = json.loads(json.dumps(index.as_dict(), allow_nan=False))
    assert encoded['metadata_sha256'] == before[paths[0]]
    assert len(encoded['galleries'][0]['utm_to_pixel_affine']) == 6
    assert all(file_sha256(p) == digest for p, digest in before.items())
    with pytest.raises(KeyError):
        index.candidates_to_utm('unknown', [256, 256])


@pytest.mark.parametrize('changes', [
    {'easting_m': 'nan'}, {'northing_m': 'inf'}, {'easting_m': '681321'},
    {'crs': 'EPSG:4326'}, {'width_px': '0'}, {'height_px': '512.5'},
    {'image_path': '../outside.png'}, {'image_path': '/outside.png'},
    {'image_path': 'C:/outside.png'}, {'image_path': 'gallery/missing.png'},
    {'output_transform_json': '[0,0,0,0,0,0]'}, {'output_transform_json': '[1,2]'},
    {'output_transform_json': 'not json'}, {'output_transform_json': '[0.1953125,0,681271,0,-0.1953125,1191150]'},
    {'footprint_wkt': 'POINT (0 0)'}, {'footprint_wkt': 'POLYGON EMPTY'},
    {'utm_right': '681371'}, {'pixel_size_m': '.1'}, {'crop_width_m': '99'},
    {'orientation': 'unknown'}, {'gallery_id': ' first '}, {'gallery_id': ''},
])
def test_malformed_record_is_rejected_with_row_context(tmp_path, changes):
    row = dict(synthetic_row(), **changes)
    write_dataset(tmp_path, [row])
    with pytest.raises(ValueError, match='row 2'):
        GalleryIndex.load(tmp_path, expected_count=1)


def test_duplicate_id_missing_columns_and_wrong_count_fail(tmp_path):
    write_dataset(tmp_path, [synthetic_row(), synthetic_row()])
    with pytest.raises(ValueError, match='Duplicate gallery ID'):
        GalleryIndex.load(tmp_path, expected_count=2)
    row = synthetic_row()
    write_dataset(tmp_path, [row], columns=[k for k in row if k != 'output_transform_json'])
    with pytest.raises(ValueError, match='header'):
        GalleryIndex.load(tmp_path, expected_count=1)
    write_dataset(tmp_path, [row])
    with pytest.raises(ValueError, match='count'):
        GalleryIndex.load(tmp_path)


def test_image_header_must_match_metadata(tmp_path):
    write_dataset(tmp_path, [synthetic_row()], image_size=(511, 512))
    with pytest.raises(ValueError, match='header dimensions'):
        GalleryIndex.load(tmp_path, expected_count=1)


def test_valid_metadata_affine_is_authoritative_not_nominal_512_formula(tmp_path):
    row = synthetic_row()
    # A 256x128 image with a 64x32m footprint at .25m/px is a valid affine,
    # although it isn't the frozen V2 profile. The generic reader honors it.
    row.update(width_px='256', height_px='128', crop_width_m='64', crop_height_m='32',
        pixel_size_m='.25', utm_left='681288', utm_bottom='1191084',
        utm_right='681352', utm_top='1191116',
        footprint_wkt='POLYGON ((681288 1191084, 681352 1191084, 681352 1191116, 681288 1191116, 681288 1191084))',
        output_transform_json='[0.25,0,681288,0,-0.25,1191116]')
    write_dataset(tmp_path, [row], image_size=(256, 128))
    record = GalleryIndex.load(tmp_path, expected_count=1)['first']
    np.testing.assert_array_equal(record.transform.upper_left_to_utm([128, 64]), [681320, 1191100])
    np.testing.assert_array_equal(record.feature4_to_utm([0, 0]), [681288, 1191084])


def test_rotated_affine_is_supported_only_with_consistent_orientation(tmp_path):
    row = synthetic_row()
    row.update(orientation='affine',
               output_transform_json='[0,-0.1953125,681370,0.1953125,0,1191050]')
    write_dataset(tmp_path, [row])
    record = GalleryIndex.load(tmp_path, expected_count=1)['first']
    np.testing.assert_array_equal(record.transform.upper_left_to_utm([0, 0]), [681370, 1191050])
    np.testing.assert_array_equal(record.feature4_to_utm([256, 256]), [681320, 1191100])
    row['orientation'] = 'UTM grid north-up'
    write_dataset(tmp_path, [row])
    with pytest.raises(ValueError, match='North-up orientation'):
        GalleryIndex.load(tmp_path, expected_count=1)


def test_duplicate_columns_and_extra_fields_are_not_silently_discarded(tmp_path):
    row = synthetic_row()
    write_dataset(tmp_path, [row])
    path = tmp_path/'metadata/gallery.csv'
    original = path.read_text(encoding='utf-8').splitlines()
    path.write_text(original[0]+',crs\n'+original[1]+',EPSG:32648\n', encoding='utf-8')
    with pytest.raises(ValueError, match='header'):
        GalleryIndex.load(tmp_path, expected_count=1)
    path.write_text(original[0]+'\n'+original[1]+',unexpected\n', encoding='utf-8')
    with pytest.raises(ValueError, match='extra or missing fields'):
        GalleryIndex.load(tmp_path, expected_count=1)


@pytest.fixture(scope='module')
def real_index():
    root = Path(os.environ.get('HCMUT_V2_DATASET_ROOT', DEFAULT_DATASET_ROOT))
    # This integration test is mandatory: absence/malformed data fails, not skips.
    return GalleryIndex.load(root)


def test_real_hcmut_v2_all_393_records(real_index):
    assert len(real_index) == len(set(real_index)) == 393
    assert real_index.images_validated
    report = validate_v2(real_index)
    assert report['status'] == 'passed'
    assert report['max_center_error_m'] <= 1e-8
    assert report['max_roundtrip_error_px'] <= 1e-8
    assert report['max_roundtrip_error_m'] <= 1e-8
    assert report['adjacent_pairs_checked'] > 0
    assert report['max_overlap_disagreement_m'] <= 1e-8
    for record in real_index.values():
        assert record.crs == 'EPSG:32648'
        assert np.isfinite(record.center_utm).all()
        assert np.isfinite(record.transform.inverse_affine).all()
        assert record.source_metadata['output_sha256']
        assert record.source_metadata['source_raster'] == 'BKHCM_Dien_Hong.png'


def test_real_example_and_overlap_against_independent_nominal_formula(real_index):
    first = real_index['g_E681320_N1191100']
    second = real_index['g_E681320_N1191120']
    candidate = np.array([123.25, 456.75])  # Feature 4 lower-left, not UL.
    expected = np.array([681294.072265625, 1191139.208984375])
    np.testing.assert_array_equal(first.feature4_to_utm(candidate), expected)
    np.testing.assert_allclose(first.utm_to_feature4(expected), candidate, rtol=0, atol=1e-8)
    np.testing.assert_allclose(first.feature4_to_utm([256, 307.2]),
                               second.feature4_to_utm([256, 204.8]), rtol=0, atol=1e-8)
    np.testing.assert_allclose(first.feature4_to_utm([256, 307.2]), [681320, 1191110], rtol=0, atol=1e-8)
