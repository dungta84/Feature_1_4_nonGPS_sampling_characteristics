"""Pipeline order: STEP 1 (closed regions C_k) -> STEP 2 (Voronoi diagram of the
sets C_k).  Each test states its pass criterion; all data are deterministic.

The checks of STEP 2 are independent of CGAL: distances to the regions are
evaluated directly (shapely) at sample points and compared with the diagram.
"""
import numpy as np
import pytest
import shapely

from gvd_uav import GeoRaster, Region
from gvd_uav.canopy_regions import find_canopy_regions
from gvd_uav.region_voronoi import generalized_voronoi_of_regions


def raster_from_labels(lab, gsd=0.1):
    lab = np.asarray(lab, np.int32)
    return GeoRaster(G=np.ones(lab.shape), Phi=(lab > 0).astype(float), gsd=gsd, labels=lab)


def disc_labels(n=300, centres=((80, 80), (80, 220), (220, 150), (150, 150)), r=30):
    yy, xx = np.mgrid[0:n, 0:n]
    lab = np.zeros((n, n), np.int32)
    for k, (cy, cx) in enumerate(centres, 1):
        lab[(yy - cy) ** 2 + (xx - cx) ** 2 < r ** 2] = k
    return lab


def nearest_regions(C, p):
    d = sorted((g.distance(p), k) for k, g in C.geoms.items())
    return d


# ------------------------------------------------------------------ STEP 1
def test_step1_regions_are_closed_disjoint_and_validated():
    """K equals the number of instances, every C_k is a valid closed polygonal
    set, and the family is pairwise disjoint."""
    C = find_canopy_regions(raster_from_labels(disc_labels()))
    assert C.K == 4 and C.report["enough_regions_(K>=3)"]
    assert C.report["all_valid"] and C.report["pairwise_disjoint"]
    assert C.report["pairwise_overlaps"] == 0


def test_step1_touching_instances_are_separated():
    """Two touching instances stay two regions and become disjoint."""
    lab = np.zeros((60, 90), np.int32)
    lab[10:50, 10:45] = 1; lab[10:50, 45:80] = 2; lab[52:58, 5:10] = 3
    C = find_canopy_regions(raster_from_labels(lab))
    assert C.K == 3 and C.report["separation_pixels_removed"] > 0
    assert C.report["pairwise_disjoint"]


def test_step2_requires_three_regions():
    lab = np.zeros((60, 60), np.int32); lab[5:20, 5:20] = 1; lab[40:55, 40:55] = 2
    C = find_canopy_regions(raster_from_labels(lab))
    with pytest.raises(ValueError):
        generalized_voronoi_of_regions(C)


# ------------------------------------------------------------------ STEP 2
@pytest.fixture(scope="module")
def discs():
    C = find_canopy_regions(raster_from_labels(disc_labels()))
    return C, generalized_voronoi_of_regions(C)


def test_step2_cells_partition_omega_and_contain_their_region(discs):
    """One cell per region, cells tile Omega (area balance < 1e-9) and C_k is in V_k."""
    C, D = discs
    assert D.report["n_cells"] == C.K and D.report["n_unlabelled_faces"] == 0
    assert D.report["area_balance_rel_err"] < 1e-9
    assert D.report["C_k_in_V_k_min_fraction"] > 1 - 1e-9


def test_step2_cells_agree_with_direct_distances(discs):
    """Independent check: 1500 random points; the nearest region (direct
    distance) owns the cell containing the point (near-ties < 1 cm skipped)."""
    C, D = discs
    rng = np.random.default_rng(0)
    x0, x1, y0, y1 = C.domain
    bad = checked = 0
    for p in np.c_[rng.uniform(x0, x1, 1500), rng.uniform(y0, y1, 1500)]:
        P = shapely.Point(p)
        d = nearest_regions(C, P)
        if d[1][0] - d[0][0] < 0.01:
            continue
        checked += 1
        bad += not D.cells[d[0][1]].buffer(1e-6).contains(P)
    assert checked > 1400 and bad == 0


def test_step2_edges_are_bisectors_between_their_two_regions(discs):
    """Every sampled point of an edge (i,j) is equidistant from C_i and C_j
    (|d_i - d_j| < 1e-3 m) and no other region is closer."""
    C, D = discs
    x0, x1, y0, y1 = C.domain
    n_par = 0
    for (i, j), pl in zip(D.gvd.edge_pairs, D.gvd.edge_polylines()):
        n_par += len(pl) > 2
        ls = shapely.LineString(pl)
        for t in np.linspace(0.05, 0.95, 7):
            p = ls.interpolate(t, normalized=True)
            if not (x0 < p.x < x1 and y0 < p.y < y1):
                continue
            di, dj = C.geoms[int(i)].distance(p), C.geoms[int(j)].distance(p)
            assert abs(di - dj) < 1e-3
            assert nearest_regions(C, p)[0][0] > min(di, dj) - 1e-3
    assert n_par > 0            # curved (point-segment) bisectors are present and sampled


def test_step2_vertices_lie_on_three_cell_boundaries(discs):
    C, D = discs
    assert D.report["vertex_on_3_cell_boundaries_max_dist_m"] < 1e-5
    # the central disc (label 4) is equidistant configuration: vertices exist
    assert D.report["n_order3_vertices"] >= 2


def test_step2_collinear_boundaries_on_the_image_border():
    """Regression: regions cut by the image border have collinear boundary
    segments; the double construction of some Voronoi vertices is then off by
    orders of magnitude.  Verified/exact vertices must give a correct diagram."""
    n = 200
    lab = np.zeros((n, n), np.int32)
    lab[180:200, 10:50] = 1; lab[180:200, 70:110] = 2; lab[185:200, 130:190] = 3   # on the bottom border
    lab[20:60, 20:60] = 4; lab[30:70, 120:170] = 5
    C = find_canopy_regions(raster_from_labels(lab))
    D = generalized_voronoi_of_regions(C)
    assert D.report["n_cells"] == C.K and D.report["area_balance_rel_err"] < 1e-9
    rng = np.random.default_rng(1)
    x0, x1, y0, y1 = C.domain
    for p in np.c_[rng.uniform(x0, x1, 600), rng.uniform(y0, y1, 600)]:
        P = shapely.Point(p)
        d = nearest_regions(C, P)
        if d[1][0] - d[0][0] >= 0.01:
            assert D.cells[d[0][1]].buffer(1e-6).contains(P)


def test_pipeline_order_in_candidate_extraction():
    """extract_candidates runs STEP 1 then STEP 2 and exposes both results."""
    from gvd_uav import FilterConfig, SABDConfig
    from gvd_uav.uav_localization import extract_candidates
    r = raster_from_labels(disc_labels())
    cands, st = extract_candidates(r, SABDConfig(R=3.0), FilterConfig(require_full_disk=False),
                                   compute_cells=True)
    assert st["C"].K == 4 and st["diagram"].report["n_cells"] == 4
    assert st["num_order3_vertices"] == len(st["diagram"].gvd)
