import csv
import json

import numpy as np
from PIL import Image, TiffImagePlugin
import pytest

from experiments.rung_sac import build_database as builder
from experiments.rung_sac.audit_query_support import estimate_footprint
from experiments.rung_sac.reference_grid import read_reference


def write_config(root, tau, radius):
    folder = root / f'tau_s_{tau}px_R_{radius}px'
    folder.mkdir()
    path = folder / 'config.json'
    path.write_text(json.dumps(dict(tau_s_px=tau, radius_px=radius)), encoding='utf-8')
    return path


def write_reference(path):
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    for code, tag_type, values in (
        (33550, 12, (1.82675e-6, 1.80813e-6, 0.0)),
        (33922, 12, (0., 0., 0., 106.8, 10.46, 0.)),
        (34735, 3, (1, 1, 0, 3, 1024, 0, 1, 2, 1025, 0, 1, 1, 2048, 0, 1, 4326)),
    ):
        tags.tagtype[code] = tag_type
        tags[code] = values
    rgba = np.full((100, 120, 4), [90, 75, 60, 255], dtype=np.uint8)
    rows, cols = np.ogrid[:100, :120]
    for row, col in ((32, 41), (34, 76), (63, 48), (68, 83)):
        rgba[(rows - row)**2 + (cols - col)**2 < 9**2] = [35, 135, 30, 255]
    rgba[:, :8, 3] = 0
    # TIFF little-endian header followed by IFD0, as required by PNG eXIf.
    exif = b'II\x2a\x00\x08\x00\x00\x00' + tags.tobytes(offset=8)
    Image.fromarray(rgba).save(path, exif=exif)


def test_geotags_and_pixel_edge_conventions(tmp_path):
    reference = tmp_path / 'reference.png'
    write_reference(reference)
    grid, rgb, valid = read_reference(reference)
    assert grid.analysis_size_wh == (120, 100)
    assert (rgb[:, :8] == 255).all() and not valid[:, :8].any()
    native = grid.analysis_to_native([[0, 100], [120, 0], [10.5, 75.5]])
    np.testing.assert_array_equal(native, [[0, 0], [120, 100], [10.5, 24.5]])
    coordinates = grid.native_to_lon_lat(native)
    np.testing.assert_allclose(coordinates[0], [106.8, 10.46], atol=1e-12, rtol=0)
    assert coordinates[1, 0] > coordinates[0, 0] and coordinates[1, 1] < coordinates[0, 1]
    np.testing.assert_allclose(grid.lon_lat_to_native(coordinates), native, atol=0.001, rtol=0)


def test_reference_requires_geotags(tmp_path):
    path = tmp_path / 'no_tags.png'
    Image.new('RGBA', (10, 10)).save(path)
    with pytest.raises(ValueError, match='GeoKeyDirectory'):
        read_reference(path)


def test_disk_support_uses_pixel_centers_and_checks_edges():
    valid = np.ones((20, 20), dtype=bool)
    edges = [0, 1, 2, 3, 4]
    valid[6, 6] = False
    assert builder.support_rejection((10, 10), valid, edges) is None
    valid[8, 8] = False
    assert builder.support_rejection((10, 10), valid, edges) == 'nodata'
    assert builder.support_rejection((2, 10), valid, edges) == 'image_edge'


def test_config_folder_must_match_pair(tmp_path):
    config = write_config(tmp_path, 80, 80)
    config.write_text('{"tau_s_px": 40, "radius_px": 80}', encoding='utf-8')
    with pytest.raises(ValueError, match='tau_s_40px_R_80px'):
        builder.load_config(config)


def test_estimated_query_dimensions_use_long_side_fov():
    width, length, size = estimate_footprint(4000, 3000, 70, 73.7398575770812)
    assert (width, length) == pytest.approx((105, 78.75), abs=0.001)
    assert size == (525, 394)


def test_build_reloads_database_and_separates_pairs_and_runs(tmp_path):
    reference = tmp_path / 'reference.png'
    write_reference(reference)
    runs = tmp_path / 'runs'
    first = write_config(tmp_path, 4, 24)
    second = write_config(tmp_path, 8, 26)
    initial = builder.build(reference, first, runs)
    assert initial == runs / 'tau_s_4px_R_24px/run'
    assert builder.build(reference, second, runs) == runs / 'tau_s_8px_R_26px/run'
    assert builder.build(reference, first, runs) == initial.with_name('run_2')

    arrays, metadata = builder.database.load_database(initial / 'database')
    assert arrays['S'].shape == (metadata['count'], 128)
    assert np.any(arrays['S'] > 0)
    with (initial / 'candidate_coordinates.csv').open(newline='', encoding='utf-8') as stream:
        ids = [int(row['candidate_id']) for row in csv.DictReader(stream)]
    assert ids == arrays['candidate_ids'].tolist()
    summary = json.loads((initial / 'summary.json').read_text(encoding='utf-8'))
    assert summary['status'] == 'ready'
    assert summary['max_native_roundtrip_error_px'] < 0.001
    assert summary['artifact_sha256']['candidate_coordinates.csv'] == builder.sha256(
        initial / 'candidate_coordinates.csv')
