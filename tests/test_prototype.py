"""Prototype: two-layer reference map (canopy / river), save-load, localization
of an aerial image from drone parameters, DJI metadata reader, CLI."""
import json

import numpy as np
import pytest
from PIL import Image
from scipy import ndimage as ndi

from gvd_uav.drone_meta import read_dji_metadata
from gvd_uav.reference_map import DroneParams, ReferenceMap


def forest_rgb(n=500, seed=0):
    """Green discs (crowns) on brown water with a straight river-like band."""
    rng = np.random.default_rng(seed)
    rgb = np.empty((n, n, 3)); rgb[:] = (0.55, 0.50, 0.42)
    yy, xx = np.mgrid[0:n, 0:n]
    for _ in range(70):
        cy, cx, r = rng.uniform(0, n), rng.uniform(0, n), rng.uniform(12, 28)
        m = (xx - cx) ** 2 + (yy - cy) ** 2 < r ** 2
        g = rng.uniform(0.45, 0.65)
        rgb[m] = (0.15, g, 0.12)
    return np.clip(rgb + rng.normal(0, 0.01, rgb.shape), 0, 1)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    rgb = forest_rgb()
    m = ReferenceMap.build(rgb, gsd=0.1)
    d = tmp_path_factory.mktemp("map")
    m.save(d)
    return rgb, m, d


def test_map_has_two_layers_and_roundtrips(built):
    rgb, m, d = built
    assert m.report["n_canopy_points"] > 0
    assert m.report["step1"]["pairwise_disjoint"] and m.report["step2"]["n_order3_vertices"] > 0
    m2 = ReferenceMap.load(d)
    assert len(m2.entries) == len(m.entries)
    np.testing.assert_array_equal(np.stack([e.W_hat for e in m2.entries]),
                                  np.stack([e.W_hat for e in m.entries]))
    assert m2.seg == m.seg and m2.sabd == m.sabd


@pytest.mark.parametrize("alpha", [0.0, 50.0])
def test_localize_crop_with_drone_parameters(built, alpha):
    """A rotated 30 m crop is located within 1 m; GSD computed from altitude,
    focal length and sensor width."""
    rgb, m, _ = built
    q, L, r0, c0 = 300, 430, 40, 50
    patch = rgb[r0:r0 + L, c0:c0 + L]
    rp = ndi.rotate(patch, alpha, axes=(1, 0), reshape=False, order=1, mode="nearest")
    o = (L - q) // 2
    img = rp[o:o + q, o:o + q]
    f_mm, sw_mm = 4.386, 6.17
    altitude = 0.1 * f_mm * q / sw_mm             # gives GSD 0.1 m/px for a 300 px image
    res = m.localize(img, DroneParams(altitude_m=altitude, focal_mm=f_mm, sensor_width_mm=sw_mm))
    H = rgb.shape[0]
    gt = np.array([(c0 + L / 2) * 0.1, (H - (r0 + L / 2)) * 0.1])
    assert res.position_m is not None and res.gsd_used_m == pytest.approx(0.1)
    assert np.linalg.norm(np.array(res.position_m) - gt) < 1.0
    assert abs((res.heading_deg - alpha + 180) % 360 - 180) < 5.0


def test_drone_params_gsd():
    assert DroneParams(gsd_m=0.2).gsd(1000) == 0.2
    assert DroneParams(altitude_m=100, focal_mm=10, sensor_width_mm=10).gsd(1000) == pytest.approx(0.1)
    assert DroneParams().gsd(1000) is None


def test_read_dji_metadata(tmp_path):
    p = tmp_path / "dji.jpg"
    Image.fromarray(np.zeros((8, 8, 3), np.uint8)).save(p)
    xmp = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF><rdf:Description '
           b'drone-dji:RelativeAltitude="+85.30" drone-dji:GimbalYawDegree="-12.5" '
           b'drone-dji:FlightYawDegree="-11.9"/></rdf:RDF></x:xmpmeta>')
    p.write_bytes(p.read_bytes() + xmp)
    meta = read_dji_metadata(str(p))
    assert meta["RelativeAltitude"] == pytest.approx(85.3)
    assert meta["GimbalYawDegree"] == pytest.approx(-12.5)
    assert meta["FlightYawDegree"] == pytest.approx(-11.9)


@pytest.mark.parametrize("fixed", [False, True])
def test_cli_build_and_localize(tmp_path, fixed):
    from gvd_uav.cli import main
    rgb = forest_rgb(seed=2)
    mp = tmp_path / "map.png"; Image.fromarray((rgb * 255).astype(np.uint8)).save(mp)
    qp = tmp_path / "q.png"; Image.fromarray((rgb[100:400, 120:420] * 255).astype(np.uint8)).save(qp)
    assert main(["build-map", "--image", str(mp), "--gsd", "0.1", "--out", str(tmp_path / "m")]) == 0
    rc = main(["localize", "--map", str(tmp_path / "m"), "--image", str(qp), "--gsd", "0.1",
               "--out", str(tmp_path / "r.json"), "--overlay", str(tmp_path / "r.png")]
              + (["--fixed-heading-zero"] if fixed else []))
    r = json.loads((tmp_path / "r.json").read_text())
    gt = np.array([(120 + 150) * 0.1, (500 - (100 + 150)) * 0.1])
    assert rc == 0 and np.linalg.norm(np.array(r["position_m"]) - gt) < 1.0
    assert (tmp_path / "r.png").exists()
    assert r["selected_query_candidate"]["candidate_type"] in ("voronoi", "canopy_river")
    assert len(r["top_reference_matches"]) == 5
    if fixed:
        assert r["heading_deg"] == 0.0
