from math import exp

import numpy as np
import pytest

from experiments.denseUAV.evaluate import (
    SDM_DECAY, chance_recall, error_stats, recall_at_k, sdm_at_k)
from experiments.denseUAV.export_dataset import crop, grid_centres


def test_sdm_matches_denseuav_formula():
    d = [0.0, 1e-4, 2e-4]
    weight = np.array([1, 2 / 3, 1 / 3])
    expected = (weight * np.exp(-SDM_DECAY * np.array(d))).sum() / weight.sum()
    assert sdm_at_k(d, 3) == pytest.approx(expected)
    assert sdm_at_k([0.0], 1) == 1.0


def test_sdm_treats_missing_ranks_as_infinitely_far():
    assert sdm_at_k([0.0], 2) == pytest.approx(1 / 1.5)
    assert sdm_at_k([1e-4], 1) == pytest.approx(exp(-0.5))


def test_recall_and_chance():
    assert recall_at_k([False, True, False], 1) is False
    assert recall_at_k([False, True, False], 2) is True
    assert chance_recall(10, 1, 1) == pytest.approx(0.1)
    assert chance_recall(10, 2, 3) == pytest.approx(1 - 56 / 120)
    assert chance_recall(4, 3, 2) == 1.0
    assert chance_recall(10, 0, 5) == 0.0


def test_error_stats_counts_thresholds():
    s = error_stats([5, 15, 30, 60])
    assert (s['within_10_m'], s['within_20_m'], s['within_50_m']) == (1, 2, 3)
    assert s['median_m'] == 22.5 and s['max_m'] == 60


def test_grid_covers_the_image_edge_to_edge():
    centres = grid_centres((100, 30), 40)
    assert sorted(set(centres[:, 0])) == [0, 40, 80, 100]
    assert sorted(set(centres[:, 1])) == [0, 30]


def test_crop_uses_lower_left_centres_and_pads_invalid():
    rgb = np.zeros((4, 6, 3), dtype=np.uint8)
    rgb[0, 0] = 7  # top-left pixel of the image = lower-left y of 3.5
    valid = np.ones((4, 6), dtype=bool)
    tile, fraction = crop(rgb, valid, (1.0, 3.0), 2)  # rows 0-1, cols 0-1
    assert tile[0, 0].tolist() == [7, 7, 7] and fraction == 1.0
    tile, fraction = crop(rgb, valid, (0.0, 4.0), 2)  # half outside on two sides
    assert fraction == 0.25 and tile[0, 0].tolist() == [255, 255, 255]
