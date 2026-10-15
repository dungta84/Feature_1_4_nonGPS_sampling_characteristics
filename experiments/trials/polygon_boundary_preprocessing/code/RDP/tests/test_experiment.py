"""End-to-end RDP export, units, diagnostics and reproducibility checks."""
import copy
import csv
import hashlib
import json
from pathlib import Path

import pytest
from shapely.geometry import Polygon, shape

from uav_rdp_experiment.cli import main, run_experiment, validate_config
from uav_rdp_experiment.validation import family_report, guard_family

RECTANGLE = [[0, 0], [3, 0], [3, 2], [0, 2]]
L_SHAPE = [[10, 0], [13, 0], [13, 1], [11, 1], [11, 3], [10, 3]]
TRIANGLE = [[20, 0], [23, 0], [20, 2]]


def feature(ident, ring):
    return dict(type="Feature", properties=dict(region_id=ident, source="fixture"),
                geometry=dict(type="Polygon", coordinates=[ring + [ring[0]]]))


@pytest.fixture
def source_and_config(tmp_path):
    source = tmp_path / "input.geojson"
    document = dict(type="FeatureCollection", features=[feature(2, RECTANGLE),
                    feature(5, L_SHAPE), feature(9, TRIANGLE)])
    source.write_text(json.dumps(document), encoding="utf-8")
    defaults = Path(__file__).resolve().parents[1] / "configs/default.json"
    config = json.loads(defaults.read_text(encoding="utf-8"))
    config.update(geojson=str(source), image=None, figures=False,
                  epsilons=[0, 1], warmups=0, samples=3, min_sample_ms=0.1, dpi=50)
    return source, config


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_epsilon_sweep_preserves_input_ids_and_export_schema(source_and_config, tmp_path):
    source, config = source_and_config
    source_bytes = source.read_bytes()
    config_snapshot = copy.deepcopy(config)
    out = tmp_path / "results"
    summary = run_experiment(config, out)
    assert source.read_bytes() == source_bytes
    assert config == config_snapshot
    assert summary["method"] == "RDP"
    assert "no Voronoi" in summary["scope"]
    assert len(summary["variants"]) == 2
    rows = read_json(out / "metrics/regions.json")
    assert len(rows) == 6
    assert {row["region_id"] for row in rows} == {2, 5, 9}
    for row in rows:
        assert row["input_valid"] and row["output_valid"]
        assert row["epsilon_m"] == pytest.approx(row["epsilon"] * config["gsd"])
        assert row["iou"] > 0
        assert row["n_vertices_after"] <= row["n_vertices_before"]
        assert row["algorithm_median_us"] > 0
        assert row["algorithm_p90_us"] >= row["algorithm_median_us"]
    with (out / "metrics/regions.csv").open(newline="", encoding="utf-8") as stream:
        csv_rows = list(csv.DictReader(stream))
    assert len(csv_rows) == len(rows)
    assert {int(row["region_id"]) for row in csv_rows} == {2, 5, 9}
    assert (out / "geometry/source.geojson").read_bytes() == source_bytes
    manifest = read_json(out / "metrics/manifest.json")
    assert manifest["source_sha256"] == hashlib.sha256(source_bytes).hexdigest()
    assert manifest["backend"]["algorithm"] == "cv::approxPolyDP(closed=true)"
    for relative, digest in manifest["outputs_sha256"].items():
        assert hashlib.sha256((out / relative).read_bytes()).hexdigest() == digest
    for variant, report in summary["variants"].items():
        assert report["n_input_regions"] == report["n_valid_outputs"] == 3
        assert report["n_restored_regions"] == 0
        assert report["raw_family"]["pairwise_disjoint"]
        raw = read_json(out / "geometry" / f"{variant}_raw.geojson")
        assert [f["properties"]["region_id"] for f in raw["features"]] == [2, 5, 9]
        assert all(f["geometry"]["coordinates"][0][0] == f["geometry"]["coordinates"][0][-1]
                   for f in raw["features"])
        assert all(shape(f["geometry"]).is_valid for f in raw["features"])
    assert list((out / "figures").glob("**/*.png")) == []


def test_repeated_configuration_reproduces_geometry_and_refuses_overwrite(source_and_config, tmp_path):
    _, config = source_and_config
    first, second = tmp_path / "first", tmp_path / "second"
    run_experiment(config, first)
    run_experiment(config, second)
    for geometry in sorted((first / "geometry").glob("*.geojson")):
        assert geometry.read_bytes() == (second / "geometry" / geometry.name).read_bytes()
    before = {p.relative_to(first): p.read_bytes() for p in first.rglob("*") if p.is_file()}
    with pytest.raises(FileExistsError, match="overwrite"):
        run_experiment(config, first)
    assert before == {p.relative_to(first): p.read_bytes() for p in first.rglob("*") if p.is_file()}


def test_selected_region_and_metre_units_are_exported(source_and_config, tmp_path):
    _, config = source_and_config
    config.update(region_ids=[5], epsilon_mode="metres", epsilons=[0.1], gsd=0.25)
    out = tmp_path / "selected"
    summary = run_experiment(config, out)
    assert len(summary["variants"]) == 1
    [row] = read_json(out / "metrics/regions.json")
    assert row["region_id"] == 5
    assert row["epsilon_mode"] == "metres"
    assert row["epsilon_m"] == pytest.approx(0.1)
    assert row["epsilon"] == pytest.approx(0.1)


def test_pixel_gsd_and_perimeter_ratio_conversion(source_and_config, tmp_path):
    _, config = source_and_config
    config.update(region_ids=[2], epsilons=[1], gsd=0.25)
    out = tmp_path / "pixels"
    run_experiment(config, out)
    [row] = read_json(out / "metrics/regions.json")
    assert row["epsilon_m"] == pytest.approx(0.25)
    config.update(epsilon_mode="perimeter_ratio", epsilons=[0.025])
    out = tmp_path / "ratio"
    run_experiment(config, out)
    [row] = read_json(out / "metrics/regions.json")
    assert row["epsilon_m"] == pytest.approx(0.25)  # rectangle perimeter=10 m


def test_unknown_selected_id_fails_before_creating_results(source_and_config, tmp_path):
    _, config = source_and_config
    config["region_ids"] = [1000]
    out = tmp_path / "unknown"
    with pytest.raises(ValueError, match="unknown region IDs"):
        run_experiment(config, out)
    assert not out.exists()


@pytest.mark.parametrize("override", [
    {"gsd": 0}, {"gsd": float("nan")}, {"epsilons": [-1]},
    {"epsilons": [float("nan")]}, {"epsilons": [0, 0]},
    {"epsilon_mode": "unsupported"}, {"epsilons": [1.1], "epsilon_mode": "perimeter_ratio"},
    {"warmups": -1}, {"samples": 0}, {"region_ids": [True]},
    {"figures": "false"}, {"unexpected": 1},
])
def test_invalid_config_rejected_before_output_creation(source_and_config, tmp_path, override):
    _, config = source_and_config
    config.update(override)
    out = tmp_path / "invalid"
    with pytest.raises(ValueError):
        run_experiment(config, out)
    assert not out.exists()


def test_no_image_figure_smoke_has_one_plot_per_region_and_two_overviews(source_and_config, tmp_path):
    _, config = source_and_config
    config.update(figures=True, epsilons=[0])
    out = tmp_path / "figures"
    run_experiment(config, out)
    images = list((out / "figures").glob("**/*.png"))
    assert len(images) == 5
    assert sum(p.name.startswith("region_") for p in images) == 3
    assert all(p.stat().st_size > 100 for p in images)


def test_degenerate_raw_results_retained_guard_restores_all_originals(source_and_config, tmp_path):
    source, config = source_and_config
    config.update(epsilon_mode="metres", epsilons=[1000])
    out = tmp_path / "degenerate"
    summary = run_experiment(config, out)
    [variant] = summary["variants"]
    report = summary["variants"][variant]
    assert report["n_failed_outputs"] == report["n_restored_regions"] == 3
    assert report["n_valid_outputs"] == 0
    diagnostics = read_json(out / "geometry" / f"{variant}_diagnostics.json")
    assert len(diagnostics) == 3
    assert all(1 <= len(row["vertices"]) < 3 for row in diagnostics)
    assert all(row["input_valid"] and not row["output_valid"] for row in diagnostics)
    raw = read_json(out / "geometry" / f"{variant}_raw.geojson")
    assert raw["features"] == []
    guarded = read_json(out / "geometry" / f"{variant}_guarded.geojson")
    source_by_id = {f["properties"]["region_id"]: shape(f["geometry"])
                    for f in read_json(source)["features"]}
    assert len(guarded["features"]) == 3
    for feature in guarded["features"]:
        props = feature["properties"]
        assert props["guarded_restored"] and props["restoration_reasons"]
        assert shape(feature["geometry"]).equals(source_by_id[props["region_id"]])


def test_float_conversion_failure_is_exported_and_guarded(source_and_config, tmp_path):
    source, config = source_and_config
    collision = [[0, 0], [1, 0], [1 + 1e-8, 0], [1, 1], [0, 1]]
    source.write_text(json.dumps(dict(type="FeatureCollection", features=[feature(2, collision),
                      feature(5, L_SHAPE), feature(9, TRIANGLE)])), encoding="utf-8")
    config["epsilons"] = [0]
    out = tmp_path / "conversion"
    summary = run_experiment(config, out)
    rows = read_json(out / "metrics/regions.json")
    collision_result = next(row for row in rows if row["region_id"] == 2)
    assert collision_result["status"] == "invalid_conversion"
    assert collision_result["guarded_restored"]
    assert collision_result["algorithm_median_us"] is None
    assert next(iter(summary["variants"].values()))["guarded_family"]["status"] == "ok"


def test_invalid_original_family_is_explicit_without_claiming_valid_guard(source_and_config, tmp_path):
    source, config = source_and_config
    touching = [[3, 0], [6, 0], [6, 2], [3, 2]]
    source.write_text(json.dumps(dict(type="FeatureCollection", features=[feature(2, RECTANGLE),
                      feature(5, touching), feature(9, TRIANGLE)])), encoding="utf-8")
    config["epsilons"] = [0]
    out = tmp_path / "baseline"
    summary = run_experiment(config, out)
    assert summary["baseline_family"]["n_touching_pairs"] == 1
    report = next(iter(summary["variants"].values()))["guarded_family"]
    assert report["status"] == "invalid_original_family"
    [variant] = summary["variants"]
    assert read_json(out / "geometry" / f"{variant}_guarded.geojson")["features"] == []


def test_unsupported_and_invalid_inputs_are_not_substituted_by_exteriors(source_and_config, tmp_path):
    source, config = source_and_config
    bad = feature(2, RECTANGLE)
    bad["geometry"]["coordinates"].append(TRIANGLE + [TRIANGLE[0]])
    crossing = [[10, 0], [13, 3], [10, 2], [12, 0]]
    source.write_text(json.dumps(dict(type="FeatureCollection", features=[bad,
                      feature(5, crossing), feature(9, TRIANGLE)])), encoding="utf-8")
    config["epsilons"] = [0]
    out = tmp_path / "invalid_source"
    run_experiment(config, out)
    rows = read_json(out / "metrics/regions.json")
    assert [row["region_id"] for row in rows] == [2, 5, 9]
    assert rows[0]["status"] == "unsupported_holes"
    assert rows[1]["status"] == "invalid_not_simple"
    assert not rows[0]["guarded_restored"]  # invalid source is not a valid fallback
    assert rows[2]["output_valid"]


def test_cli_reports_missing_config_as_error(tmp_path, capsys):
    assert main(["--config", str(tmp_path / "missing.json")]) == 2
    assert "experiment error" in capsys.readouterr().err


def test_family_report_distinguishes_touch_and_containment():
    originals = {2: Polygon(RECTANGLE), 5: Polygon([[3, 0], [4, 0], [4, 2], [3, 2]]),
                 9: Polygon([[1, 0.5], [2, 0.5], [2, 1.5], [1, 1.5]])}
    report = family_report(originals)
    assert report["n_touching_pairs"] == 1
    assert report["n_overlapping_pairs"] == 1
    assert report["sum_pair_overlap_area_m2"] == pytest.approx(1)


def test_guard_checks_again_after_restoration_introduces_a_second_conflict():
    originals = {2: Polygon([[0, 0], [1, 0], [1, 1], [0, 1]]),
                 5: Polygon([[2, 0], [3, 0], [3, 1], [2, 1]]),
                 9: Polygon([[4, 0], [5, 0], [5, 1], [4, 1]])}
    # First conflict is A/B moved to x=10. Restoring A/B then exposes C/A.
    transformed = {2: Polygon([[10, 0], [11, 0], [11, 1], [10, 1]]),
                   5: Polygon([[10.5, 0], [11.5, 0], [11.5, 1], [10.5, 1]]),
                   9: Polygon([[0.25, 0], [0.75, 0], [0.75, 1], [0.25, 1]])}
    guarded, restored, report = guard_family(originals, transformed)
    assert report["status"] == "ok"
    assert report["iterations"] == 2
    assert set(restored) == {2, 5, 9}
    assert all(guarded[ident].equals(original) for ident, original in originals.items())
