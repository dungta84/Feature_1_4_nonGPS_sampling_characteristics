import numpy as np

from experiments.rung_sac.scale_search import MULTIPLES, best_per_query, positions


def test_multiples_are_the_fixed_range():
    assert len(MULTIPLES) == 15
    assert MULTIPLES[0] == 0.65 and MULTIPLES[-1] == 1.0


def test_best_per_query_keeps_the_smallest_distance_and_skips_unmatched():
    rows = [dict(image='a', multiple='0.7', distance='3.0', reference='1'),
            dict(image='a', multiple='0.8', distance='2.5', reference='4'),  # smaller, across scales
            dict(image='a', multiple='0.9', distance='', reference=''),     # no medoid at this scale
            dict(image='b', multiple='0.7', distance=''),
            dict(image='c', multiple='0.7', reference='2')]                 # in-memory row with no match
    best = best_per_query(rows)
    assert set(best) == {'a'}
    assert best['a']['multiple'] == '0.8'


def test_centre_is_the_database_vertex_minus_the_query_offset():
    centers = np.array([[0.0, 0.0], [100.0, 200.0]])
    got = positions(dict(reference='1', offset_x_px='15', offset_y_px='-10'), centers)
    assert np.array_equal(got['vertex'], [100, 200])
    assert np.array_equal(got['center'], [85, 210])
