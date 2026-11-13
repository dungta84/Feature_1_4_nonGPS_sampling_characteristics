import json
from types import SimpleNamespace

import numpy as np
from PIL import Image
import pytest
from scipy import ndimage as ndi
from shapely.geometry import Point
from skimage.transform import rescale, rotate

from core.common import descriptor_config
from gvd_uav.image_io import SegmentationParams, segment_rgb
from experiments.rung_sac import crop_gallery, crop_retrieval, evaluate_retrieval
from experiments.rung_sac import localize_queries as inference
from experiments.rung_sac.audit_query_support import footprint_mask, load_query
from experiments.rung_sac.build_database import ROOT
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M
from experiments.rung_sac.register_queries import search


def canopy(size=220):
    with Image.open(ROOT / 'examples/rung-ngap-man-can-gio-viviu-14.jpg') as source:
        return np.array(source.convert('RGB').crop((300, 400, 300 + size, 400 + size)))


def metadata_row(path, width, height):
    return {'SourceFile': str(path), 'File:ImageWidth': width, 'File:ImageHeight': height, 'IFD0:Orientation': 1,
            'Composite:FOV': 90.0, 'XMP-drone-dji:RelativeAltitude': 10.0, 'XMP-drone-dji:GimbalPitchDegree': -90.0}


def test_valid_pixel_otsu_ignores_white_nodata():
    rgb = canopy()
    whole = segment_rgb(rgb.astype(float) / 255, ANALYSIS_GSD_M, SegmentationParams(veg_feature='lab')).veg_threshold
    assert crop_gallery.valid_otsu(rgb, np.ones(rgb.shape[:2], dtype=bool)) == whole

    padded = np.pad(rgb, ((60, 60), (60, 60), (0, 0)), constant_values=255)
    valid = np.pad(np.ones(rgb.shape[:2], dtype=bool), 60)
    with_nodata = segment_rgb(padded.astype(float) / 255, ANALYSIS_GSD_M,
                              SegmentationParams(veg_feature='lab')).veg_threshold
    # White NoData moves the whole-image threshold (here by 0.77); the valid-pixel one stays put.
    assert abs(crop_gallery.valid_otsu(padded, valid) - whole) < 0.05
    assert abs(with_nodata - whole) > 0.5


def test_calibrated_query_is_rotated_scaled_and_masked(tmp_path):
    rgb = np.full((300, 400, 3), 40, dtype=np.uint8)
    rgb[40:60, 290:310] = [250, 10, 10]  # marker centred on native (x, y) = (300, 50)
    path = tmp_path / 'query.png'
    Image.fromarray(rgb).save(path)
    row = metadata_row(path, 400, 300)

    legacy, valid, width_m, length_m = load_query(row)
    assert valid is None and (width_m, length_m) == pytest.approx((20, 15))
    assert legacy.shape == (75, 100, 3)

    calibration = dict(angle_ccw_deg=90.0, px_per_native_px=0.5, native_size_wh=[400, 300])
    turned, valid, _, _ = load_query(row, calibration)
    # A 90 degree CCW turn sends native (x, y) to (y, 400 - x); half scale puts the marker at (25, 50).
    assert turned.shape == (200, 150, 3) and valid.all()
    assert turned[50, 25].tolist() == [250, 10, 10] and turned[150, 100].tolist() == [40, 40, 40]

    tilted, valid, _, _ = load_query(row, calibration | dict(angle_ccw_deg=30.0))
    assert not valid.all() and (tilted[~valid] == 255).all()
    assert np.array_equal(valid, footprint_mask((400, 300), 30.0, 0.5))
    with pytest.raises(ValueError, match='another image size'):
        load_query(row, calibration | dict(native_size_wh=[4000, 3000]))


def test_footprint_rectangle_matches_the_rotated_image_mask():
    mask = footprint_mask((400, 300), 30.0, 0.5)
    height, width = mask.shape
    polygon = evaluate_retrieval.rectangle((width / 2, height / 2), 200, 150, 30.0)
    assert mask.sum() == pytest.approx(polygon.area, rel=0.03)
    rows, cols = np.nonzero(mask)
    outer = polygon.buffer(1.5)
    assert all(outer.contains(Point(col + .5, height - row - .5)) for row, col in zip(rows[::37], cols[::37]))


def test_iou_of_footprints():
    base = evaluate_retrieval.rectangle((0, 0), 4, 2, 0)
    assert evaluate_retrieval.iou(base, base) == pytest.approx(1)
    assert evaluate_retrieval.iou(base, evaluate_retrieval.rectangle((2, 0), 4, 2, 0)) == pytest.approx(1 / 3)
    assert evaluate_retrieval.iou(base, evaluate_retrieval.rectangle((9, 0), 4, 2, 0)) == 0
    assert evaluate_retrieval.iou(base, evaluate_retrieval.rectangle((0, 0), 2, 4, 90)) == pytest.approx(1)


def test_registration_search_recovers_scale_rotation_and_centre():
    rng = np.random.default_rng(3)
    scene = ndi.gaussian_filter(rng.random((420, 420)), 3)
    scene = (scene - scene.min()) / np.ptp(scene)
    # The query shows the scene around (row, col) = (200, 230) magnified 1/0.8 and turned 30 degrees clockwise.
    query = rotate(rescale(scene[80:320, 110:350], 1 / 0.8, anti_aliasing=True), -30, mode='reflect')
    ncc, scale, angle, row, col = search(query, scene, [0.7, 0.8, 0.9], [20, 30, 40], (40, 40))
    assert ncc > 0.9 and (scale, angle) == (0.8, 30)
    assert (row, col) == pytest.approx((200, 230), abs=1.5)


def test_set_scores_count_vertices_that_share_one_translation():
    xy = np.array([[0., 0.], [40., 5.], [10., 60.], [-30., 20.], [25., -45.]])
    crop_xy = np.vstack([xy - [12, -7], [[300., 300.]]])
    distance = np.full((5, 6), 500.)
    distance[np.arange(5), np.arange(5)] = [3, 1, 4, 1, 5]
    best, top_mean, votes = crop_retrieval.set_scores(distance, xy, crop_xy)
    assert (best, top_mean) == (-1, pytest.approx(-2.8)) and int(round(votes)) == 5

    scattered = crop_xy.copy()
    scattered[:5] += [[0, 0], [90, 0], [0, 90], [-90, 0], [0, -90]]
    assert int(round(crop_retrieval.set_scores(distance, xy, scattered)[2])) == 1
    assert crop_retrieval.set_scores(np.empty((5, 0)), xy, np.empty((0, 2))) == (-np.inf,) * 3


def test_shifted_reads_neighbours_and_pads_with_nan():
    grid = np.arange(12.).reshape(3, 4)
    moved = crop_retrieval.shifted(grid, 1, -2)
    assert moved[0, 2] == grid[1, 0] and np.isnan(moved[2]).all() and np.isnan(moved[:, :2]).all()
    assert np.isnan(crop_retrieval.shifted(grid, 5, 0)).all()


def test_dense_scores_find_the_planted_query_centre():
    rng = np.random.default_rng(5)
    xs, ys = np.meshgrid(np.arange(0, 100, 5), np.arange(5, 105, 5))
    nodes = np.column_stack([xs.ravel(), ys.ravel()])
    gallery = dict(crop_ids=np.array([7, 8, 9]), crop_centers_px=np.array([[20., 20.], [52., 49.], [80., 80.]]),
                   dense_xy=nodes, dense_W_geom=rng.random((len(nodes), 64)), dense_W_app=rng.random((len(nodes), 64)))
    offsets = np.array([[-10., 5.], [15., -20.], [0., 0.], [20., 10.], [-15., -15.]])
    rows = [int(np.flatnonzero((nodes == np.array([50, 50]) + offset).all(axis=1))[0]) for offset in offsets]
    query = dict(xy=offsets + [1.5, -2.0],  # vertices sit within half a grid step of their nodes
                 medoid=np.ones(5, dtype=bool), W_geom=gallery['dense_W_geom'][rows], W_app=gallery['dense_W_app'][rows])
    config = descriptor_config(20, 80)
    scores, best = crop_retrieval.dense_scores(query, gallery, crop_retrieval.dense_index(gallery, 5), config)
    assert best == (50, 50, 0.0) and scores.argmax() == 1 and scores[1] == 0

    empty = query | dict(medoid=np.zeros(5, dtype=bool))
    scores, best = crop_retrieval.dense_scores(empty, gallery, crop_retrieval.dense_index(gallery, 5), config)
    assert best is None and np.isneginf(scores).all()


def test_describe_image_returns_centred_vertices_and_reports_failures(tmp_path):
    rgb = canopy()
    valid = np.ones(rgb.shape[:2], dtype=bool)
    valid[:, :30] = False
    rgb[~valid] = 255
    found = crop_gallery.describe_image(rgb, valid, descriptor_config(20, 20), tmp_path)
    assert found['failure'] is None and found['hulls'] >= 3
    assert len(found['xy']) == len(found['medoid']) == len(found['W_geom']) == len(found['W_app']) > 0
    assert 0 < found['medoid'].sum() <= len(found['xy'])
    # Every disk of radius 20 px stays inside the image and off the invalid strip.
    assert (found['xy'][:, 0] >= 30 + 20 - 110).all() and (np.abs(found['xy']) <= 110 - 20).all()

    blank = crop_gallery.describe_image(rgb, np.zeros_like(valid), descriptor_config(20, 20), tmp_path)
    assert blank['failure'] == 'No valid pixels' and len(blank['xy']) == 0


def test_tampered_rankings_block_the_ground_truth_read(tmp_path):
    folder = tmp_path / 'inference'
    folder.mkdir()
    scores = folder / 'similarity.npz'
    scores.write_bytes(b'frozen')
    manifest = dict(artifacts={'similarity.npz': inference.sha256(scores)}, query_count=inference.QUERY_COUNT)
    (tmp_path / 'prediction_manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    inference.verify_freeze(tmp_path)
    scores.write_bytes(b'changed')
    with pytest.raises(ValueError, match='Frozen inference'):
        evaluate_retrieval.evaluate(SimpleNamespace(run=tmp_path, gallery=tmp_path, registration=tmp_path / 'missing.csv'))
