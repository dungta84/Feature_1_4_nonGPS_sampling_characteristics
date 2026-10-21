"""Compare bounded matching with exhaustive original ranking and independent pose."""
from importlib import import_module

import numpy as np
import pytest

from experiments.algo_1.common import descriptor_config
from experiments.hcmut_v2_feature4.benchmark_inputs import QueryInput, load_policy
from experiments.hcmut_v2_feature4.benchmark_matching import match_candidates

rank_candidates = import_module('experiments.algo_1.07_matching.code.weighted_matching').rank_candidates


def example():
    rng = np.random.default_rng(17)
    query = dict(local_candidate_ids=np.array([9, 2, 17]), W_geom=rng.random((3, 64)),
                 W_app=rng.random((3, 64)), centers_px=np.array([[30., 35.], [40., 60.], [55., 80.]]),
                 boundary_limited=np.array([True, False, True]))
    reference = dict(candidate_ids=np.arange(7, dtype=np.int64), local_candidate_ids=np.arange(7, dtype=np.int64),
        W_geom=rng.random((7, 64)), W_app=rng.random((7, 64)),
        gallery_ids=np.array(['a', 'b', 'a', 'c', 'b', 'c', 'a']),
        centers_px=np.tile([256., 256.], (7, 1)), centers_utm=np.tile([681320., 1191100.], (7, 1)),
        boundary_limited=np.zeros(7, dtype=bool))
    frames = {gid: dict(image_size_wh=[512, 512], center_utm=[681320., 1191100.],
        pixel_to_utm_affine=[.1953125, 0, 681270., 0, -.1953125, 1191150.]) for gid in ['a', 'b', 'c']}
    return query, reference, frames


@pytest.mark.parametrize('chunks', [(1, 1), (2, 3), (16, 256)])
def test_chunked_matching_preserves_original_global_minimum_and_gallery_minima(chunks):
    query, reference, frames = example()
    policy = dict(load_policy(), query_chunk=chunks[0], reference_chunk=chunks[1])
    got = match_candidates(query, reference, frames, (200, 120), descriptor_config(), policy)
    expected = rank_candidates(query, reference, query_ids=query['local_candidate_ids'],
        reference_ids=reference['candidate_ids'], lambda_g=1, lambda_a=.5,
        query_config=descriptor_config(), reference_config=descriptor_config())
    assert got['status'] == expected['status']
    assert got['minimum_distance'] == expected['winner']['distance']
    assert got['minimum_tie_count'] == expected['minimum_tie_count']
    top = got['ranked_galleries'][0]
    assert top['reference_candidate_id'] == expected['winner']['reference_id']
    assert top['query_local_candidate_id'] == expected['winner']['query_id']
    for row in got['ranked_galleries']:
        cols = reference['gallery_ids'] == row['gallery_id']
        assert row['distance'] == expected['distances'][:, cols].min()
    qrow = expected['winner']['query_row']
    expected_center = np.array([681320., 1191100.])+.1953125*(np.array([100, 60])-query['centers_px'][qrow])
    np.testing.assert_allclose(got['prediction'], expected_center, rtol=0, atol=1e-8)


def test_exact_ties_are_failures_but_deterministic_diagnostics_remain():
    query, reference, frames = example()
    query['W_geom'][:] = query['W_app'][:] = 0
    reference['W_geom'][:] = reference['W_app'][:] = 0
    got = match_candidates(query, reference, frames, (200, 120), descriptor_config(), dict(load_policy(), query_chunk=1, reference_chunk=2))
    assert got['status'] == 'ambiguous' and got['minimum_tie_count'] == 21
    assert got['prediction'] is None
    assert got['ranked_galleries'][0]['query_local_candidate_id'] == 2
    assert got['ranked_galleries'][0]['reference_candidate_id'] == 0


def test_empty_query_and_shape_mismatch_are_explicit():
    query, reference, frames = example()
    empty = {key: value[:0] for key, value in query.items()}
    got = match_candidates(empty, reference, frames, (200, 120), descriptor_config(), load_policy())
    assert got['status'] == 'no_query_candidates' and got['prediction'] is None
    query['W_geom'] = np.zeros((3, 63))
    with pytest.raises(ValueError):
        match_candidates(query, reference, frames, (200, 120), descriptor_config(), load_policy())


def test_query_input_is_invariant_to_ground_truth_and_camera_errors_are_retained():
    row = dict(query_id='q_0', image_path='queries/q.jpg', map_sector='Map_1', width_px='5472',
        height_px='3078', orientation='1', relative_altitude_m='90', focal_length_35mm='22',
        camera_heading_deg='123.1', gimbal_pitch_deg='-90', gimbal_roll_deg='0', output_sha256='hash',
        latitude='10.77', longitude='106.66', easting_m='681320', northing_m='1191100')
    original = QueryInput.from_row(row)
    modified = QueryInput.from_row(dict(row, latitude='-50', longitude='0', easting_m='0', northing_m='0'))
    assert original == modified
    assert original.frame_parameters(load_policy()) == modified.frame_parameters(load_policy())
    assert abs(original.frame_parameters(load_policy())['source_gsd_m_per_px']-.026913875598086125) < 1e-10
    invalid = QueryInput.from_row(dict(row, relative_altitude_m='invalid'))
    with pytest.raises(ValueError):
        invalid.frame_parameters(load_policy())
