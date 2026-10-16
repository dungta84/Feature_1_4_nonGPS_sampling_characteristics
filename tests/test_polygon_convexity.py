"""CGAL convexity tests with hand-verified geometry and GeoJSON validation.

These tests exercise detection only: no convex partition or Voronoi operation
is involved, and the historical dataset's classification is not hardcoded.
"""

import copy
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from gvd_uav.polygon_convexity import (DEFAULT_IMAGE, classify_geojson,
                                      classify_polygon, run_classification)


TRIANGLE = [[0.0, 0.0], [3.0, 0.0], [0.0, 2.0]]
RECTANGLE = [[0.0, 0.0], [3.0, 0.0], [3.0, 2.0], [0.0, 2.0]]
L_SHAPE = [[0, 0], [3, 0], [3, 1], [1, 1], [1, 3], [0, 3]]
U_SHAPE = [[0, 0], [3, 0], [3, 3], [2, 3], [2, 1], [1, 1], [1, 3], [0, 3]]


@pytest.mark.parametrize("reverse", [False, True], ids=["CCW", "CW"])
@pytest.mark.parametrize(
    "vertices,convex,reflex,area",
    [
        (TRIANGLE, True, 0, 3.0),
        (RECTANGLE, True, 0, 6.0),
        (L_SHAPE, False, 1, 5.0),
        (U_SHAPE, False, 2, 7.0),
    ],
    ids=["triangle", "rectangle", "L", "U"],
)
def test_hand_verified_shapes_in_both_windings(vertices, convex, reflex, area, reverse):
    """Winding normalization preserves area and the known reflex count."""
    ring = np.asarray(vertices, dtype=float)
    if reverse:
        ring = ring[::-1].copy()
    original = ring.copy()
    result = classify_polygon(ring, region_id=42)

    assert result["region_id"] == 42
    assert result["validation_status"] == "valid"
    assert result["is_valid"] is True
    assert result["is_convex"] is convex
    assert result["n_vertices"] == len(vertices)
    assert result["n_distinct_vertices"] == len(vertices)
    assert result["n_reflex_vertices"] == reflex
    assert result["area"] == pytest.approx(area)
    assert result["original_winding"] == ("CW" if reverse else "CCW")
    assert result["orientation_reversed"] is reverse
    assert result["closing_vertex_removed"] is False
    for key in ("validation_time_us", "convexity_time_us", "reflex_time_us"):
        assert np.isfinite(result[key]) and result[key] >= 0.0
    np.testing.assert_array_equal(ring, original)


def test_collinear_boundary_vertex_is_preserved_and_not_reflex():
    """A redundant vertex on an edge is valid and does not create concavity."""
    vertices = [[0, 0], [1, 0], [3, 0], [3, 2], [0, 2]]
    result = classify_polygon(vertices)
    assert result["is_valid"] is True
    assert result["is_convex"] is True
    assert result["n_vertices"] == 5
    assert result["n_reflex_vertices"] == 0
    assert result["area"] == pytest.approx(6.0)


@pytest.mark.parametrize("reverse", [False, True], ids=["CCW", "CW"])
def test_closing_duplicate_is_removed_only_in_working_copy(reverse):
    vertices = copy.deepcopy(RECTANGLE)
    if reverse:
        vertices.reverse()
    vertices.append(copy.deepcopy(vertices[0]))
    original = copy.deepcopy(vertices)
    result = classify_polygon(vertices, region_id=12)
    assert result["is_valid"] is True
    assert result["closing_vertex_removed"] is True
    assert result["n_vertices"] == 4
    assert result["n_distinct_vertices"] == 4
    assert result["area"] == pytest.approx(6.0)
    assert vertices == original


def test_self_intersection_with_nonzero_signed_area_is_invalid():
    """A crossing ring cannot pass merely because its signed area is nonzero."""
    vertices = [[0, 0], [3, 3], [0, 2], [2, 0]]
    result = classify_polygon(vertices, region_id=17)
    assert result["region_id"] == 17
    assert result["is_valid"] is False
    assert result["validation_status"] == "invalid_not_simple"
    assert result["is_convex"] is None
    assert result["n_reflex_vertices"] is None


@pytest.mark.parametrize(
    "vertices,status",
    [
        ([], "invalid_insufficient_vertices"),
        ([[0, 0], [1, 0]], "invalid_insufficient_vertices"),
        ([[0, 0], [1, 0], [0, 0]], "invalid_insufficient_vertices"),
        ([[0, 0], [1, 0], [2, 0]], "invalid_degenerate"),
        ([[0, 0], [2, 0], [2, 2], [0, 0], [0, 2]], "invalid_repeated_vertices"),
        ([[0, 0], [2, 0], [2, 0], [0, 2]], "invalid_repeated_vertices"),
    ],
    ids=["empty", "two_points", "two_distinct", "collinear", "repeated", "zero_edge"],
)
def test_degenerate_or_repeated_vertices_are_not_silently_repaired(vertices, status):
    result = classify_polygon(vertices)
    assert result["is_valid"] is False
    assert result["validation_status"] == status
    assert result["is_convex"] is None
    assert result["n_reflex_vertices"] is None


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf")])
def test_nonfinite_coordinates_are_explicitly_rejected(bad):
    result = classify_polygon([[0, 0], [bad, 0], [0, 1]])
    assert result["validation_status"] == "invalid_nonfinite_coordinates"
    assert result["is_valid"] is False
    assert result["is_convex"] is None


def test_small_nonzero_area_is_valid_without_arbitrary_area_tolerance():
    """A representable tiny triangle is not a degenerate line."""
    result = classify_polygon([[0, 0], [1e-8, 0], [0, 1e-8]])
    assert result["is_valid"] is True
    assert result["is_convex"] is True
    assert result["area"] == pytest.approx(5e-17, rel=1e-12, abs=0.0)


def _feature(region_id=1, geometry=None):
    ring = copy.deepcopy(RECTANGLE)
    ring.append(copy.deepcopy(ring[0]))
    return {
        "type": "Feature",
        "properties": {"region_id": region_id},
        "geometry": geometry or {"type": "Polygon", "coordinates": [ring]},
    }


def _collection(*features):
    return {"type": "FeatureCollection", "features": list(features)}


@pytest.mark.parametrize(
    "geometry,status",
    [
        (
            {"type": "Polygon", "coordinates": [RECTANGLE, TRIANGLE]},
            "unsupported_holes",
        ),
        (
            {"type": "MultiPolygon", "coordinates": [[RECTANGLE], [TRIANGLE]]},
            "unsupported_multi_components",
        ),
    ],
    ids=["holes", "multi_components"],
)
def test_geojson_unsupported_topology_is_recorded_without_dropping_feature(geometry, status):
    document = _collection(_feature(9, geometry), _feature(11))
    original = copy.deepcopy(document)
    results = classify_geojson(document)
    assert [result["region_id"] for result in results] == [9, 11]
    assert results[0]["validation_status"] == status
    assert results[0]["is_valid"] is False
    assert results[0]["is_convex"] is None
    assert results[1]["is_valid"] is True
    assert document == original


@pytest.mark.parametrize("region_id", [None, "1", 1.25, True])
def test_geojson_noninteger_region_ids_are_invalid(region_id):
    result = classify_geojson(_collection(_feature(region_id)))[0]
    assert result["validation_status"] == "invalid_region_id"
    assert result["is_valid"] is False
    assert result["is_convex"] is None


def test_geojson_missing_region_id_is_invalid():
    feature = _feature()
    del feature["properties"]["region_id"]
    result = classify_geojson(_collection(feature))[0]
    assert result["validation_status"] == "invalid_region_id"
    assert result["is_valid"] is False
    assert result["is_convex"] is None


def test_geojson_all_duplicate_ids_are_invalid():
    results = classify_geojson(_collection(_feature(7), _feature(7), _feature(8)))
    assert [result["region_id"] for result in results] == [7, 7, 8]
    assert [result["validation_status"] for result in results] == [
        "invalid_region_id", "invalid_region_id", "valid"
    ]


def test_geojson_unclosed_ring_is_not_silently_closed():
    feature = _feature(4, {"type": "Polygon", "coordinates": [RECTANGLE]})
    result = classify_geojson(_collection(feature))[0]
    assert result["validation_status"] == "invalid_ring_not_closed"
    assert result["is_valid"] is False
    assert result["is_convex"] is None


def test_report_preserves_invalid_features_and_existing_artifacts(tmp_path):
    """CSV/JSON agree, malformed geometry stays explicit, outputs are protected."""
    document = _collection(
        _feature(1),
        _feature(2, {"type": "Polygon", "coordinates": [L_SHAPE + [L_SHAPE[0]]]}),
        _feature(3, {"type": "Polygon", "coordinates": None}),
        _feature(4, {"type": "MultiPolygon", "coordinates": None}),
    )
    source = tmp_path / "input.geojson"
    source.write_text(json.dumps(document), encoding="utf-8")
    original = source.read_bytes()
    destination = tmp_path / "report"
    summary = run_classification(source, DEFAULT_IMAGE, destination, repetitions=2, warmups=0)
    assert summary["counts"] == dict(total=4, valid=2, invalid=1, unsupported=1,
                                     invalid_or_unsupported=2, convex=1, nonconvex=1)
    assert summary["dataset"]["sha256"] == hashlib.sha256(original).hexdigest()
    assert source.read_bytes() == original
    with (destination / "metrics/convexity_classification.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["region_id"] for row in rows] == ["1", "2", "3", "4"]
    assert rows[2]["is_convex"] == rows[3]["is_convex"] == ""
    outputs = [Path(p) for p in summary["outputs"].values()]
    before = [p.read_bytes() for p in outputs]
    with pytest.raises(FileExistsError):
        run_classification(source, DEFAULT_IMAGE, destination, repetitions=2, warmups=0)
    assert [p.read_bytes() for p in outputs] == before


@pytest.mark.parametrize(
    "vertices",
    [
        [[0, 0, 4], [1, 0, 4], [0, 1, 4]],
        [[0], [1], [2]],
        [[0, 0], [1, 0, 2], [0, 1]],
        [[0, 0], ["bad", 0], [0, 1]],
    ],
    ids=["three_dimensional", "one_dimensional", "ragged", "nonnumeric"],
)
def test_geojson_invalid_coordinate_shapes_are_explicit(vertices):
    geometry = {"type": "Polygon", "coordinates": [vertices]}
    result = classify_geojson(_collection(_feature(3, geometry)))[0]
    assert result["region_id"] == 3
    assert result["validation_status"] == "invalid_coordinates"
    assert result["is_valid"] is False
    assert result["is_convex"] is None


def test_historical_crowns_preserve_ids_and_vertex_inventory():
    """Classify the exact historical input, without assuming convexity counts."""
    path = Path(__file__).resolve().parents[1] / "experiments/algorithm_1/testing/phase_08_localization/results/trials/output_steps/C_k_crowns.geojson"
    document = json.loads(path.read_text(encoding="utf-8"))
    original = copy.deepcopy(document)
    results = classify_geojson(document)
    assert len(results) == 106
    assert [result["region_id"] for result in results] == list(range(1, 107))
    assert all(result["is_valid"] for result in results)
    assert all(result["closing_vertex_removed"] for result in results)
    assert sum(result["n_vertices"] for result in results) == 8205
    assert all(result["is_convex"] in (True, False) for result in results)
    assert all(
        result["is_convex"] == (result["n_reflex_vertices"] == 0)
        for result in results
    )
    assert document == original
