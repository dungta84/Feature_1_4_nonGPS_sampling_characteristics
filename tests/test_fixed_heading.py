"""Fixed heading, candidate-level retrieval and crop coordinate regression tests."""
from pathlib import Path
import runpy

import numpy as np
import pytest

from gvd_uav.data_types import GeoRaster, ReferenceEntry, SABDConfig
from gvd_uav import pose
from gvd_uav.pose import match_pose
from gvd_uav.reference_map import DroneParams, LocalizationResult, ReferenceMap
from gvd_uav.uav_localization import normalize, sabd


def raster():
    rng = np.random.default_rng(7)
    return GeoRaster(G=rng.random((80, 120)), Phi=np.ones((80, 120)),
                     gsd=.1, origin=(2., 3.))


def test_fixed_heading_skips_search_and_recovers_non_square_translation(monkeypatch):
    q = raster()
    cfg = SABDConfig(R=1)
    xs = np.array([[4., 5.], [9., 6.]])
    offset = np.array([23., -1.])
    db = [ReferenceEntry("true", np.zeros(2), xs[1] + offset,
                         normalize(sabd(q, xs[1], cfg)), "interface")]
    calls = []
    original = pose.sabd_headings
    def zero_only(r, x, c, thetas):
        np.testing.assert_array_equal(thetas, [0.])
        calls.append(tuple(x))
        return original(r, x, c, thetas)
    monkeypatch.setattr(pose, "sabd_headings", zero_only)
    result = match_pose(q, xs, db, cfg, fixed_heading_zero=True, n_coarse=0,
                        refine_step_deg=0, heading_prior_deg=75, heading_tol_deg=0)
    assert result.heading_deg == 0.0 and result.query_index == 1
    assert len(calls) == len(xs)
    np.testing.assert_allclose(result.position, np.array([8., 7.]) + offset)
    assert result.distance == pytest.approx(0, abs=1e-15)
    assert result.selected_query_candidate.candidate_id == "q0001"
    assert result.top_reference_matches[0].candidate_type == "canopy_river"


@pytest.mark.parametrize("count", [1, 3, 5, 8])
def test_top_five_is_for_selected_query_and_keeps_candidate_entries(monkeypatch, count):
    # q0 has a good match, but q1 has the global best; q0's match must not
    # steal second place in q1's ranking. IDs deliberately repeat (one image).
    descriptors = [np.array([.9, .1]), np.array([.1, .9])]
    monkeypatch.setattr(pose, "sabd_headings", lambda q, x, c, t: descriptors[int(x[0])][None])
    db = [ReferenceEntry("same_image", np.zeros(2), np.array([i, i + 4.]),
                         np.array([.1 + .1 * i, .9 - .1 * i])) for i in range(count)]
    result = match_pose(raster(), np.array([[0, 1], [1, 2]]), db,
                        SABDConfig(R=1, n_r=1, n_theta=2), fixed_heading_zero=True)
    assert result.query_index == 1
    assert len(result.top_reference_matches) == min(5, count)
    assert [m.position_m[0] for m in result.top_reference_matches] == list(range(min(5, count)))
    for i, match in enumerate(result.top_reference_matches):
        assert match.distance == pytest.approx(np.linalg.norm(descriptors[1] - db[i].W_hat))


def test_equal_distances_use_query_rank_then_reference_id_then_order(monkeypatch):
    monkeypatch.setattr(pose, "sabd_headings", lambda *a: np.array([[.5, .5]]))
    db = [ReferenceEntry(name, np.zeros(2), np.array([i, i + 10.]), np.array([.5, .5]))
          for i, name in enumerate(["z", "a", "a", "b", "c", "d"])]
    result = match_pose(raster(), np.array([[4, 5], [6, 7]]), db,
                        SABDConfig(R=1, n_r=1, n_theta=2), fixed_heading_zero=True)
    assert result.query_index == 0
    np.testing.assert_array_equal(result.ref_x, db[1].x_star)
    assert [m.position_m[0] for m in result.top_reference_matches] == [1, 2, 3, 4, 5]


@pytest.mark.parametrize("empty_query,empty_db", [(True, False), (False, True), (True, True)])
def test_empty_inputs_return_no_match(empty_query, empty_db):
    db = [] if empty_db else [ReferenceEntry("a", np.zeros(2), np.ones(2), np.ones(64) / 64)]
    xs = np.zeros((0, 2)) if empty_query else np.ones((1, 2))
    assert match_pose(raster(), xs, db, SABDConfig(), fixed_heading_zero=True) is None


def test_selected_query_type_is_exposed(monkeypatch):
    from gvd_uav.data_types import Candidate
    q = raster()
    cfg = SABDConfig(R=1)
    x = np.array([4., 5.])
    w = sabd(q, x, cfg)
    c = Candidate(x, "interface", (-1, -1, -1), 0, 0, 0, w, normalize(w))
    monkeypatch.setattr(pose, "extract_candidates", lambda *a: ([c], {}))
    db = [ReferenceEntry("r0001", x, x, c.W_hat, c.kind)]
    result = pose.localize_pose(q, db, cfg, fixed_heading_zero=True)
    assert result.selected_query_candidate.candidate_type == "canopy_river"


def evaluation_module():
    return runpy.run_path(str(Path(__file__).resolve().parents[1] / "experiments/algorithm_1/phase_08_localization/code/evaluate_fixed_heading.py"))


def test_evaluation_uses_pixel_edges_and_validates_sidecar():
    evaluate = evaluation_module()["evaluate"]
    result = LocalizationResult(True, [28., 57.5], [279.5, 519.5], 0., .1,
                                False, 0., 0., "river", [20., 55.], 7)
    gt = dict(x0=100, y0=400, width=360, height=240, center_x=280, center_y=520)
    ev = evaluate(result, gt, (1095, 876), .1, (240, 360))
    assert ev["error_px"] == 0 and ev["error_m"] == 0
    assert ev["gt_centre_m"] == pytest.approx(result.position_m)
    with pytest.raises(ValueError, match="dimensions"):
        evaluate(result, gt, (1095, 876), .1, (360, 240))


def test_empty_reference_exposes_no_match(monkeypatch):
    m = ReferenceMap(.1, (80, 120), [], {}, {}, None)
    monkeypatch.setattr(pose, "extract_candidates", lambda *a: ([], {}))
    result = m.localize(np.ones((80, 120, 3)), DroneParams(gsd_m=.1, fixed_heading_zero=True))
    assert not result.success and result.position_m is None
    assert result.top_reference_matches == []
    assert result.message == "empty reference database"


def test_ground_truth_is_read_only_after_localization():
    events = []
    result = LocalizationResult(True, [28., 57.5], [279.5, 519.5], 0., .1,
                                False, 0., 0., "river", [20., 55.], 7)
    class Map:
        gsd = .1
        shape = (1095, 876)
        def localize(self, image, drone, fcfg):
            assert not events
            assert image.shape == (240, 360, 3)
            assert drone.fixed_heading_zero and drone.gsd_m == .1 and fcfg.top_L == 10
            events.append("localized")
            return result
    class Sidecar:
        def read_text(self, **kw):
            assert events == ["localized"]
            events.append("read_gt")
            return '{"x0":100,"y0":400,"width":360,"height":240,"center_x":280,"center_y":520}'
    actual, evaluation = evaluation_module()["localize_and_evaluate"](
        Map(), np.zeros((240, 360, 3)), Sidecar())
    assert actual is result and evaluation["error_px"] == 0
    assert events == ["localized", "read_gt"]
