import json
from types import SimpleNamespace

import numpy as np
import pytest

from core.common import descriptor_config
from experiments.rung_sac.old_pipeline import evaluate_localization as evaluation
from experiments.rung_sac.old_pipeline import localize_queries as inference
from experiments.rung_sac.old_pipeline.plot_query_footprints import place_footprint


@pytest.mark.parametrize('angle, expected', [
    (0, (1.5, 2.5)), (90, (0.5, 1.5)), (180, (3.5, 0.5)), (270, (2.5, 3.5)),
])
def test_rotated_center_tracks_pixel_on_rectangular_image(angle, expected):
    rgb = np.zeros((3, 5, 3), dtype=np.uint8)
    rgb[0, 1] = 255
    rotated, xy = inference.rotate_query(rgb, np.array([[1.5, 2.5]]), angle)
    np.testing.assert_array_equal(xy[0], expected)
    x, y = xy[0]
    assert (rotated[int(rotated.shape[0] - y), int(x)] == 255).all()


@pytest.mark.parametrize('angle, span, expected_center', [
    (0, (12, 8), (-7, 7)), (90, (8, 12), (-9, 9)),
    (180, (12, 8), (-7, 7)), (270, (8, 12), (-9, 9)),
])
def test_footprint_places_rotated_query_anchor_on_reference(angle, span, expected_center):
    corners, center = place_footprint((12, 8), angle, (3, 2), (-10, 5))
    np.testing.assert_array_equal(corners[0] + (3, 2), (-10, 5))
    np.testing.assert_array_equal(corners[2] - corners[0], span)
    np.testing.assert_array_equal(center, expected_center)


def blocks(ids, values):
    geom = np.repeat(np.array(values, dtype=float).reshape(-1, 1), 64, axis=1)
    return dict(candidate_ids=np.array(ids, dtype=int), W_geom=geom, W_app=geom.copy())


def test_no_candidates_and_top_five_preserve_ties_across_angles():
    config = descriptor_config(20, 80)
    reference = blocks([8, 9, 10], [1, 1, 1])
    empty = {angle: blocks([], []) for angle in inference.ANGLES}
    assert inference.rank_orientations(empty, reference, config) == ('no_query_candidates', [], [])
    queries = {angle: blocks([3], [1]) for angle in inference.ANGLES}
    status, top, tied = inference.rank_orientations(queries, reference, config)
    assert status == 'ambiguous'
    assert len(top) == 5 and len(tied) == 12
    assert [row['angle_ccw_deg'] for row in top] == [0, 0, 0, 90, 90]


def test_global_winner_can_come_from_later_rotation():
    reference = blocks([7, 8], [4, 2])
    queries = {0: blocks([1], [1]), 270: blocks([1], [4])}
    status, top, tied = inference.rank_orientations(queries, reference, descriptor_config(20, 80))
    assert status == 'matched' and tied == top[:1]
    assert top[0] == dict(angle_ccw_deg=270, query_id=1, reference_id=7, distance=0.0)


def test_single_profile_uses_selected_radius_for_all_orientations():
    rgb = np.full((144, 160, 3), [0, 255, 0], dtype=np.uint8)
    config = descriptor_config(20, 60)
    point = dict(index=12, x_m=16, y_m=14.4, tie_residual_m=0, fourth_site_margin_m=1)
    results = inference.describe_orientations(rgb, [point], {20: (None, config, None)})
    assert set(results) == {20}
    for arrays in results[20].values():
        assert arrays['candidate_ids'].tolist() == [12]
        # On all-green pixels Phi is 1, so the block sum is the number of pixel centers in the disk.
        x, y = np.ogrid[-59.5:60:1, -59.5:60:1]
        assert arrays['W_geom'].sum() == np.count_nonzero(x**2 + y**2 < 60**2)


def test_smaller_radius_may_add_support_without_changing_raw_vertices():
    audit = dict(canopy_hulls='4', raw_vertices='5', full_radius_vertices='1')
    counts = dict(image='query.JPG', canopy_hulls=4, raw_vertices=5, full_radius_vertices=3)
    inference.check_query_audit(counts, {}, audit, 60)
    with pytest.raises(ValueError, match='Query support differs'):
        inference.check_query_audit(counts, {}, audit, 80)
    with pytest.raises(ValueError, match='change in radius'):
        inference.check_query_audit(counts | {'full_radius_vertices': 0}, {}, audit, 60)


def test_tampered_freeze_blocks_gps_read(tmp_path, monkeypatch):
    folder = tmp_path / 'inference'
    folder.mkdir()
    pred = folder / 'predictions.jsonl'
    pred.write_text('{}', encoding='utf-8')
    manifest = dict(artifacts={'predictions.jsonl': inference.sha256(pred)}, query_count=inference.QUERY_COUNT)
    (tmp_path / 'prediction_manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    inference.verify_freeze(tmp_path)
    pred.write_text('changed', encoding='utf-8')
    monkeypatch.setattr(evaluation, 'gps_positions', lambda *_: pytest.fail('GPS read before verified freeze'))
    with pytest.raises(ValueError, match='Frozen inference'):
        evaluation.evaluate(SimpleNamespace(run=tmp_path, queries=tmp_path, reference=pred))
