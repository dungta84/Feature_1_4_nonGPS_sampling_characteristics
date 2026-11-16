import numpy as np

from experiments.rung_sac.old_pipeline import lambda_sweep as sweep


def test_ratio_moves_winner_between_blocks():
    geom = np.array([[0., 4.]])
    app = np.array([[4., 0.]])
    blocks = [(geom, app)]
    assert sweep.winner(blocks, 0.0) == 0      # geometry only
    assert sweep.winner(blocks, np.inf) == 1   # appearance only
    assert sweep.winner(blocks, 0.5) == 0
    assert sweep.winner(blocks, 2.0) == 1
    assert sweep.winner(blocks, 1.0) is None   # exact tie is ambiguous, like rank_candidates


def test_winner_searches_all_angles_and_skips_empty():
    empty = (np.empty((0, 2)), np.empty((0, 2)))
    a = (np.array([[5., 5.]]), np.zeros((1, 2)))
    b = (np.array([[9., 1.]]), np.zeros((1, 2)))
    assert sweep.winner([empty, a, b], 0.5) == 1
    assert sweep.winner([empty], 0.5) is None


def test_block_distances_match_core_weighted_distance():
    from core.common import descriptor_config
    from core.matching import weighted_distances
    rng = np.random.default_rng(0)
    q = dict(W_geom=rng.random((3, 64)), W_app=rng.random((3, 64)))
    r = dict(W_geom=rng.random((5, 64)), W_app=rng.random((5, 64)))
    geom, app = sweep.block_distances(q, r)
    config = descriptor_config(20, 80)
    expected = weighted_distances(q, r, lambda_g=2., lambda_a=3., query_config=config, reference_config=config)
    np.testing.assert_allclose(np.sqrt(2 * sweep.combine(geom, app, 1.5)), expected, rtol=1e-12)


def test_leave_one_out_never_uses_the_held_out_query(monkeypatch):
    monkeypatch.setattr(sweep, 'RATIOS', [0.1, 1.0])
    # Ratio 1.0 is best on queries 1-3; query 0 is only solved by ratio 0.1.
    table = np.array([[1., 99., 99., 99.],
                      [99., 1., 1., 1.]])
    held, chosen = sweep.leave_one_out(table)
    assert chosen == [1.0] * 4
    np.testing.assert_array_equal(held, [99., 1., 1., 1.])
