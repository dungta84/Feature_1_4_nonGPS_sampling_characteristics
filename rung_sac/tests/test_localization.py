import json
from types import SimpleNamespace

import numpy as np
import pytest

from experiments.algo_1.common import descriptor_config
from rung_sac import evaluate_localization as evaluation
from rung_sac import localize_queries as inference
from rung_sac.plot_query_footprints import place_footprint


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
