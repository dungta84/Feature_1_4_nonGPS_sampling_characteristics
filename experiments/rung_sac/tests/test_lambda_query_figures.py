import numpy as np

from experiments.rung_sac.old_pipeline import lambda_query_figures as figures
from experiments.rung_sac.old_pipeline import lambda_sweep as sweep


def test_best_pair_reports_angle_query_and_reference():
    empty = (np.empty((0, 2)), np.empty((0, 2)))
    first = (np.array([[5., 5.], [6., 7.]]), np.zeros((2, 2)))
    second = (np.array([[9., 8.], [9., 1.]]), np.array([[0., 0.], [0., 20.]]))
    blocks = [empty, first, second]
    assert figures.best_pair(blocks, 1.0, 0.0) == (2, 1, 1)  # geometry only
    assert figures.best_pair(blocks, 1.0, 0.5) is None       # 5 = 5 tie in the second block list entry
    assert figures.best_pair([empty], 1.0, 0.5) is None


def test_best_pair_agrees_with_sweep_winner():
    rng = np.random.default_rng(1)
    blocks = [(rng.random((4, 7)), rng.random((4, 7))) for _ in range(4)]
    for ratio in (0.0, 0.5, 2.0):
        assert figures.best_pair(blocks, 1.0, ratio)[2] == sweep.winner(blocks, ratio)
    assert figures.best_pair(blocks, 0.0, 1.0)[2] == sweep.winner(blocks, np.inf)
