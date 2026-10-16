"""Family safety and reproducible artifact contracts for the shape experiment."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from shapely.geometry import Polygon, box, mapping

from uav_convex_hull_experiment.cli import main, run_experiment, validate_config
from uav_convex_hull_experiment.metrics import aggregate, finite_statistics, shape_metrics
from uav_convex_hull_experiment.validation import family_report, guard_family, source_records


DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "configs" / "default.json"
CONCAVE = [[0., 0.], [4., 0.], [4., 4.], [2., 1.], [0., 4.]]


def feature(ident, polygon):
    return dict(type="Feature", properties=dict(region_id=ident), geometry=mapping(polygon))


def document(features):
    return dict(type="FeatureCollection", features=features)


def write_source(path, features):
    path.write_text(json.dumps(document(features), indent=2) + "\n", encoding="utf-8")
    return path


def configuration(source, **changes):
    config = json.loads(DEFAULT_CONFIG.read_text(encoding="utf-8"))
    config.update(geojson=str(source), image=None, figures=False,
                  warmups=0, samples=3, min_sample_ms=0.1)
    config.update(changes)
    return config


@pytest.fixture
def synthetic_source(tmp_path):
    polygons = [Polygon(np.asarray(CONCAVE) + [offset, 0.]) for offset in [0., 10., 20.]]
    return write_source(tmp_path / "source.geojson", [
        feature(ident, polygon) for ident, polygon in zip([30, 10, 20], polygons)
    ])


def test_family_report_detects_containment_not_just_boundary_crossing():
    report = family_report({7: box(0, 0, 4, 4), 2: box(1, 1, 2, 2)})
    assert not report["pairwise_disjoint"]
    assert report["n_overlapping_pairs"] == 1
    assert report["n_touching_pairs"] == 0
    assert report["pairs"] == [dict(region_a=2, region_b=7, relation="overlap", area_m2=1.)]
    assert report["sum_pair_overlap_area_m2"] == pytest.approx(1.)
    assert report["excess_multiplicity_area_m2"] == pytest.approx(1.)


@pytest.mark.parametrize("neighbour", [box(1, 0, 2, 1), box(1, 1, 2, 2)])
def test_edge_and_corner_contacts_are_reported_and_block_disjointness(neighbour):
    report = family_report({1: box(0, 0, 1, 1), 2: neighbour})
    assert report["n_touching_pairs"] == 1
    assert report["n_overlapping_pairs"] == 0
    assert report["pairs"][0]["area_m2"] == 0
    assert not report["pairwise_disjoint"]


def test_pair_overlap_sum_is_distinct_from_multiplicity_excess():
    report = family_report({1: box(0, 0, 3, 3), 2: box(1, 1, 2, 2), 3: box(1, 1, 2, 2)})
    assert report["sum_pair_overlap_area_m2"] == pytest.approx(3.)
    assert report["excess_multiplicity_area_m2"] == pytest.approx(2.)
    assert report["n_overlapping_pairs"] == 3


def test_guard_reaches_fixed_point_after_restoration_creates_new_conflict():
    originals = {1: box(0, 0, 1, 1), 2: box(3, 0, 4, 1), 3: box(6, 0, 7, 1)}
    # First A' and B' overlap. C' only intersects B after B is restored.
    transformed = {1: box(0, 0, 3, 1), 2: box(2, 0, 3, 1), 3: box(3.5, 0, 6.5, 1)}
    assert family_report(transformed)["pairs"] == [
        dict(region_a=1, region_b=2, relation="overlap", area_m2=1.)
    ]
    guarded, restored, report = guard_family(originals, transformed)
    assert report["status"] == "ok"
    assert report["iterations"] == 2
    assert report["pairwise_disjoint"]
    assert set(restored) == {1, 2, 3}
    assert restored[3] == ["overlap_with_region_2"]
    for ident, polygon in originals.items():
        assert guarded[ident].equals_exact(polygon, 0.)
    assert transformed[3].bounds == (3.5, 0., 6.5, 1.)


@pytest.mark.parametrize("second", [box(0.5, 0, 1.5, 1), box(1, 0, 2, 1)])
def test_guard_rejects_overlapping_or_touching_original_family(second):
    originals = {1: box(0, 0, 1, 1), 2: second}
    guarded, restored, report = guard_family(originals, originals)
    assert guarded == {} and restored == {}
    assert report["status"] == "invalid_original_family"
    assert report["iterations"] == 0
    assert not report["baseline"]["pairwise_disjoint"]


def test_guard_restores_missing_and_invalid_output_with_reasons():
    originals = {1: box(0, 0, 1, 1), 2: box(3, 0, 4, 1)}
    bad_output = Polygon([[3, 0], [4, 1], [3, 1], [4, 0]])
    guarded, restored, report = guard_family(originals, {2: bad_output}, {1: "collapsed"})
    assert report["status"] == "ok" and report["pairwise_disjoint"]
    assert restored[1] == ["invalid_output: collapsed"]
    assert set(restored) == {1, 2}
    assert all(guarded[k].equals(originals[k]) for k in originals)


def test_empty_family_is_valid():
    report = family_report({})
    assert report["pairwise_disjoint"]
    assert report["n_valid_regions"] == 0
    assert report["sum_pair_overlap_area_m2"] == 0
    assert report["excess_multiplicity_area_m2"] == 0


def test_shape_metrics_are_independent_geometric_differences():
    original = Polygon(CONCAVE)
    hull = original.convex_hull
    metrics = shape_metrics(original, hull)
    assert metrics["area_change_m2"] == pytest.approx(hull.area - original.area)
    assert metrics["lost_area_m2"] == 0
    assert metrics["added_area_m2"] == pytest.approx(hull.area - original.area)
    assert metrics["iou"] == pytest.approx(original.area / hull.area)
    assert metrics["hausdorff_boundary_approx_m"] > 0
    failed = shape_metrics(original, None)
    assert failed["area_before_m2"] == original.area and failed["iou"] is None


def test_statistics_ignore_unavailable_and_nonfinite_values():
    result = finite_statistics([None, float("nan"), float("inf"), 1., 3.])
    assert result == dict(min=1., median=2., p90=2.8, max=3., total=4.)
    totals = aggregate([dict(input_valid=True, output_valid=True, n_vertices_before=5,
                             n_vertices_after=4, n_vertices_guarded=4),
                        dict(input_valid=False, output_valid=False, n_vertices_before=None,
                             n_vertices_after=0)])
    assert totals["n_input_regions"] == 2 and totals["n_failed_outputs"] == 1
    assert totals["vertices_before"] == 5 and totals["vertices_after_valid"] == 4


def test_run_exports_reproducible_geometries_and_source_hash(synthetic_source, tmp_path):
    source_bytes = synthetic_source.read_bytes()
    config = configuration(synthetic_source)
    untouched_config = deepcopy(config)
    out_a, out_b = tmp_path / "run_a", tmp_path / "run_b"
    summary = run_experiment(config, out_a)
    run_experiment(config, out_b)
    assert config == untouched_config
    assert synthetic_source.read_bytes() == source_bytes
    assert summary["scope"] == "polygon shape only; no Voronoi evaluation"
    variant = summary["variants"]["convex_hull"]
    assert variant["n_input_regions"] == variant["n_valid_inputs"] == variant["n_valid_outputs"] == 3
    assert variant["n_failed_outputs"] == 0 and variant["n_restored_regions"] == 0
    assert variant["vertices_before"] == 15 and variant["vertices_after_valid"] == 12
    assert variant["raw_family"]["pairwise_disjoint"]
    assert variant["guarded_family"]["status"] == "ok"
    assert {p.name for p in out_a.iterdir()} == {"figures", "geometry", "metrics", "logs"}
    assert not list((out_a / "figures").rglob("*.png"))
    for name in ["source.geojson", "convex_hull_raw.geojson", "convex_hull_guarded.geojson"]:
        assert (out_a / "geometry" / name).read_bytes() == (out_b / "geometry" / name).read_bytes()
    raw = json.loads((out_a / "geometry" / "convex_hull_raw.geojson").read_text(encoding="utf-8"))
    assert [f["properties"]["region_id"] for f in raw["features"]] == [10, 20, 30]
    manifest = json.loads((out_a / "metrics" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source_sha256"] == hashlib.sha256(source_bytes).hexdigest()
    assert manifest["image_sha256"] is None
    for relative, expected_hash in manifest["outputs_sha256"].items():
        assert hashlib.sha256((out_a / relative).read_bytes()).hexdigest() == expected_hash
    assert (out_a / "logs" / "run.log").is_file()


def test_existing_output_is_never_overwritten(synthetic_source, tmp_path):
    destination = tmp_path / "existing"
    destination.mkdir()
    sentinel = destination / "sentinel.txt"
    sentinel.write_text("preserve", encoding="utf-8")
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        run_experiment(configuration(synthetic_source), destination)
    assert sentinel.read_text(encoding="utf-8") == "preserve"
    assert list(destination.iterdir()) == [sentinel]


def test_unsupported_features_keep_ids_and_explicit_diagnostics(tmp_path):
    valid = feature(1, box(0, 0, 1, 1))
    hole = feature(77, Polygon(box(3, 0, 5, 2).exterior.coords,
                               [box(3.5, 0.5, 4, 1).exterior.coords]))
    multi = dict(type="Feature", properties=dict(region_id=88),
                 geometry=dict(type="MultiPolygon", coordinates=[[mapping(box(7, 0, 8, 1))["coordinates"][0]]]))
    source = write_source(tmp_path / "unsupported.geojson", [valid, hole, multi])
    records = source_records(json.loads(source.read_text(encoding="utf-8")))
    assert [r["region_id"] for r in records] == [1, 77, 88]
    summary = run_experiment(configuration(source), tmp_path / "unsupported_run")
    variant = summary["variants"]["convex_hull"]
    assert variant["n_input_regions"] == 3 and variant["n_failed_outputs"] == 2
    diagnostics = json.loads((tmp_path / "unsupported_run/geometry/convex_hull_diagnostics.json").read_text(encoding="utf-8"))
    assert {r["region_id"]: r["status"] for r in diagnostics} == {
        77: "unsupported_holes", 88: "unsupported_multi_components"
    }
    assert all(not r["output_valid"] and r["vertices"] == [] for r in diagnostics)


def test_invalid_baseline_is_exported_but_guarded_family_is_blocked(tmp_path):
    source = write_source(tmp_path / "overlap.geojson", [
        feature(1, box(0, 0, 2, 2)), feature(2, box(1, 0, 3, 2)), feature(3, box(10, 0, 11, 1))
    ])
    out = tmp_path / "overlap_run"
    summary = run_experiment(configuration(source), out)
    variant = summary["variants"]["convex_hull"]
    assert variant["n_valid_outputs"] == 3
    assert variant["guarded_family"]["status"] == "invalid_original_family"
    assert not summary["baseline_family"]["pairwise_disjoint"]
    guarded = json.loads((out / "geometry/convex_hull_guarded.geojson").read_text(encoding="utf-8"))
    assert guarded["features"] == []


def test_selection_rejects_unknown_ids_before_creating_output(synthetic_source, tmp_path):
    out = tmp_path / "unknown_selection"
    with pytest.raises(ValueError, match="unknown region IDs"):
        run_experiment(configuration(synthetic_source, region_ids=[999]), out)
    assert not out.exists()


@pytest.mark.parametrize("change", [
    {"unknown_parameter": 1}, {"gsd": 0}, {"gsd": True},
    {"min_sample_ms": float("nan")}, {"warmups": -1}, {"samples": 0},
    {"hausdorff_densify": 1.1}, {"area_abs_tol_m2": -1}, {"area_rel_tol": True},
    {"figures": "false"}, {"epsilons": [0, 0]}, {"epsilon_mode": "unknown"},
])
def test_invalid_configuration_is_rejected_before_output(synthetic_source, tmp_path, change):
    out = tmp_path / "invalid_config"
    with pytest.raises(ValueError):
        run_experiment(configuration(synthetic_source, **change), out)
    assert not out.exists()


def test_cli_reports_errors_with_exit_status_two(synthetic_source, tmp_path, capsys):
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps(configuration(synthetic_source)), encoding="utf-8")
    assert main(["--config", str(config_file), "--epsilon", "1"]) == 2
    assert "only to RDP" in capsys.readouterr().err
    destination = tmp_path / "existing_run"
    destination.mkdir()
    assert main(["--config", str(config_file), "--out", str(destination)]) == 2
    assert "refusing to overwrite" in capsys.readouterr().err


def test_validate_config_accepts_default_and_complete_synthetic_overrides(synthetic_source):
    validate_config(configuration(synthetic_source))
