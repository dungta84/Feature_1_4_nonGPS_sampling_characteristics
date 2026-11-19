import numpy as np
import pytest
import shapely

from experiments.rung_sac.river_bank_vertices import bank_pixels, bank_vertices


def scene():
    river = np.zeros((40, 40), dtype=bool)
    river[:20] = True  # top half is water; the bank is row 19, at y = 20.5 m with gsd 1
    valid = np.ones_like(river)
    hulls = {1: shapely.box(5, 5, 10, 10), 2: shapely.box(25, 5, 30, 10)}
    return river, valid, hulls


def test_bank_vertex_lies_on_the_water_edge_where_the_nearest_hull_changes():
    river, valid, hulls = scene()
    rows, bank_count = bank_vertices(river, valid, hulls, 1.0, first_index=100)
    assert bank_count == 40
    assert len(rows) == 1
    row = rows[0]
    assert row['index'] == 100 and row['active_region_ids'] == [1, 2]
    assert row['x_m'] == pytest.approx(17.5) and row['y_m'] == pytest.approx(20.5)
    assert row['tie_residual_m'] == pytest.approx(0, abs=1e-9)


def test_edges_against_nodata_are_not_banks_and_one_hull_gives_no_vertex():
    river, valid, hulls = scene()
    valid[20:, :] = False  # land side is NoData: no water-land edge left
    assert not bank_pixels(river, valid).any()
    river, valid, _ = scene()
    assert bank_vertices(river, valid, {1: shapely.box(5, 5, 10, 10)}, 1.0, first_index=0)[0] == []
