"""Tests of the SABD descriptor and UAV localization logic consuming CGAL output.

Reference values are the worked examples of Section 11 of the SABD paper.
"""
import numpy as np
import pytest

from gvd_uav import FilterConfig, GeoRaster, ReferenceEntry, SABDConfig, synthetic as S
from gvd_uav.uav_localization import (build_reference_database, cell_index, extract_candidates,
                                      localize, masks_to_regions, match_descriptors, normalize,
                                      representative_point_sum, sabd, separate_touching)


def raster_from_fn(g, phi, half, h):
    """Raster on [-half, half]^2 with pixel size h, fields given as functions of (x, y)."""
    n = int(round(2 * half / h))
    c = -half + (np.arange(n) + 0.5) * h
    X, Y = np.meshgrid(c, c[::-1])
    return GeoRaster(G=g(X, Y), Phi=phi(X, Y), gsd=h, origin=(-half, -half))


# ------------------------------------------------------------------ Sec. 11
def test_11_1_polygon_area():
    """Binary occupancy of P = [2,4]x[1,3], g = 1: W = L2(P) = 4 (|err| < 1e-9 on an aligned grid)."""
    ras = raster_from_fn(lambda x, y: np.ones_like(x),
                         lambda x, y: ((x > 2) & (x < 4) & (y > 1) & (y < 3)).astype(float), 6.0, 0.05)
    W = sabd(ras, (0.0, 0.0), SABDConfig(R=6.0, n_r=1, n_theta=1))
    assert W.sum() == pytest.approx(4.0, abs=1e-9)


def test_11_2_partial_visibility():
    """Sector theta in [pi, 3pi/2], r <= 5, phi = 1 (r<=4) / 0.2 (4<r<=5), g = 0.85:
    W = 3.7825*pi (rel. err < 2e-3 at h = 0.01) and W_full = 5.3125*pi."""
    phi = lambda x, y: np.where(np.hypot(x, y) <= 4, 1.0, 0.2)
    ras = raster_from_fn(lambda x, y: np.full_like(x, 0.85), phi, 5.0, 0.01)
    W = sabd(ras, (0, 0), SABDConfig(R=5.0, n_r=1, n_theta=4))
    assert W[2] == pytest.approx(3.7825 * np.pi, rel=2e-3)          # sector index 2 = [pi, 3pi/2)
    ras_full = raster_from_fn(lambda x, y: np.full_like(x, 0.85), lambda x, y: np.ones_like(x), 5.0, 0.01)
    Wf = sabd(ras_full, (0, 0), SABDConfig(R=5.0, n_r=1, n_theta=4))
    assert Wf[2] == pytest.approx(5.3125 * np.pi, rel=2e-3)
    assert (Wf[2] - W[2]) / Wf[2] == pytest.approx(0.288, abs=2e-3)


@pytest.mark.parametrize("N", [1, 2, 3, 4, 5, 6])
def test_11_3_resolution_consistency(N):
    """Dyadic partitions of [0,1]^2 (Def. 10.1): g = x+y gives W_N = 1 exactly;
    g = x^2+y^2 satisfies |W_N - 2/3| <= 2*sqrt(2)*h_N (eq. 10.3)."""
    h = 2.0 ** -N
    c = (np.arange(2 ** N) + 0.5) * h
    X, Y = np.meshgrid(c, c)
    nu = np.full(X.shape, h * h)                                    # phi = 1
    assert representative_point_sum(lambda x, y: x + y, nu, (X, Y)) == pytest.approx(1.0, abs=1e-12)
    WN = representative_point_sum(lambda x, y: x ** 2 + y ** 2, nu, (X, Y))
    assert abs(WN - 2 / 3) <= 2 * np.sqrt(2) * h


def test_11_4_worked_localization_example():
    """Sec. 11.4: W = 5*pi*c, W_hat = (0.357143, 0.285714, 0.142857, 0.214286),
    D1 = 0.01178, D2 = 0.18493, p_hat = (100, 200) m."""
    c = np.array([1.0, 0.8, 0.4, 0.6])
    ras = raster_from_fn(lambda x, y: np.full_like(x, 0.8),
                         lambda x, y: c[cell_index(x, y, SABDConfig(5.0, 1, 4)).clip(0)], 5.0, 0.005)
    W = sabd(ras, (0, 0), SABDConfig(R=5.0, n_r=1, n_theta=4))
    np.testing.assert_allclose(W, 5 * np.pi * c, rtol=2e-3)
    W_hat = normalize(5 * np.pi * c)
    np.testing.assert_allclose(W_hat, [0.357143, 0.285714, 0.142857, 0.214286], atol=1e-6)
    db = [ReferenceEntry("p1", np.array([100., 200.]), np.zeros(2), W_hat),
          ReferenceEntry("p2", np.array([140., 200.]), np.zeros(2), np.array([.25, .25, .30, .20]))]
    q = np.array([0.350, 0.290, 0.150, 0.210])
    m = match_descriptors([q], db)
    assert m.image_id == "p1" and np.allclose(m.position, [100, 200])
    assert m.distance == pytest.approx(0.01178, abs=1e-5)
    assert dict(m.ranking)["p2"] == pytest.approx(0.18493, abs=1e-5)


# ------------------------------------------------------- properties (Sec. 6, 8)
def test_normalisation_cancels_brightness_scale():
    """Prop. 8.7: W_hat(c*g) = W_hat(g)."""
    sc = S.make_forest(size_m=30, seed=3)
    r = sc.raster
    r2 = GeoRaster(G=1.7 * r.G, Phi=r.Phi, gsd=r.gsd, origin=r.origin)
    cfg = SABDConfig()
    np.testing.assert_allclose(normalize(sabd(r, (15, 15), cfg)), normalize(sabd(r2, (15, 15), cfg)),
                               atol=1e-12)


def test_occupancy_stability_bound():
    """Cor. 8.3: ||W - W~||_1 <= M ||phi - phi~||_{L1(C)} (pixel version)."""
    sc = S.make_forest(size_m=30, seed=4)
    r = sc.raster
    rng = np.random.default_rng(0)
    Phi2 = np.clip(r.Phi + rng.normal(0, 0.1, r.Phi.shape), 0, 1)
    r2 = GeoRaster(G=r.G, Phi=Phi2, gsd=r.gsd, origin=r.origin)
    cfg = SABDConfig()
    x = (15.0, 15.0)
    lhs = np.abs(sabd(r, x, cfg) - sabd(r2, x, cfg)).sum()
    pts = r.pixel_to_world(*np.mgrid[0:r.shape[0], 0:r.shape[1]])
    inC = np.hypot(pts[..., 0] - x[0], pts[..., 1] - x[1]) < cfg.R
    rhs = r.G[inC].max() * np.abs(r.Phi - Phi2)[inC].sum() * r.pixel_area
    assert 0 < lhs <= rhs + 1e-12


def test_cell_indexing_ring_major_half_open():
    cfg = SABDConfig(R=4.0, n_r=4, n_theta=8)
    idx = cell_index(np.array([0.5, 1.0, 0.0, 0.5, 3.99, 4.0]),
                     np.array([0.0, 0.0, 1.5, -0.01, 0.0, 0.0]), cfg)
    assert idx.tolist() == [0, 8, 1 * 8 + 2, 0 * 8 + 7, 3 * 8 + 0, -1]


def test_separate_touching_is_symmetric():
    lab = np.zeros((6, 6), int); lab[:, :3] = 1; lab[:, 3:] = 2
    a = separate_touching(lab)
    b = separate_touching(np.where(lab == 1, 2, np.where(lab == 2, 1, 0)))
    assert np.array_equal(a > 0, b > 0) and (a[:, 2] == 0).all() and (a[:, 3] == 0).all()


# ------------------------------------------------------- pipeline on CGAL output
@pytest.fixture(scope="module")
def forest():
    return S.make_forest(size_m=120, gsd=0.25, seed=0)


def test_candidates_satisfy_filter_and_domain(forest):
    """Every retained x* passes Cor. 9.9 and has B(x*,R) inside the image;
    candidates are sorted by score (eq. 5.5, gamma = 1 -> U) descending."""
    img = S.crop(forest, 30, 30, 30)
    cfg, f = SABDConfig(), FilterConfig()
    cands, st = extract_candidates(img, cfg, f)
    assert 0 < len(cands) <= f.top_L and st["num_order3_vertices"] >= len(cands)
    x0, x1, y0, y1 = img.extent()
    for c in cands:
        assert c.kappa > f.tau_kappa and c.margin > f.tau_m
        assert x0 + cfg.R <= c.x[0] <= x1 - cfg.R and y0 + cfg.R <= c.x[1] <= y1 - cfg.R
        assert c.W_hat.sum() == pytest.approx(1.0) and (c.W >= 0).all()
    scores = [c.score for c in cands]
    assert scores == sorted(scores, reverse=True)


def test_region_extraction_matches_labels(forest):
    img = S.crop(forest, 0, 0, 30)
    regs = masks_to_regions(img)
    assert len(regs) == len(np.unique(separate_touching(img.labels))) - 1


def test_end_to_end_localization(forest):
    """16 reference tiles; each query = same area shifted by <= 2 m, brightness x1.15,
    photometric/occupancy noise and <= 1 px segmentation perturbation.
    Pass: every query matched to its own tile, error <= 2*sqrt(2) m,
    and a clear gap D_min < 0.5 * D_second."""
    cfg, f = SABDConfig(), FilterConfig()
    tiles = S.tile_grid(120, 30)
    db = build_reference_database([(t, S.crop(forest, x, y, 30), (x + 15, y + 15)) for t, x, y in tiles],
                                  cfg, f)
    rng = np.random.default_rng(0)
    for n, (tid, x, y) in enumerate(tiles):
        off = rng.integers(-8, 9, 2) * 0.25
        xq, yq = np.clip(x + off[0], 0, 90), np.clip(y + off[1], 0, 90)
        m, _ = localize(S.perturb_query(S.crop(forest, xq, yq, 30), seed=n), db, cfg, f)
        assert m.image_id == tid
        assert np.linalg.norm(m.position - [xq + 15, yq + 15]) <= 2 * np.sqrt(2) + 1e-9
        assert m.distance < 0.5 * m.ranking[1][1]


def test_pipeline_is_deterministic(forest):
    img = S.crop(forest, 60, 60, 30)
    a, _ = extract_candidates(img, SABDConfig(), FilterConfig())
    b, _ = extract_candidates(img, SABDConfig(), FilterConfig())
    assert [tuple(c.x) for c in a] == [tuple(c.x) for c in b]
    assert all(np.array_equal(c.W, d.W) for c, d in zip(a, b))
