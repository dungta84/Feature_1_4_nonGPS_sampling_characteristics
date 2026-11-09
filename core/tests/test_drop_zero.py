import numpy as np

from core.run_localization import drop_zero_rows


def test_drop_zero_rows_keeps_row_mapping_and_counts():
    geom = np.zeros((3, 64)); app = np.zeros((3, 64))
    geom[0, 5] = 2.0; app[2, 1] = 0.5
    arrays = dict(candidate_ids=np.array([7, 8, 9]), centers_px=np.array([[1., 1.], [2., 2.], [3., 3.]]),
                  W_geom=geom, W_app=app, S=np.c_[geom, app])
    kept, dropped = drop_zero_rows(arrays)
    assert dropped == 1
    assert kept['candidate_ids'].tolist() == [7, 9]
    assert kept['centers_px'].tolist() == [[1., 1.], [3., 3.]]
    assert np.array_equal(kept['S'], np.c_[kept['W_geom'], kept['W_app']])
