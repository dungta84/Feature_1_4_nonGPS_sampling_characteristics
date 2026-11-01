import numpy as np
import pytest

from experiments.algo_1.river_tree_research.code.main_river import extract_main_river


def test_large_river_excluded_but_attached_narrow_marsh_and_separate_pond_kept():
    water = np.zeros((130, 230), bool)
    water[15:110, 10:100] = True    # broad main river
    water[55:65, 100:185] = True   # connected narrow marsh channel
    water[30:100, 160:185] = True  # narrow marsh branches
    water[20:38, 205:223] = True   # isolated pond
    original = water.copy()
    arrays, stats = extract_main_river(water, 15, 5)
    assert arrays["excluded_main_river"][60, 50]
    assert arrays["kept_water"][60, 150] and arrays["kept_water"][50, 170]
    assert arrays["kept_water"][25, 212]
    assert not arrays["excluded_main_river"][16, 50]  # shore margin
    np.testing.assert_array_equal(water, original)
    np.testing.assert_array_equal(arrays["kept_water"] | arrays["excluded_main_river"], water)
    assert stats["descriptor_filter_applied"] is False


def test_tree_island_is_not_filled_and_has_a_retained_shore():
    water = np.zeros((140, 140), bool)
    water[10:130, 10:130] = True
    water[60:80, 60:80] = False
    arrays, _ = extract_main_river(water, 10, 5)
    assert not arrays["excluded_main_river"][70, 70]
    assert arrays["kept_water"][58, 70]
    assert arrays["excluded_main_river"][30, 30]


@pytest.mark.parametrize("water", [np.zeros((30, 30), bool), np.eye(30, dtype=bool)])
def test_no_wide_core_preserves_all_water(water):
    arrays, stats = extract_main_river(water, 10, 3)
    assert not arrays["excluded_main_river"].any()
    np.testing.assert_array_equal(arrays["kept_water"], water)
    assert stats["status"] == "no_wide_core_keep_all"


def test_fully_water_image_has_finite_symmetric_border_distances():
    arrays, _ = extract_main_river(np.ones((50, 50), bool), 10, 3)
    distance = arrays["distance_to_nonwater_px"]
    np.testing.assert_array_equal(distance, distance[::-1, ::-1])
    assert distance[0, 0] == 1 and distance[24, 24] == 25
    assert not arrays["excluded_main_river"][0, 0]


@pytest.mark.parametrize("water,radius,margin", [(np.ones((10, 10), np.uint8), 2, 1),
    (np.zeros((0, 3), bool), 2, 1), (np.ones((10, 10), bool), 0, 1),
    (np.ones((10, 10), bool), float("nan"), 1), (np.ones((10, 10), bool), 2, -1)])
def test_invalid_inputs_fail(water, radius, margin):
    with pytest.raises(ValueError):
        extract_main_river(water, radius, margin)
