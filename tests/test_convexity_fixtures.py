"""Independent positive-control fixtures for CGAL convexity detection only."""
import copy
import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from PIL import Image

from gvd_uav.polygon_convexity import classify_geojson, classify_polygon


FIXTURES = Path(__file__).resolve().parent / "fixtures/convexity"
DATASET = FIXTURES / "synthetic_convex_polygons.geojson"
CANVAS = FIXTURES / "coordinate_canvas.png"
GENERATOR = FIXTURES / "generate_convex_fixtures.py"
TOOLS = runpy.run_path(str(GENERATOR))
CERTIFY = TOOLS["certify_convex_ring"]


@pytest.fixture(scope="module")
def document():
    return json.loads(DATASET.read_text(encoding="utf-8"))


def test_fixture_inventory_and_independent_exact_certificates(document):
    features = document["features"]
    assert document["type"] == "FeatureCollection"
    assert document["metadata"]["synthetic"] is True
    assert document["metadata"]["domain"] == [0.0, 87.6, 0.0, 109.5]
    assert [f["properties"]["region_id"] for f in features] == list(range(1, 21))
    assert sum(f["properties"]["expected_n_vertices"] for f in features) == 420
    assert {10, 20, 50, 100} <= {f["properties"]["expected_n_vertices"] for f in features}
    orientations = [f["properties"]["expected_orientation"] for f in features]
    assert orientations.count("CW") == orientations.count("CCW") == 10
    for feature in features:
        props, geometry = feature["properties"], feature["geometry"]
        assert geometry["type"] == "Polygon" and len(geometry["coordinates"]) == 1
        ring = geometry["coordinates"][0]
        certificate = CERTIFY(ring)
        assert certificate["is_simple"] is True
        assert certificate["is_convex"] is props["expected_is_convex"] is True
        assert certificate["n_vertices"] == props["expected_n_vertices"]
        assert certificate["orientation"] == props["expected_orientation"]
        assert certificate["collinear_boundary_vertices"] == props["expected_n_collinear_vertices"]
        assert certificate["area"] > 0
        assert certificate["supporting_half_plane_checks"] == props["expected_n_vertices"] ** 2
        assert all(0 <= x <= 87.6 and 0 <= y <= 109.5 for x, y in ring)


@pytest.mark.parametrize("region_id", range(1, 21))
def test_cgal_agrees_with_independent_positive_control(document, region_id):
    feature = document["features"][region_id - 1]
    props = feature["properties"]
    ring = feature["geometry"]["coordinates"][0]
    original = copy.deepcopy(ring)
    result = classify_polygon(ring, region_id=region_id)
    assert result["region_id"] == region_id
    assert result["validation_status"] == "valid"
    assert result["is_valid"] is True
    assert result["is_convex"] is props["expected_is_convex"] is True
    assert result["n_vertices"] == props["expected_n_vertices"]
    assert result["n_distinct_vertices"] == props["expected_n_vertices"]
    assert result["n_reflex_vertices"] == 0
    assert result["area"] > 0
    assert result["closing_vertex_removed"] is True
    assert result["original_winding"] == props["expected_orientation"]
    assert result["orientation_reversed"] is (props["expected_orientation"] == "CW")
    assert ring == original


def test_cgal_batch_preserves_metadata_and_geometry(document):
    original = copy.deepcopy(document)
    result = classify_geojson(document)
    assert len(result) == 20
    assert [record["region_id"] for record in result] == list(range(1, 21))
    assert all(record["is_valid"] and record["is_convex"] is True for record in result)
    assert sum(record["n_vertices"] for record in result) == 420
    assert document == original


@pytest.mark.parametrize(
    "ring",
    [
        [[0, 0], [3, 0], [3, 1], [1, 1], [1, 3], [0, 3], [0, 0]],
        [[0, 0], [3, 3], [0, 2], [2, 0], [0, 0]],
        [[0, 0], [1, 0], [2, 0], [0, 0]],
        [[0, 0], [2, 0], [2, 2], [0, 0], [0, 2], [0, 0]],
        [[0, 0], [1, 1e-12], [2, 0], [2, 2], [0, 2], [0, 0]],
    ],
    ids=["concave", "crossing", "zero_area", "repeated", "tiny_inward_dent"],
)
def test_independent_certificate_rejects_negative_controls(ring):
    """Expected positives cannot be certified by a permissive or constant labeler."""
    with pytest.raises(ValueError):
        CERTIFY(ring)


def test_collinear_fixtures_retain_their_edge_vertices(document):
    selected = [f for f in document["features"] if "collinear" in f["properties"]["shape_type"]]
    assert len(selected) == 2
    assert [CERTIFY(f["geometry"]["coordinates"][0])["collinear_boundary_vertices"]
            for f in selected] == [2, 3]
    assert all(f["properties"]["expected_n_vertices"] == 6 for f in selected)


def test_generator_reproduces_artifacts_without_touching_checked_in_files(tmp_path):
    before = (DATASET.read_bytes(), CANVAS.read_bytes())
    generated = tmp_path / "fixture.geojson"
    canvas = tmp_path / "canvas.png"
    command = [sys.executable, "-B", str(GENERATOR), "--output", str(generated),
               "--canvas", str(canvas)]
    subprocess.run(command, check=True, capture_output=True, text=True)
    assert generated.read_bytes() == before[0]
    assert canvas.read_bytes() == before[1]
    subprocess.run(command + ["--check"], check=True, capture_output=True, text=True)
    refused = subprocess.run(command, capture_output=True, text=True)
    assert refused.returncode == 2
    assert "refusing to overwrite" in refused.stderr
    assert generated.read_bytes() == before[0]
    assert canvas.read_bytes() == before[1]
    assert (DATASET.read_bytes(), CANVAS.read_bytes()) == before


def test_canvas_is_plain_white_synthetic_rgb_image():
    with Image.open(CANVAS) as image:
        assert image.size == (876, 1095)
        assert image.mode == "RGB"
        assert image.getextrema() == ((255, 255), (255, 255), (255, 255))
