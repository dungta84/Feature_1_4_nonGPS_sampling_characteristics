"""Geometry, coordinate, seam, deterministic identity and isolation acceptance tests."""
from copy import deepcopy
from importlib import import_module
import os

import numpy as np
import pytest
import shapely
from shapely.geometry import Polygon, box

common = import_module('experiments.hcmut_feature 4.src.common')
geometry = import_module('experiments.hcmut_feature 4.src.geometry')
pipeline = import_module('experiments.hcmut_feature 4.src.pipeline')
geo = import_module('experiments.hcmut_feature 4.src.geo')
from gvd_uav.canopy_regions import find_canopy_regions
from gvd_uav.data_types import GeoRaster


def three_sites():
    return {3: box(1, 4, 2, 6), 7: box(8, 4, 9, 6), 19: box(4, 8, 6, 9)}


def config():
    value = common.read_json(common.PROJECT/'configs/m1_reference.json')
    value.update(analysis_gsd_m=1., grid_steps_analysis_px=[1., .5])
    return value


def test_analytical_order_three_vertex_and_fourth_site_gap():
    sites = three_sites()
    audit = geometry.audit_point([5, 5], [3, 7, 19], sites, (0, 10, 0, 10), .001)
    assert audit['exact_geometry_valid'] and audit['outside_union']
    assert audit['tie_distance'] == 3 and audit['tie_residual'] == 0
    assert audit['fourth_nearest_distance'] is None
    sites[40] = box(4, 0, 6, 1)
    audit = geometry.audit_point([5, 5], [3, 7, 19], sites, (0, 10, 0, 10), .001)
    assert audit['fourth_nearest_distance'] == 4 and audit['fourth_gap'] == 1
    assert audit['exact_geometry_valid']


def test_four_way_tie_is_preserved_as_ambiguity():
    sites = three_sites()
    sites[40] = box(4, 1, 6, 2)
    audit = geometry.audit_point([5, 5], [3, 7, 19], sites, (0, 10, 0, 10), .001)
    assert not audit['exact_geometry_valid']
    assert audit['vertex_type'] == 'higher_order_ambiguous'
    assert len(audit['tied_site_ids']) == 4 and audit['fourth_gap'] == 0
    raw, retained, _ = geometry.detect(sites, (10, 10), np.ones((10, 10), bool), config(), 'fixture', progress=lambda s: None)
    assert any(r['reject_reason'] == 'higher_order_tie' for r in raw)
    assert not any(np.hypot(r['x_m']-5, r['y_m']-5) < .001 for r in retained)


def test_distance_to_nonconvex_sets_is_not_centroid_distance():
    long_set = Polygon([(0, 0), (8, 0), (8, 1), (1, 1), (1, 8), (0, 8)])
    sites = {1: long_set, 2: box(6, 2, 7, 3), 3: box(8, 7, 9, 8)}
    point = shapely.Point(7, 1.1)
    assert long_set.distance(point) < sites[2].distance(point)
    assert long_set.centroid.distance(point) > sites[2].centroid.distance(point)
    labels, xs, ys = geometry.legacy.nearest_hull_labels(sites, (0, 10, 0, 10), 1, .2)
    assert labels[np.argmin(abs(ys-1.1)), np.argmin(abs(xs-7.1))] == 1


def test_numerical_detection_deterministic_global_ids_and_no_spatial_clustering():
    sites = three_sites()
    valid = np.ones((10, 10), bool)
    a, kept_a, _ = geometry.detect(sites, (10, 10), valid, config(), 'fixture', progress=lambda s: None)
    b, kept_b, _ = geometry.detect(dict(reversed(list(sites.items()))), (10, 10), valid, config(), 'fixture', progress=lambda s: None)
    assert a == b and kept_a == kept_b and len(kept_a) == 1
    np.testing.assert_allclose([kept_a[0]['x_m'], kept_a[0]['y_m']], [5, 5], rtol=0, atol=1e-7)
    assert len({r['raw_id'] for r in a}) == len(a)
    assert any(r['status'] == 'duplicate' for r in a)
    assert {r['vertex_id'] for r in a if r['status'] in ('retained', 'duplicate')} == {kept_a[0]['vertex_id']}


def test_invalid_domain_vertex_is_not_retained():
    valid = np.ones((10, 10), bool)
    valid[4:7, 4:7] = False
    raw, kept, _ = geometry.detect(three_sites(), (10, 10), valid, config(), 'fixture', progress=lambda s: None)
    assert not kept
    assert any(r['reject_reason'] == 'outside_reviewed_valid_domain' for r in raw)


def test_whole_label_objects_cross_io_boundaries_without_split_or_coordinate_shift():
    labels = np.zeros((60, 70), np.int32)
    labels[5:45, 20:42] = 19  # crosses both hypothetical 32-row/column I/O seams
    labels[8:18, 50:62] = 73
    labels[47:56, 4:12] = 90
    raster = GeoRaster(np.zeros(labels.shape), np.zeros(labels.shape), .2, labels=labels)
    original = find_canopy_regions(raster)
    used, regions, hulls, reports = geometry.extract_sites(labels, .2)
    assert set(regions) == {19, 73, 90}
    np.testing.assert_array_equal(used, original.labels)
    for ident in regions:
        assert regions[ident].equals_exact(original.geoms[ident], 1e-12)
        assert hulls[ident].equals(original.geoms[ident].convex_hull)
    assert len(reports) == 3


def test_batch_seams_use_all_global_sites_including_distant_neighbor():
    sites = three_sites()
    # A distant fourth site remains part of the global universe, no local halo cutoff.
    sites[101] = box(30, 20, 31, 21)
    labels, xs, ys = geometry.legacy.nearest_hull_labels(sites, (0, 40, 0, 40), 1, .5)
    records = pipeline.seam_audit(labels, xs, ys, sites, 1, .5)
    assert records and all(r['passed'] for r in records)
    corrupt = labels.copy()
    corrupt[31, 0] = 999
    with pytest.raises(ValueError, match='seam'):
        pipeline.seam_audit(corrupt, xs, ys, sites, 1, .5)


def test_native_pixel_geographic_mapping_roundtrip_and_axis_conventions():
    native = [2.343739999997642e-7, 0, 106.656865, 0, -2.3174099999998577e-7, 10.776812]
    # Known source pixel-center for the fixed gallery center, independent of query GPS.
    point = [[6066.7691195607185, 27009.158082708716], [12354, 14939], [.5, .5]]
    forward = np.asarray(geo.request_geo('map', points=point, native_affine=native)['result'])
    np.testing.assert_allclose(forward[0, 2:], [681320, 1191100], rtol=0, atol=1e-6)
    back = np.asarray(geo.request_geo('map', points=forward[:, 2:].tolist(), native_affine=native, inverse=True)['result'])
    np.testing.assert_allclose(back[:, :2], point, rtol=0, atol=2e-7)
    assert forward[0, 0] > 100 and 0 < forward[0, 1] < 20  # lon first, lat second


def test_vertex_local_ll_to_global_analysis_and_native_coordinates():
    frame = dict(gsd_m=.2, analysis_affine=[.2, 0, 681270, 0, -.2, 1191150],
        native_affine=[2.343739999997642e-7, 0, 106.656865, 0, -2.3174099999998577e-7, 10.776812],
        native_size_wh=[24708, 29878], source_sha256='fixture')
    rows = [dict(analysis_x_px=156., analysis_y_px_lower_left=144., status='retained')]
    result = pipeline.map_vertices(rows, [100, 100, 312, 300], frame)
    assert result['passed']
    assert rows[0]['analysis_global_u_px'] == 256
    assert rows[0]['analysis_global_v_px'] == 256
    np.testing.assert_allclose([rows[0]['easting_m'], rows[0]['northing_m']], [681321.2, 1191098.8], atol=1e-8, rtol=0)


def test_output_escape_and_missing_isolation_rejected(tmp_path, monkeypatch):
    # pytest basetemp is itself inside the designated project.
    assert tmp_path.resolve().is_relative_to(common.PROJECT)
    with pytest.raises(ValueError, match='escapes'):
        common.contained(common.REPOSITORY/'experiments/forbidden.json')
    with pytest.raises(ValueError, match='escapes'):
        common.contained(common.PROJECT/'../forbidden.json')
    assert common.contained(tmp_path/'allowed.json').is_relative_to(common.PROJECT)
    common.isolation()
    monkeypatch.setenv('TEMP', str(common.REPOSITORY))
    with pytest.raises(RuntimeError, match='TEMP'):
        common.isolation()
