"""Ranking is candidate-centric, exhaustive and independent of input row order."""
from importlib import import_module
import numpy as np
import pytest
from experiments.algo_1.common import descriptor_config
rank_candidates = import_module('experiments.algo_1.07_matching.code.weighted_matching').rank_candidates
weighted_distances = import_module('experiments.algo_1.07_matching.code.weighted_matching').weighted_distances


def blocks(values):
    geom = np.zeros((len(values), 64))
    geom[:, 0] = values
    return dict(W_geom=geom, W_app=np.zeros_like(geom))


def rank(q, r, qids, rids, **kwargs):
    options = dict(lambda_g=1, lambda_a=.5, query_config=descriptor_config(),
                   reference_config=descriptor_config())
    options.update(kwargs)
    return rank_candidates(blocks(q), blocks(r), query_ids=np.asarray(qids, dtype=np.int64),
                           reference_ids=np.asarray(rids, dtype=np.int64), **options)


def test_global_argmin_top_k_and_original_row_mapping():
    result = rank([2.4, 10], [9.9, 0, 20], [42, 7], [100, 11, 23], top_k=2)
    assert result['winner']['query_id'] == 7
    assert result['winner']['reference_id'] == 100
    assert (result['winner']['query_row'], result['winner']['reference_row']) == (1, 0)
    assert result['winner']['distance'] == pytest.approx(.1)
    assert result['status'] == 'matched'
    assert len(result['pairs']) == 6
    assert [x['query_id'] for x in result['per_query']] == [7, 42]
    assert [x['reference_id'] for x in result['per_query'][1]['top_matches']] == [11, 100]
    assert result['distance_gap'] == pytest.approx(2.3)
    assert result['acceptance_threshold'] is None


def test_exact_ties_are_flagged_and_ids_break_ties_independent_of_rows():
    a = rank([0, 0], [0, 0], [7, 1], [9, 2])
    b = rank([0, 0], [0, 0], [1, 7], [2, 9])
    for result in (a, b):
        assert result['status'] == 'ambiguous' and result['minimum_tie_count'] == 4
        assert (result['winner']['query_id'], result['winner']['reference_id']) == (1, 2)
        assert (result['runner_up']['query_id'], result['runner_up']['reference_id']) == (1, 9)
        assert result['distance_gap'] == 0


def test_close_but_unequal_distances_are_not_exact_ties():
    result = rank([0], [1, 1+1e-12], [1], [3, 2])
    assert result['status'] == 'matched' and result['minimum_tie_count'] == 1
    assert result['winner']['reference_id'] == 3


@pytest.mark.parametrize('q,r,status', [([], [1], 'no_query_candidates'),
                                      ([1], [], 'empty_reference'), ([], [], 'no_query_candidates')])
def test_empty_inputs_are_explicit(q, r, status):
    result = rank(q, r, list(range(len(q))), list(range(len(r))))
    assert result['status'] == status
    assert result['distances'].shape == (len(q), len(r))
    assert result['winner'] is result['runner_up'] is None
    assert result['pairs'] == [] and result['minimum_tie_count'] == 0


def test_single_pair_has_no_runner_up():
    result = rank([0], [1], [9], [8])
    assert result['winner']['distance'] == 1 and result['runner_up'] is None
    assert result['distance_gap'] is None


@pytest.mark.parametrize('ids', [[2, 2], [-1, 3], [1], [1., 2.], [True, False]])
def test_invalid_ids(ids):
    with pytest.raises(ValueError, match='IDs'):
        rank_candidates(blocks([0, 1]), blocks([2]), query_ids=np.asarray(ids),
                        reference_ids=np.array([4]), lambda_g=1, lambda_a=.5,
                        query_config=descriptor_config(), reference_config=descriptor_config())


@pytest.mark.parametrize('k', [0, -1, 1.5, True])
def test_invalid_top_k(k):
    with pytest.raises(ValueError, match='top_k'):
        rank([0], [1], [1], [2], top_k=k)


def test_config_mismatch_is_rejected_even_for_empty_inputs():
    with pytest.raises(ValueError, match='mismatch'):
        rank([], [], [], [], query_config=descriptor_config(60, 80))


def test_integer_arrays_are_promoted_before_subtraction_and_squaring():
    q = {k: np.full((1, 64), 250, dtype=np.uint8) for k in ('W_geom', 'W_app')}
    r = {k: np.full((1, 64), 1, dtype=np.uint8) for k in ('W_geom', 'W_app')}
    d = weighted_distances(q, r, lambda_g=1, lambda_a=.5,
                           query_config=descriptor_config(), reference_config=descriptor_config())
    assert d[0, 0] == pytest.approx(np.sqrt(1.5*64*249**2))
