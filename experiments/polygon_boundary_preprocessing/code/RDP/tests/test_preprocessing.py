"""Geometry and precision contracts for the standalone OpenCV RDP backend."""
import copy
import math

import numpy as np
import pytest
from gvd_uav.polygon_convexity import classify_polygon
from shapely.geometry import Polygon

from uav_rdp_experiment import (METHOD, backend_info, benchmark_polygon,
                                transform_polygon)

RECTANGLE = [[0.0, 0.0], [3.0, 0.0], [3.0, 2.0], [0.0, 2.0]]
L_SHAPE = [[0.0, 0.0], [3.0, 0.0], [3.0, 1.0],
           [1.0, 1.0], [1.0, 3.0], [0.0, 3.0]]


def test_backend_is_the_requested_native_algorithm():
    metadata = backend_info()
    assert METHOD == "RDP"
    assert metadata["algorithm"] == "cv::approxPolyDP(closed=true)"
    assert metadata["opencv_version"]
    assert metadata["cpp_standard"] == 17
    assert metadata["build_type"] == "Release"
    assert metadata["clock_is_steady"] is True


def test_zero_epsilon_can_remove_collinear_vertices_without_shape_change():
    ring = [[0, 0], [1, 0], [3, 0], [3, 2], [0, 2]]
    record = transform_polygon(ring, region_id=19, epsilon=0)
    assert record["status"] == "ok"
    assert record["region_id"] == 19
    assert record["n_vertices_before"] == 5
    assert record["n_vertices_after"] == 4
    assert Polygon(record["vertices"]).equals(Polygon(ring))
    assert classify_polygon(record["vertices"])["original_winding"] == "CCW"


@pytest.mark.parametrize("epsilon", [0, 0.5, 1, 2, 3, 5])
def test_default_pixel_epsilon_values_are_recorded_and_keep_source_vertices(epsilon):
    record = transform_polygon(L_SHAPE, epsilon=epsilon)
    assert record["status"] == "ok"
    assert record["epsilon_m"] == pytest.approx(epsilon * 0.1)
    assert record["n_vertices_after"] <= record["n_vertices_before"]
    assert set(map(tuple, record["vertices"])) <= set(map(tuple, L_SHAPE))
    for key in ("validation_us", "preparation_us", "algorithm_us", "native_export_us",
                "conversion_error_m"):
        assert math.isfinite(record[key]) and record[key] >= 0


@pytest.mark.parametrize("epsilon", [-1, float("nan"), float("inf"), True, "invalid"])
def test_invalid_epsilon_is_diagnostic(epsilon):
    record = transform_polygon(RECTANGLE, epsilon=epsilon)
    assert record["status"] == "invalid_parameters"
    assert record["input_valid"] is True
    assert record["output_valid"] is False
    assert record["vertices"] == []
    assert record["reason"]


@pytest.mark.parametrize("gsd", [0, -0.1, float("nan"), float("inf"), True])
def test_invalid_gsd_is_rejected_even_for_metres(gsd):
    record = transform_polygon(RECTANGLE, epsilon_mode="metres", gsd=gsd)
    assert record["status"] == "invalid_parameters"


def test_unknown_units_and_out_of_range_perimeter_ratio_are_explicit():
    assert transform_polygon(RECTANGLE, epsilon_mode="unknown")["status"] == "invalid_parameters"
    assert transform_polygon(RECTANGLE, epsilon=1.01,
                             epsilon_mode="perimeter_ratio")["status"] == "invalid_parameters"


def test_three_epsilon_units_produce_identical_geometry_at_equivalent_distances():
    # Original rectangle perimeter is exactly 10 m.
    results = [transform_polygon(RECTANGLE, epsilon=1, epsilon_mode="pixels"),
               transform_polygon(RECTANGLE, epsilon=0.1, epsilon_mode="metres"),
               transform_polygon(RECTANGLE, epsilon=0.01, epsilon_mode="perimeter_ratio")]
    assert all(record["epsilon_m"] == pytest.approx(0.1) for record in results)
    assert results[0]["vertices"] == results[1]["vertices"] == results[2]["vertices"]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("start", range(len(L_SHAPE)))
def test_winding_and_start_vertex_do_not_change_canonical_result(reverse, start):
    reference = transform_polygon(L_SHAPE, epsilon=3)["vertices"]
    ring = copy.deepcopy(L_SHAPE)
    if reverse:
        ring.reverse()
    ring = ring[start:] + ring[:start]
    ring.append(copy.deepcopy(ring[0]))
    snapshot = copy.deepcopy(ring)
    record = transform_polygon(ring, epsilon=3)
    assert record["status"] == "ok"
    assert record["vertices"] == reference
    assert ring == snapshot


def test_large_map_offset_preserves_exact_original_double_subset_and_input():
    # Local centering should preserve usable detail despite the 1e9 m offset.
    ring = np.asarray(L_SHAPE, dtype=np.float64) + [1e9 + 0.123456789, 1e9 + 0.987654321]
    snapshot = ring.copy()
    record = transform_polygon(ring, epsilon=3)
    assert record["status"] == "ok"
    assert set(map(tuple, record["vertices"])) <= set(map(tuple, snapshot.tolist()))
    np.testing.assert_array_equal(ring, snapshot)


def test_float32_conversion_collisions_are_rejected_before_rdp():
    ring = [[0.0, 0.0], [1.0, 0.0], [1.0 + 1e-8, 0.0],
            [1.0, 1.0], [0.0, 1.0]]
    assert classify_polygon(ring)["is_valid"]
    record = transform_polygon(ring)
    assert record["input_valid"] is True
    assert record["status"] == "invalid_conversion"
    assert "collide" in record["reason"]
    assert record["algorithm_us"] is None


def test_excessive_epsilon_keeps_degenerate_raw_output_for_diagnosis():
    record = transform_polygon(RECTANGLE, epsilon=1000, epsilon_mode="metres")
    assert record["input_valid"] is True
    assert record["output_valid"] is False
    assert record["status"].startswith("invalid_")
    assert 1 <= record["n_vertices_after"] < 3
    assert len(record["vertices"]) == record["n_vertices_after"]
    assert set(map(tuple, record["vertices"])) <= set(map(tuple, RECTANGLE))


@pytest.mark.parametrize("ring,status", [
    ([], "invalid_insufficient_vertices"),
    ([[0, 0], [1, 0], [2, 0]], "invalid_degenerate"),
    ([[0, 0], [3, 3], [0, 2], [2, 0]], "invalid_not_simple"),
    ([[0, 0], [2, 0], [2, 0], [0, 2]], "invalid_repeated_vertices"),
    ([[0, 0], [float("nan"), 0], [0, 1]], "invalid_nonfinite_coordinates"),
    ([[0, 0], ["bad", 0], [0, 1]], "invalid_coordinates"),
])
def test_exact_input_validation_is_used_without_repair(ring, status):
    record = transform_polygon(ring)
    assert record["status"] == status
    assert record["input_valid"] is False
    assert record["vertices"] == []
    assert record["algorithm_us"] is None


def test_native_benchmark_has_real_batches_and_can_measure_degenerate_output():
    result = benchmark_polygon(RECTANGLE, epsilon=1000, epsilon_mode="metres",
                               warmups=1, samples=3, min_sample_ms=0.2)
    assert result["benchmark_status"] == "ok"
    assert result["input_valid"] is True
    assert result["output_valid"] is False
    assert len(result["samples_us"]) == 3
    assert result["iterations_per_sample"] >= 1
    assert 0 < result["median_us"] <= result["p90_us"]
    assert result["clock_is_steady"] is True
    assert "excludes validation" in result["measurement"]


@pytest.mark.parametrize("parameters", [
    {"warmups": -1}, {"warmups": 0.5}, {"samples": 0}, {"samples": True},
    {"min_sample_ms": 0}, {"min_sample_ms": float("nan")},
])
def test_invalid_benchmark_settings_are_diagnostic(parameters):
    record = benchmark_polygon(RECTANGLE, **parameters)
    assert record["benchmark_status"] == "invalid_parameters"
    assert record["median_us"] is None
