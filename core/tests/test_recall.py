import numpy as np
import pytest

from core.common import descriptor_config
from core.matching import rank_candidates, weighted_distances
from core.recall import distinct_ranked, recall_at_k, sdm_at_k, top_matches

CONFIG = descriptor_config(20, 80)
WEIGHTS = dict(lambda_g=1., lambda_a=.5, query_config=CONFIG, reference_config=CONFIG)


def blocks(count, seed):
    rng = np.random.default_rng(seed)
    return dict(W_geom=rng.random((count, 64))*100, W_app=rng.random((count, 64))*50)


@pytest.mark.parametrize('references,top_k', [(300, 5), (300, 1), (3, 5), (700, 20)])
def test_top_matches_equal_exhaustive_ranking(references, top_k):
    query, reference = blocks(37, 1), blocks(references, 2)
    rows, distances = top_matches(query, reference, top_k=top_k, chunk=16, **WEIGHTS)
    full = rank_candidates(query, reference, query_ids=np.arange(37), reference_ids=np.arange(references),
                           top_k=top_k, **WEIGHTS)
    for q, entry in enumerate(full['per_query']):
        assert rows[q].tolist() == [m['reference_row'] for m in entry['top_matches']]
        assert distances[q].tolist() == [m['distance'] for m in entry['top_matches']]
    assert np.array_equal(distances, np.sort(weighted_distances(query, reference, **WEIGHTS), axis=1)[:, :top_k])


def test_top_matches_orders_exact_ties_by_reference_row():
    query, reference = blocks(4, 3), blocks(50, 4)
    for key in reference:
        reference[key][[7, 31, 12]] = query[key][2]
    rows, distances = top_matches(query, reference, top_k=4, **WEIGHTS)
    assert rows[2, :3].tolist() == [7, 12, 31] and (distances[2, :3] == 0).all() and distances[2, 3] > 0


def test_top_matches_empty_inputs_and_validation():
    empty = dict(W_geom=np.empty((0, 64)), W_app=np.empty((0, 64)))
    assert top_matches(empty, blocks(5, 1), **WEIGHTS)[0].shape == (0, 5)
    assert top_matches(blocks(5, 1), empty, **WEIGHTS)[0].shape == (5, 0)
    with pytest.raises(ValueError):
        top_matches(blocks(2, 1), blocks(2, 2), top_k=0, **WEIGHTS)
    with pytest.raises(ValueError):
        top_matches(blocks(2, 1), blocks(2, 2), **{**WEIGHTS, 'reference_config': descriptor_config(20, 60)})
    with pytest.raises(ValueError):
        top_matches(blocks(2, 1), blocks(2, 2), **{**WEIGHTS, 'lambda_a': 0})


def test_distinct_ranked_skips_near_duplicates_and_keeps_order():
    positions = [[0, 0], [1, 0], [100, 0], [100, 3], [50, 50]]
    distances = [0.2, 0.1, 0.3, 0.25, 0.9]
    assert distinct_ranked(positions, distances, min_separation=5, limit=3) == [1, 3, 4]
    assert distinct_ranked(positions, distances, min_separation=0, limit=2) == [1, 0]
    assert distinct_ranked(np.empty((0, 2)), [], 5, 3) == []
    with pytest.raises(ValueError):
        distinct_ranked(positions, distances[:-1], 5, 3)


def test_recall_at_k_counts_first_k_predictions_and_missing_queries():
    errors = [[3.0, 400.0], [120.0, 15.0, 8.0], [], [60.0]]
    result = recall_at_k(errors, ks=(1, 2, 3), thresholds=(10, 20))
    assert result['query_count'] == 4
    assert result['hits'] == {10.0: {1: 1, 2: 1, 3: 2}, 20.0: {1: 1, 2: 2, 3: 2}}
    assert result['recall'][20.0][2] == 0.5
    assert np.isnan(recall_at_k([], ks=(1,), thresholds=(10,))['recall'][10.0][1])
    with pytest.raises(ValueError):
        recall_at_k([[float('nan')]])


def test_sdm_at_k_matches_the_hand_computed_example():
    # Top-3 distances 0, 0.0002 and 0.001 degrees with s = 5000: (3 + 2/e + 1/e^5) / 6.
    result = sdm_at_k([[0, 0.0002, 0.001]], ks=(1, 3), scale=1/5000)
    assert result[1] == 1.0
    assert result[3] == pytest.approx((3 + 2*np.exp(-1) + np.exp(-5)) / 6) == pytest.approx(0.624, abs=5e-4)
    assert sdm_at_k([[0, np.inf], [22, 22]], ks=(2,), scale=22)[2] == pytest.approx((2/3 + np.exp(-1)) / 2)
    for bad in ([[1.0]], [[-1.0, 2.0]], []):
        with pytest.raises(ValueError):
            sdm_at_k(bad, ks=(2,))
