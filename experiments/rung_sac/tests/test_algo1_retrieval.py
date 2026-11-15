import numpy as np

from experiments.rung_sac.algo1_retrieval import distinct_order, rank


def test_rank_puts_the_smallest_pair_first_and_names_its_query_vertex():
    distance = np.array([[5.0, 9.0, 1.0],
                         [2.0, 0.5, 8.0]])
    order, vertex = rank(distance)
    assert order.tolist() == [1, 2, 0]  # column minima 2, 0.5, 1
    assert vertex == 1


def test_rank_without_query_vertices():
    assert rank(np.empty((0, 4))) == (None, None)


def test_distinct_order_moves_close_neighbours_behind():
    centers = np.array([[0, 0], [50, 0], [200, 0], [210, 0]], dtype=float)
    assert distinct_order(np.array([0, 1, 2, 3]), centers, gap=100).tolist() == [0, 2, 1, 3]
