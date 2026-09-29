"""Tests for the components added for real-image runs: rotation / heading
search (Prop. 9.5), canopy-river interface candidates (Def. 9.2), the
K < 3 edge case, and the RGB segmentation front end.  All deterministic."""
import numpy as np
import pytest

from gvd_uav import FilterConfig, GeoRaster, ReferenceEntry, SABDConfig
from gvd_uav import synthetic as S
from gvd_uav.image_io import segment_rgb
from gvd_uav.uav_localization import (extract_candidates, interface_candidates, match_descriptors,
                                      normalize, rotate_descriptor, sabd)


def _square_raster(seed=0, n=200, gsd=0.1):
    sc = S.make_forest(size_m=n * gsd, gsd=gsd, spacing=4.0, seed=seed)
    return sc.raster


def test_prop_9_5_rotation_by_partition_step():
    """Rotating the image by 90 deg = 4 steps of 2pi/16 about x* (grid centre)
    cyclically permutes the angular blocks: roll(W_rot, -4) == W (rel 1e-9)."""
    r = _square_raster()
    cfg = SABDConfig(R=8.0, n_r=4, n_theta=16)
    xc = (r.shape[1] * r.gsd / 2, r.shape[0] * r.gsd / 2)
    W = sabd(r, xc, cfg)
    rr = GeoRaster(G=np.rot90(r.G), Phi=np.rot90(r.Phi), gsd=r.gsd, origin=r.origin)
    W_rot = sabd(rr, xc, cfg)
    np.testing.assert_allclose(rotate_descriptor(W_rot, 4, cfg), W, rtol=1e-9, atol=1e-12)


def test_heading_search_recovers_rotation():
    r = _square_raster(seed=1)
    cfg = SABDConfig(R=8.0, n_r=4, n_theta=16)
    xc = (r.shape[1] * r.gsd / 2, r.shape[0] * r.gsd / 2)
    Wref = normalize(sabd(r, xc, cfg))
    rr = GeoRaster(G=np.rot90(r.G, 2), Phi=np.rot90(r.Phi, 2), gsd=r.gsd, origin=r.origin)
    Wq = normalize(sabd(rr, xc, cfg))                       # 180 deg -> m = 8
    decoy = ReferenceEntry("decoy", np.array([9., 9.]), np.zeros(2), np.full(cfg.N, 1 / cfg.N))
    db = [ReferenceEntry("ref", np.zeros(2), np.array(xc), Wref), decoy]
    m = match_descriptors([Wq], db, cfg=cfg, heading_search=True)
    assert m.image_id == "ref" and m.heading_steps == 8 and m.distance < 1e-9
    m0 = match_descriptors([Wq], db, cfg=cfg, heading_search=False)
    assert m0.heading_steps == 0 and m0.distance > m.distance


def test_interface_candidates_band_and_nms():
    """Canopy disk touching a water half-plane: every interface candidate lies
    within band_m of both masks, outside the canopy, and candidates are at
    least nms apart (Def. 9.2 numerical sampling)."""
    n, gsd = 300, 0.1
    yy, xx = np.mgrid[0:n, 0:n]
    canopy = (xx - 150) ** 2 + (yy - 120) ** 2 < 60 ** 2
    water = (yy > 185) & ~canopy
    lab = canopy.astype(np.int32)
    r = GeoRaster(G=np.ones((n, n)), Phi=canopy.astype(float), gsd=gsd, labels=lab, water=water)
    f = FilterConfig(interface_band_m=0.5, interface_nms_m=1.0)
    X = interface_candidates(r, water, f)
    assert len(X) >= 3
    d = np.sqrt(((X[:, None] - X[None]) ** 2).sum(-1)) + np.eye(len(X)) * 1e9
    assert d.min() >= f.interface_nms_m - gsd
    rows = np.round(n - X[:, 1] / gsd - 0.5).astype(int); cols = np.round(X[:, 0] / gsd - 0.5).astype(int)
    assert not canopy[rows, cols].any()
    assert (np.abs(rows - 185) <= 6).all()                  # on the canopy/water contact


def test_fewer_than_three_regions_gives_no_voronoi_candidate():
    n = 120
    lab = np.zeros((n, n), np.int32); lab[20:50, 20:50] = 1; lab[70:100, 70:100] = 2
    r = GeoRaster(G=np.ones((n, n)), Phi=(lab > 0).astype(float), gsd=0.1, labels=lab)
    cands, st = extract_candidates(r, SABDConfig(R=2.0), FilterConfig())
    assert cands == [] and st["num_order3_vertices"] == 0


def test_segmentation_front_end_on_synthetic_rgb():
    """Green disks on brown water: every disk becomes one region; the water
    region is detected; Phi in [0,1] and is ~1 inside crowns, ~0 on water."""
    n = 400
    yy, xx = np.mgrid[0:n, 0:n]
    rgb = np.empty((n, n, 3)); rgb[:] = (0.55, 0.50, 0.42)          # brown-grey water
    centres = [(100, 100), (100, 300), (300, 100), (300, 300), (200, 200)]
    for (cy, cx) in centres:
        m = (xx - cx) ** 2 + (yy - cy) ** 2 < 45 ** 2
        rgb[m] = (0.15, 0.55, 0.12)
    rng = np.random.default_rng(0)
    rgb = np.clip(rgb + rng.normal(0, 0.01, rgb.shape), 0, 1)
    seg = segment_rgb(rgb, gsd=0.1)
    assert int(seg.raster.labels.max()) == len(centres)
    assert seg.water is not None and seg.water[10, 10] and not seg.water[100, 100]
    assert seg.raster.Phi[100, 100] > 0.95 and seg.raster.Phi[10, 10] < 0.05


# ---------------------------------------------------------------- pose module
from gvd_uav.pose import build_map_database, localize_pose, match_pose, sabd_headings
from gvd_uav.uav_localization import descriptor_entropy
from scipy import ndimage as ndi


def test_sabd_headings_matches_sabd_and_prop_9_5():
    r = _square_raster(seed=3)
    cfg = SABDConfig(R=6.0, n_r=4, n_theta=16)
    x = (10.0, 10.0)
    Wh = sabd_headings(r, x, cfg, np.array([0.0, np.pi / 2]))
    np.testing.assert_array_equal(Wh[0], sabd(r, x, cfg))
    np.testing.assert_allclose(rotate_descriptor(Wh[0], 4, cfg), Wh[1], atol=1e-12)


@pytest.mark.parametrize("alpha", [23.0, 118.0, 305.0])
def test_match_pose_arbitrary_rotation(alpha):
    """A rotated crop (arbitrary angle, not a multiple of 22.5 deg) of a
    synthetic forest is located within 1 m and its heading within 3 deg."""
    sc = S.make_forest(size_m=60, gsd=0.1, spacing=5.0, seed=5)
    cfg, f = SABDConfig(R=5.0, n_r=4, n_theta=16), FilterConfig(use_interface=False)
    db = build_map_database(sc.raster, cfg, f)
    H = sc.raster.shape[0]
    q, L = 250, 360
    r0, c0 = 120, 110
    def rot(a):
        o = (L - q) // 2
        return ndi.rotate(a[r0:r0 + L, c0:c0 + L], alpha, reshape=False, order=0,
                          mode="nearest")[o:o + q, o:o + q]
    Gq = ndi.rotate(sc.raster.G[r0:r0 + L, c0:c0 + L], alpha, reshape=False, order=1,
                    mode="nearest")[(L - q) // 2:(L - q) // 2 + q, (L - q) // 2:(L - q) // 2 + q]
    Pq = np.clip(ndi.rotate(sc.raster.Phi[r0:r0 + L, c0:c0 + L], alpha, reshape=False, order=1,
                            mode="nearest")[(L - q) // 2:(L - q) // 2 + q, (L - q) // 2:(L - q) // 2 + q], 0, 1)
    qr = GeoRaster(G=np.clip(Gq, 0, None), Phi=Pq, gsd=0.1, labels=rot(sc.labels))
    res = localize_pose(qr, db, cfg, f)
    gt = np.array([(c0 + L / 2) * 0.1, (H - (r0 + L / 2)) * 0.1])
    assert np.linalg.norm(res.position - gt) < 1.0
    assert abs((res.heading_deg - alpha + 180) % 360 - 180) < 3.0


def test_descriptor_entropy_bounds():
    N = 64
    assert descriptor_entropy(np.eye(N)[0]) == 0.0
    assert descriptor_entropy(np.full(N, 1 / N)) == pytest.approx(1.0)
    w = np.r_[0.837, 0.151, 0.012, np.zeros(N - 3)]
    assert descriptor_entropy(w) < 0.3          # the degenerate case found on the Can Gio image
