import numpy as np
from importlib import import_module
import pytest

assign_bins = import_module('experiments.algo_1.06_descriptor.code.bins').assign_bins
local_polar = import_module('experiments.algo_1.06_descriptor.code.bins').local_polar
partition_labels = import_module('experiments.algo_1.06_descriptor.code.bins').partition_labels
validate_partition = import_module('experiments.algo_1.06_descriptor.code.bins').validate_partition
choose_candidates = import_module('experiments.algo_1.06_descriptor.code.run_partition_preview').choose_candidates


def test_half_open_radial_boundaries_and_center():
    x = np.array([0, np.nextafter(40., 0), 40, 80, 120, np.nextafter(160., 0), 160, 200])
    ring, sector, cell = assign_bins(x, 0, (0, 0))
    np.testing.assert_array_equal(ring, [0, 0, 1, 2, 3, 3, -1, -1])
    np.testing.assert_array_equal(sector, [0, 0, 0, 0, 0, 0, -1, -1])
    np.testing.assert_array_equal(cell, [0, 0, 16, 32, 48, 48, -1, -1])


def test_ccw_sector_midpoints_and_axis_boundaries():
    angles = (np.arange(16) + .5) * 2*np.pi/16
    _, sectors, _ = assign_bins(20*np.cos(angles), 20*np.sin(angles), (0, 0))
    np.testing.assert_array_equal(sectors, np.arange(16))
    _, sectors, _ = assign_bins([1, 0, -1, 0, 1], [0, 1, 0, -1, -1e-12], (0, 0))
    np.testing.assert_array_equal(sectors, [0, 4, 8, 12, 15])
    _, theta = local_polar(1, -1e-20, (0, 0))
    assert 0 < theta < 2*np.pi
    assert assign_bins(1, -1e-20, (0, 0))[1] == 15


def test_pixel_center_axes_and_translated_origin():
    labels = partition_labels((3, 3), (1.5, 1.5))
    assert labels[1, 1] == 0
    assert labels[0, 1] == 4  # Above center = +y.
    assert labels[1, 0] == 8
    assert labels[2, 1] == 12
    r, theta = local_polar([11, 10], [20, 21], (10, 20))
    np.testing.assert_allclose(r, [1, 1])
    np.testing.assert_allclose(theta, [0, np.pi/2])


@pytest.mark.parametrize('center', [(180.5, 180.5), (180.125, 180.875), (1., 2.)])
def test_all_pixels_unique_including_clipped_disk(center):
    labels = partition_labels((362, 362), center)
    result, counts = validate_partition(labels, center)
    assert result['passed'] and result['cell_count'] == 64
    assert sum(counts) == np.count_nonzero(labels >= 0)
    if center[0] > 160:
        assert result['nonempty_cell_count'] == 64


def test_validator_detects_bad_labels_and_outside_assignment():
    labels = partition_labels((400, 400), (200.5, 200.5))
    labels[199, 200] = -1  # Center.
    labels[0, 0] = 0
    result, _ = validate_partition(labels, (200.5, 200.5))
    assert not result['passed']
    assert result['unassigned_inside'] == 1 and result['assigned_outside'] == 1


@pytest.mark.parametrize('edges,n', [([1, 2], 16), ([0, 1, 1], 16), ([0, np.inf], 16),
                                     ([0, 2], 0), ([0, 2], 2.5)])
def test_invalid_parameters(edges, n):
    with pytest.raises(ValueError):
        assign_bins(0, 0, (0, 0), edges, n)


def test_custom_partition_and_invalid_coordinates():
    _, _, cells = assign_bins([1, -1, 3], [0, 0, 0], (0, 0), [0, 2], 4)
    np.testing.assert_array_equal(cells, [0, 2, -1])
    with pytest.raises(ValueError):
        local_polar(np.nan, 0, (0, 0))
    with pytest.raises(ValueError):
        partition_labels((0, 20), (0, 0))


def test_candidate_selection_preserves_ids_and_rejects_absent_ids():
    records = [dict(candidate_id=i, center_px=p) for i, p in
               [(2, [3, 3]), (7, [200, 200]), (9, [500, 500]), (11, [250, 250])]]
    assert [r['candidate_id'] for r in choose_candidates(records, (800, 800))] == [7, 9, 11]
    assert choose_candidates(records, (800, 800), ids=[2]) == [records[0]]
    with pytest.raises(ValueError):
        choose_candidates(records, (800, 800), ids=[99])


def test_40px_partition_and_radius_dependent_selection():
    edges = [0, 10, 20, 30, 40]
    ring, _, cells = assign_bins([0, 10, 20, 30, np.nextafter(40., 0), 40], 0, (0, 0), edges)
    np.testing.assert_array_equal(ring, [0, 1, 2, 3, 3, -1])
    np.testing.assert_array_equal(cells, [0, 16, 32, 48, 48, -1])
    center = (50.5, 50.5)
    labels = partition_labels((102, 102), center, edges)
    result, _ = validate_partition(labels, center, edges)
    assert result['passed'] and result['nonempty_cell_count'] == 64
    assert labels[51, 90] == -1  # Exactly 40 px to the right.
    records = [dict(candidate_id=1, center_px=[5, 5]),
               dict(candidate_id=2, center_px=[50, 50])]
    assert choose_candidates(records, (100, 100), count=1, radius=40) == [records[1]]


def test_all_candidates_preserves_border_points_and_original_ids():
    records = [dict(candidate_id=i, center_px=p) for i, p in
               [(9, [50, 50]), (3, [1, 1]), (7, [99, 99]), (1, [40, 40])]]
    selected = choose_candidates(records, (100, 100), radius=40, all_candidates=True)
    assert [r['candidate_id'] for r in selected] == [1, 3, 7, 9]
    assert selected[1] is records[1]
    with pytest.raises(ValueError):
        choose_candidates(records, (100, 100), ids=[9], all_candidates=True)
