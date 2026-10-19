from types import SimpleNamespace
from importlib import import_module

import numpy as np
from shapely.geometry import box, Polygon, MultiPolygon

to_regions = import_module('experiments.algo_1.04_gvd.code.geometry').to_regions
validate_vertices = import_module('experiments.algo_1.04_gvd.code.geometry').validate_vertices
from gvd_uav.canopy_regions import region_geometry
from gvd_uav.voronoi_wrapper import region_voronoi_vertices
from experiments.trials.overlap_resolution.common import prepare, export_geometries
from experiments.trials.overlap_resolution.exact_edt.implementation import resolve
from experiments.trials.overlap_resolution.metrics import evaluate, family_report


def test_geometry_roundtrip_preserves_holes_components_and_parent_id():
    geom = MultiPolygon([Polygon([(0,0),(4,0),(4,4),(0,4)],
                                 holes=[[(1,1),(1,2),(2,2),(2,1)]]), box(6,0,7,1)])
    region = to_regions({73: geom})[0]
    assert region.region_id == 73
    assert sum(region.is_hole) == 1
    assert region_geometry(region).equals(geom)


def test_cgal_vertices_independently_checked_with_sparse_parent_ids():
    geoms = {7: box(1,1,2,2), 23: box(6,1,7,2), 91: box(3.5,6,4.5,7)}
    gvd = region_voronoi_vertices(to_regions(geoms), bbox=(0,8,0,8))
    records = validate_vertices(gvd, geoms, (0,8,0,8), 1e-6)
    assert records and all(r['valid'] for r in records)
    assert all(set(r['active_region_ids']) == set(geoms) for r in records)


def test_validator_rejects_unequal_distances_and_fourth_site_tie():
    geoms = {1: box(0,0,1,1), 2: box(3,0,4,1), 3: box(0,3,1,4), 4: box(3,3,4,4)}
    fake = SimpleNamespace(vertices=np.array([[2.,2.], [2.,1.5]]), regions=np.array([[1,2,3],[1,2,3]]))
    records = validate_vertices(fake, geoms, (0,4,0,4), 1e-6)
    assert not records[0]['valid']  # Four-way nearest tie is not an ordinary order-three vertex.
    assert records[0]['fourth_site_margin_m'] == 0
    assert not records[1]['valid']
    assert records[1]['tie_residual_m'] > 1e-6


def test_edt_to_cgal_handoff_preserves_ids_and_resolves_overlap():
    original = {7: box(1,1,2,2), 23: box(6,1,7,2), 91: box(3.5,6,4.5,7)}
    hulls = {k: g.buffer(1.5, join_style='mitre').convex_hull for k,g in original.items()}
    prepared = prepare(original, hulls, gsd=.25)
    result = resolve(prepared, ambiguity_px=2)
    resolved = export_geometries(prepared, result.labels)
    report, _, _ = evaluate(prepared, result.labels, result.ambiguous, resolved)
    assert report['passed']
    handoff = {k:g.buffer(-.0125, join_style='mitre').simplify(0) for k,g in resolved.items()}
    assert handoff.keys() == original.keys()
    family = family_report(handoff)
    assert family['touching_pairs'] == family['overlapping_pairs'] == 0
    gvd = region_voronoi_vertices(to_regions(handoff), bbox=(0,8,0,8))
    records = validate_vertices(gvd, handoff, (0,8,0,8), 1e-6)
    assert records and all(r['valid'] for r in records)
