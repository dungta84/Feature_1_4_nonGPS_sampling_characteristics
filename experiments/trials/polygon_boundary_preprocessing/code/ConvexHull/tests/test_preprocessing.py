"""Geometry contracts checked against GEOS/Shapely, independently of CGAL."""
import math

import numpy as np
import pytest
from shapely.geometry import Polygon

from uav_convex_hull_experiment import (
    METHOD, backend_info, benchmark_polygon, transform_polygon,
)


CONCAVE = np.array([[0., 0.], [4., 0.], [4., 4.], [2., 1.], [0., 4.]])


def assert_hull_matches_reference(vertices):
    original = np.asarray(vertices, dtype=np.float64)
    record = transform_polygon(original, region_id=37)
    assert record["status"] == "ok", record
    assert record["input_valid"] and record["output_valid"]
    assert record["region_id"] == 37
    output = np.asarray(record["vertices"], dtype=np.float64)
    hull = Polygon(output)
    reference = Polygon(original).convex_hull
    assert hull.is_valid and hull.exterior.is_ccw
    assert hull.equals(reference)
    assert hull.covers(Polygon(original))
    assert tuple(output[0]) == min(map(tuple, output))
    assert tuple(output[0]) != tuple(output[-1])
    assert set(map(tuple, output)).issubset(set(map(tuple, original)))
    assert record["n_vertices_after"] == len(output)
    for key in ["validation_us", "preparation_us", "algorithm_us", "native_export_us"]:
        assert math.isfinite(record[key]) and record[key] >= 0
    return record


@pytest.mark.parametrize("vertices", [
    CONCAVE,
    [[0, 0], [2, 0], [2, 2], [0, 2]],
    [[0, 0], [1, 0], [2, 0], [2, 2], [0, 2]],
    [[0, 0], [1, 0], [0, 1]],
    [[0., 0.], [1., 0.], [1., 1.e-14], [0., 1.e-14]],
])
def test_hull_matches_independent_reference(vertices):
    assert_hull_matches_reference(vertices)


def test_closed_ring_is_normalized_once_and_input_unchanged():
    closed = np.vstack([CONCAVE, CONCAVE[0]])
    snapshot = closed.copy()
    record = assert_hull_matches_reference(closed)
    assert record["n_vertices_before"] == len(CONCAVE)
    np.testing.assert_array_equal(closed, snapshot)
    assert record["vertices"] == transform_polygon(CONCAVE)["vertices"]


def test_winding_and_start_do_not_change_serialized_hull():
    expected = transform_polygon(CONCAVE)["vertices"]
    for index in range(len(CONCAVE)):
        for vertices in [np.roll(CONCAVE, index, axis=0), np.roll(CONCAVE[::-1], index, axis=0)]:
            assert transform_polygon(vertices)["vertices"] == expected


@pytest.mark.parametrize("vertices,status", [
    ([], "invalid_insufficient_vertices"),
    ([[0, 0], [1, 0]], "invalid_insufficient_vertices"),
    ([[0, 0], [1, 0], [2, 0]], "invalid_degenerate"),
    ([[0, 0], [2, 2], [0, 2], [2, 0]], "invalid_not_simple"),
    ([[0, 0], [1, 0], [1, 1], [1, 0], [0, 1]], "invalid_repeated_vertices"),
    ([[0, 0], [1, 0], [1, 1], [0, 0], [0, 0]], "invalid_repeated_vertices"),
    ([[0, 0], [1, 0], [math.nan, 1]], "invalid_nonfinite_coordinates"),
    ([[0, 0], [1, 0], [math.inf, 1]], "invalid_nonfinite_coordinates"),
    ([1, 2, 3], "invalid_coordinates"),
    ([["0", "0"], ["1", "0"], ["0", "1"]], "invalid_coordinates"),
    ([CONCAVE.tolist(), CONCAVE.tolist()], "invalid_coordinates"),
    ({"type": "Polygon", "coordinates": [CONCAVE.tolist()]}, "invalid_coordinates"),
])
def test_invalid_input_never_produces_repaired_geometry(vertices, status):
    record = transform_polygon(vertices, region_id=91)
    assert record["region_id"] == 91
    assert record["status"] == status
    assert record["reason"]
    assert not record["input_valid"] and not record["output_valid"]
    assert record["vertices"] == []
    assert record["n_vertices_after"] == 0
    assert record["algorithm_us"] is None and record["native_export_us"] is None


def test_configurable_interface_does_not_chain_rdp():
    expected = transform_polygon(CONCAVE)["vertices"]
    assert transform_polygon(CONCAVE, epsilon=1000., epsilon_mode="meters", gsd=0.2)["vertices"] == expected
    assert METHOD == "ConvexHull"


def test_seeded_simple_radial_polygons_match_reference():
    generator = np.random.default_rng(4711)
    for count in [7, 19, 61]:
        angles = np.linspace(0., 2. * np.pi, count, endpoint=False)
        radii = generator.uniform(0.4, 1.0, count)
        vertices = np.column_stack([radii * np.cos(angles), radii * np.sin(angles)])
        assert_hull_matches_reference(vertices)


def test_backend_reports_actual_implementation():
    info = backend_info()
    assert info["algorithm"] == "CGAL::ch_melkman"
    assert "Exact_predicates_exact_constructions_kernel" in info["kernel"]
    assert info["cgal_version"] and info["compiler_version"]
    assert info["cpp_standard"] >= 201703
    assert info["clock"] == "std::chrono::steady_clock"
    assert info["clock_period_ns"] > 0


def test_native_benchmark_reports_valid_call_statistics():
    result = benchmark_polygon(CONCAVE, warmups=1, samples=3, min_sample_ms=0.1)
    assert result["status"] == "ok", result
    assert result["input_valid"]
    assert result["iterations_per_sample"] >= 1
    assert len(result["samples_us"]) == 3
    assert all(math.isfinite(sample) and sample > 0 for sample in result["samples_us"])
    assert result["median_us"] == pytest.approx(np.median(result["samples_us"]))
    assert result["p90_us"] == pytest.approx(np.quantile(result["samples_us"], 0.9))
    assert "only" in result["timed_scope"]


def test_benchmark_does_not_time_invalid_geometry():
    result = benchmark_polygon([[0, 0], [1, 0], [2, 0]], samples=1, min_sample_ms=0.1)
    assert result["status"] == "invalid_degenerate"
    assert result["samples_us"] == []
    assert result["median_us"] is None and result["p90_us"] is None
    assert result["iterations_per_sample"] == 0


@pytest.mark.parametrize("configuration", [
    {"warmups": -1}, {"warmups": 0.5}, {"warmups": True},
    {"samples": 0}, {"samples": 2.5}, {"samples": False},
    {"min_sample_ms": 0}, {"min_sample_ms": math.nan}, {"min_sample_ms": math.inf},
])
def test_benchmark_rejects_invalid_configuration(configuration):
    with pytest.raises(ValueError):
        benchmark_polygon(CONCAVE, **configuration)
