import numpy as np

from core.common import write_json
from core.localization import localize_match
from experiments.rungvivu.evaluate_localization import footprint_upper_left, score
from experiments.rungvivu.localize_queries import query_images


def test_score_uses_core_evaluation_and_upper_left_footprint(tmp_path):
    # Query crop at (40, 30) of a 200 x 100 reference; the matched candidate is the true one.
    query_size, reference_size = [50, 40], [200, 100]
    query_xy = np.array([[10.0, 15.0]])
    reference_xy = query_xy + [40, reference_size[1] - 30 - 40]
    winner = dict(query_row=0, reference_row=0, query_id=1, reference_id=2, distance=0.0)
    prediction = localize_match(winner, query_xy, reference_xy, query_size, reference_size)
    write_json(tmp_path / 'prediction.json', dict(status='matched', prediction=prediction))
    truth = dict(x0=40, y0=30, width=50, height=40)
    row, _ = score(tmp_path / 'prediction.json', truth, query_size, reference_size)
    assert row['center_error_px'] == 0 and row['success_10px']
    assert (row['gt_center_x_px'], row['gt_center_y_px']) == (65, 50)
    assert footprint_upper_left(prediction, reference_size[1]) == (40, 30, 50, 40)


def test_query_listing_ignores_metadata(tmp_path):
    for name in ('b.jpg', 'a.png', 'queries.csv'):
        (tmp_path / name).write_bytes(b'')
    assert [p.name for p in query_images(tmp_path)] == ['a.png', 'b.jpg']
