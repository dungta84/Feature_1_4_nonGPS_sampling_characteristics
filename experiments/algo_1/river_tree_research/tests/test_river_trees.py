import json
import warnings

import numpy as np
import pytest

from experiments.algo_1.river_tree_research.code import river_trees as rt
from experiments.algo_1.river_tree_research.code.artifacts import fresh_directory


def scene():
    rgb = np.empty((120, 160, 3), dtype=float)
    rgb[:] = (0.55, 0.50, 0.42)
    rgb[20:100, 12:56] = (0.15, 0.55, 0.12)
    rgb[30:95, 104:150] = (0.15, 0.55, 0.12)
    # A small separated tree within water, not just the largest component.
    rgb[52:68, 72:88] = (0.15, 0.55, 0.12)
    return rgb


def test_green_trees_on_brown_water_with_small_island():
    rgb = scene()
    original = rgb.copy()
    arrays, report = rt.segment_scene(rgb, rt.ResearchConfig())
    water = arrays["random_walker_water"]
    assert water[10, 80] and water[60, 65]
    assert not water[60, 30] and not water[60, 125] and not water[60, 80]
    for method in ("baseline", "random_walker"):
        assert not (arrays[f"{method}_water"] & arrays[f"{method}_tree"]).any()
        assert (arrays[f"{method}_water"] | arrays[f"{method}_tree"]).all()
        assert arrays[f"{method}_water"].shape == rgb.shape[:2]
    assert report["river_seed_pixels"] > 0 and report["tree_seed_pixels"] > 0
    assert report["accuracy_measured"] is False and report["method_selected"] is None
    np.testing.assert_array_equal(rgb, original)


def test_seeds_survive_in_every_disconnected_tree_component():
    rgb = scene()
    baseline = rt.segment_rgb(rgb, 0.1)
    markers, _ = rt.automatic_markers(rgb, baseline.canopy, baseline.exg,
                                    baseline.veg_threshold, rt.ResearchConfig())
    assert markers[60, 30] == markers[60, 80] == markers[60, 125] == 2
    assert markers[10, 80] == 1
    assert not markers[0].any() and not markers[:, 0].any()


def test_missing_water_or_tree_seeds_is_explicit():
    rgb = np.full((40, 40, 3), 0.5)
    for canopy in (np.zeros((40, 40), bool), np.ones((40, 40), bool)):
        with pytest.raises(ValueError, match="both river and tree"):
            rt.automatic_markers(rgb, canopy, np.zeros((40, 40)), 0, rt.ResearchConfig())


@pytest.mark.parametrize("rgb", [np.zeros((3, 3)), np.zeros((3, 3, 4)),
                                     np.zeros((3, 3, 3), dtype=np.uint8),
                                     np.full((3, 3, 3), np.nan), np.full((3, 3, 3), 1.1)])
def test_rejects_unsupported_image_contract(rgb):
    with pytest.raises(ValueError):
        rt.validate_rgb(rgb)


@pytest.mark.parametrize("kwargs", [{"beta": 0}, {"gsd_m_per_px_assumed": -1},
                                      {"tree_erosion_px": 1.5}, {"water_erosion_px": True},
                                      {"water_max_saturation": 2}, {"solver_tolerance": 1},
                                      {"gaussian_sigma_px": float("nan")}])
def test_rejects_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        rt.ResearchConfig(**kwargs)


def unseeded_problem():
    markers = np.zeros((4, 4), dtype=np.uint8)
    markers[0, 0] = 1
    markers[-1, -1] = 2
    return np.zeros((4, 4, 3)), markers


def test_solver_warning_is_failure_not_a_silent_fallback(monkeypatch):
    features, markers = unseeded_problem()

    def nonconverged(*args, **kwargs):
        warnings.warn("Conjugate gradient convergence not achieved", UserWarning)
        return np.full((2, 4, 4), 0.5)

    monkeypatch.setattr(rt.segmentation, "random_walker", nonconverged)
    with pytest.raises(RuntimeError, match="convergence"):
        rt.water_probabilities(features, markers, rt.ResearchConfig())


@pytest.mark.parametrize("bad", [np.full((2, 4, 4), np.nan), np.full((2, 4, 4), 2.),
                                 np.full((2, 4, 4), 0.3), np.zeros((4, 4, 2))])
def test_invalid_solver_output_is_rejected(monkeypatch, bad):
    features, markers = unseeded_problem()
    monkeypatch.setattr(rt.segmentation, "random_walker", lambda *a, **k: bad)
    with pytest.raises(RuntimeError):
        rt.water_probabilities(features, markers, rt.ResearchConfig())


def test_fully_seeded_tiny_image_never_depends_on_library_shortcut(monkeypatch):
    markers = np.array([[1, 1], [2, 2]], dtype=np.uint8)

    def unexpected_call(*args, **kwargs):
        pytest.fail("All-seeded masks do not need a diffusion solve")

    monkeypatch.setattr(rt.segmentation, "random_walker", unexpected_call)
    p = rt.water_probabilities(np.zeros((2, 2, 3)), markers, rt.ResearchConfig())
    np.testing.assert_array_equal(p, markers == 1)


def test_fresh_runs_never_overwrite(tmp_path):
    first = fresh_directory(tmp_path, "run")
    (first / "keep.txt").write_text("original", encoding="utf-8")
    second = fresh_directory(tmp_path, "run")
    assert second.name == "run_2" and (first / "keep.txt").read_text() == "original"


def test_config_file_matches_default_dataclass():
    from dataclasses import asdict
    from experiments.algo_1.river_tree_research.code.artifacts import STUDY
    assert json.loads((STUDY / "configs/default.json").read_text()) == asdict(rt.ResearchConfig())
