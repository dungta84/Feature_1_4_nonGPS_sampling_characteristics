import numpy as np

from experiments.rung_sac.tile_gallery import tile_centers


def test_one_tile_per_row_follows_the_strip():
    h, w, tile, stride = 100, 60, (20, 10), 8
    valid = np.zeros((h, w), bool)
    for row in range(h):  # a diagonal strip 16 px wide
        valid[row, row // 3:row // 3 + 16] = True
    centers = tile_centers(valid, tile, stride)
    tops = h - centers[:, 1] - tile[1] / 2
    assert tops[0] == 0 and tops[-1] == h - tile[1]
    assert np.all(np.diff(tops)[:-1] == stride) and 0 < np.diff(tops)[-1] <= stride
    for (x, y), top in zip(centers, tops.astype(int)):
        columns = np.flatnonzero(valid[top:top + tile[1]].any(axis=0))
        assert x == np.clip((columns[0] + columns[-1] + 1) / 2, tile[0] / 2, w - tile[0] / 2)


def test_tile_stays_inside_the_image():
    valid = np.zeros((40, 30), bool)
    valid[:, :3] = True  # strip on the western edge
    centers = tile_centers(valid, (20, 10), 10)
    assert np.all(centers[:, 0] == 10)
