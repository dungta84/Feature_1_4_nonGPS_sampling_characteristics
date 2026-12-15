"""Tests of the CGAL generalized canopy-region Voronoi engine (C++/Python boundary).

Pass/fail criteria are stated in each docstring.  All data are deterministic.
"""
import numpy as np
import pytest

import itertools

from gvd_uav import CGAL_VERSION, Region, kappa_from_units, kappa_invariant, region_voronoi_vertices


def sq(x0, x1, y0, y1):
    return np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], float)


def three_squares(offset=0.0):
    return [Region(0, [sq(-3, -2 + offset, -.5, .5)]),
            Region(1, [sq(2 - offset, 3, -.5, .5)]),
            Region(2, [sq(-.5, .5, 2 - offset, 3)])]


def kappa_ref(u):
    J = np.array([u[0] - u[1], u[1] - u[2]])
    return np.linalg.svd(J, compute_uv=False).min()


def test_engine_is_cgal():
    """The extension is the CGAL build (no substitute library)."""
    assert CGAL_VERSION.split(".")[0].isdigit()


def test_known_vertex_three_squares():
    """Pass: exactly one order-3 vertex at (0,0) (|err| < 1e-9), rho* = 2,
    projections (-2,0),(2,0),(0,2), kappa = sigma_min([[2,0],[-1,1]])."""
    g = region_voronoi_vertices(three_squares())
    assert len(g) == 1
    np.testing.assert_allclose(g.vertices[0], [0, 0], atol=1e-9)
    assert g.regions[0].tolist() == [0, 1, 2]
    assert g.rho[0] == pytest.approx(2.0, abs=1e-9)
    np.testing.assert_allclose(g.projections[0], [[-2, 0], [2, 0], [0, 2]], atol=1e-9)
    u = [np.array([1., 0.]), np.array([-1., 0.]), np.array([0., -1.])]
    assert g.kappa_sorted[0] == pytest.approx(kappa_ref(u), abs=1e-12)
    assert g.kappa[0] == pytest.approx(max(kappa_ref([u[p] for p in q])
                                           for q in itertools.permutations(range(3))), abs=1e-12)
    assert np.isinf(g.margin[0])                 # K = 3: no competing region


def test_margin_with_fourth_region():
    """Pass: a 4th square at distance 7 from (0,0) gives m(x*) = 7 - 2 = 5."""
    regs = three_squares() + [Region(3, [sq(-.5, .5, -8, -7)])]
    g = region_voronoi_vertices(regs)
    i = int(np.where((g.regions == [0, 1, 2]).all(1))[0][0])
    np.testing.assert_allclose(g.vertices[i], [0, 0], atol=1e-9)
    assert g.margin[i] == pytest.approx(5.0, abs=1e-9)


def test_distances_equal_and_minimal():
    """Pass: at every returned x*, the three listed regions are at distance
    rho* (abs. err < 1e-6; inputs are snapped to a 2^-24 grid) and every other region is at distance >= rho* + m."""
    rng = np.random.default_rng(0)
    regs, centres = [], []
    while len(regs) < 12:                       # pairwise disjoint octagons (STEP 1 guarantee)
        cx, cy = rng.uniform(0, 40, 2)
        a = rng.uniform(1, 2.5)
        if any(np.hypot(cx - x, cy - y) < a + r + 0.5 for x, y, r in centres):
            continue
        t = np.linspace(0, 2 * np.pi, 9)[:-1] + rng.uniform(0, 1)
        regs.append(Region(len(regs), [np.c_[cx + a * np.cos(t), cy + a * np.sin(t)]]))
        centres.append((cx, cy, a))
    g = region_voronoi_vertices(regs)
    assert len(g) > 0

    def dist(p, ring):
        best = np.inf
        for a, b in zip(ring, np.roll(ring, -1, 0)):
            ab = b - a
            t = np.clip(np.dot(p - a, ab) / ab.dot(ab), 0, 1)
            best = min(best, np.linalg.norm(a + t * ab - p))
        return best

    for v in range(len(g)):
        d = np.array([dist(g.vertices[v], r.rings[0]) for r in regs])
        trip = g.regions[v]
        np.testing.assert_allclose(d[trip], g.rho[v], atol=1e-6)   # input snapped to a 6e-8 grid
        others = np.delete(d, trip)
        assert others.min() >= g.rho[v] + g.margin[v] - 1e-6
        assert g.margin[v] > 0


def test_relabeling_invariance():
    """Prop. 9.3: permuting region labels leaves the vertex set unchanged."""
    regs = three_squares() + [Region(3, [sq(4, 5, 4, 5)]), Region(4, [sq(-6, -5, 3, 4)])]
    g0 = region_voronoi_vertices(regs)
    perm = {0: 40, 1: 12, 2: 7, 3: 99, 4: 3}
    g1 = region_voronoi_vertices([Region(perm[r.region_id], r.rings) for r in regs])
    np.testing.assert_allclose(g0.vertices, g1.vertices, atol=1e-12)
    np.testing.assert_allclose(g0.kappa, g1.kappa, atol=1e-12)
    mapped = np.sort(np.vectorize(perm.get)(g0.regions), axis=1)
    assert sorted(map(tuple, mapped)) == sorted(map(tuple, g1.regions))


def test_degenerate_four_region_tie_is_rejected():
    """Four squares symmetric about the origin: (0,0) is equidistant to 4
    regions, so m(x*) = 0 and it must not be reported (Def. 9.1 / eq. 9.3)."""
    regs = [Region(0, [sq(2, 3, -.5, .5)]), Region(1, [sq(-3, -2, -.5, .5)]),
            Region(2, [sq(-.5, .5, 2, 3)]), Region(3, [sq(-.5, .5, -3, -2)])]
    g = region_voronoi_vertices(regs)
    assert not np.any(np.linalg.norm(g.vertices, axis=1) < 1e-6)
    gd = region_voronoi_vertices(regs, keep_degenerate=True)
    near = np.linalg.norm(gd.vertices, axis=1) < 1e-6
    assert near.any() and np.all(gd.margin[near] <= 1e-9)


@pytest.mark.parametrize("delta", [0.01, 0.05, 0.1])
def test_theorem_9_6_displacement_bound(delta):
    """Thm 9.6: enlarging each square by delta (Hausdorff distance delta)
    moves the vertex by at most 16*sqrt(2)*delta / (3*kappa), for the
    label-invariant kappa and a fortiori for kappa_sorted <= kappa."""
    g0 = region_voronoi_vertices(three_squares())
    g1 = region_voronoi_vertices(three_squares(offset=delta))
    assert len(g1) == 1
    shift = np.linalg.norm(g1.vertices[0] - g0.vertices[0])
    assert shift <= 16 * np.sqrt(2) * delta / (3 * g0.kappa[0]) + 1e-12


def test_region_with_hole_and_multiple_components():
    """A region may have a hole / several components (even-odd rule): a
    vertex inside the hole is outside the region and may be reported; no
    reported vertex lies inside any region."""
    outer = sq(-10, 10, -10, 10); hole = sq(-6, 6, -6, 6)[::-1]
    regs = [Region(0, [outer, hole], [False, True]),
            Region(1, [sq(-4, -3, -1, 1)]), Region(2, [sq(3, 4, -1, 1)]),
            Region(3, [sq(-1, 1, 3, 4), sq(20, 21, 20, 21)])]
    g = region_voronoi_vertices(regs)
    assert len(g) > 0
    inside_ring = (np.abs(g.vertices) <= 10).all(1) & (np.abs(g.vertices) >= 6).any(1)
    assert not inside_ring.any()


def test_kappa_closed_form_matches_svd():
    rng = np.random.default_rng(1)
    for _ in range(50):
        a = rng.uniform(0, 2 * np.pi, 3)
        u = [np.array([np.cos(t), np.sin(t)]) for t in a]
        assert kappa_from_units(*u) == pytest.approx(kappa_ref(u), abs=1e-10)


def test_determinism_and_input_validation():
    regs = three_squares() + [Region(3, [sq(4, 5, 4, 5)])]
    a = region_voronoi_vertices(regs); b = region_voronoi_vertices(regs[::-1])
    assert np.array_equal(a.vertices, b.vertices) and np.array_equal(a.kappa, b.kappa)
    with pytest.raises(ValueError):
        region_voronoi_vertices(three_squares()[:2])
    with pytest.raises(ValueError):
        Region(0, [np.zeros((2, 2))])


def test_kappa_invariant_under_all_orderings():
    """sigma_min(J) depends on the order of (i,j,l) (ratio up to the golden
    ratio); kappa_invariant is the same for all 6 orderings and >= each one."""
    rng = np.random.default_rng(2)
    worst = 1.0
    for _ in range(200):
        a = rng.uniform(0, 2 * np.pi, 3)
        u = [np.array([np.cos(t), np.sin(t)]) for t in a]
        vals = [kappa_from_units(*[u[p] for p in q]) for q in itertools.permutations(range(3))]
        inv = [kappa_invariant(*[u[p] for p in q]) for q in itertools.permutations(range(3))]
        assert max(inv) - min(inv) < 1e-12
        assert inv[0] == pytest.approx(max(vals), abs=1e-12)
        worst = max(worst, max(vals) / min(vals))
    assert worst <= (1 + 5 ** 0.5) / 2 + 1e-9


def test_overlapping_regions_are_rejected():
    """The CGAL traits require non-crossing boundaries (pairwise disjoint C_k)."""
    regs = [Region(0, [sq(0, 2, 0, 2)]), Region(1, [sq(1, 3, 1, 3)]), Region(2, [sq(5, 6, 5, 6)])]
    with pytest.raises(ValueError):
        region_voronoi_vertices(regs)


def test_collinear_border_segments_of_different_regions():
    """Regression (SIGFPE): regions cut by the same straight border have exactly
    collinear boundary segments; the tiny per-region perturbation keeps CGAL's
    exact constructions finite."""
    regs = [Region(0, [sq(0, 2, 0, 1)]), Region(1, [sq(3, 5, 0, 1)]), Region(2, [sq(6, 8, 0, 1)]),
            Region(3, [sq(3, 5, 4, 6)])]
    g = region_voronoi_vertices(regs)
    assert len(g) >= 1 and np.all(np.isfinite(g.vertices))
