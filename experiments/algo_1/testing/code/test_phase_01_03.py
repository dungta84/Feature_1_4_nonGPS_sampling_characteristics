"""Line-1 contracts, topology edge cases and independent audit failure detection."""
from pathlib import Path
import runpy

import numpy as np
import pytest
import shapely

from gvd_uav.canopy_regions import find_canopy_regions, region_geometry
from gvd_uav.data_types import GeoRaster, Region
from gvd_uav.image_io import SegmentationParams, segment_rgb
from gvd_uav.uav_localization import separate_touching

AUDIT = runpy.run_path(str(Path(__file__).resolve().parents[2] /
                          "phase_03_compact_sets/code/validate_phase_01_03.py"))


def raster(labels):
    return GeoRaster(np.ones(labels.shape), (labels > 0).astype(float), .1, labels=labels)


@pytest.fixture(scope="module")
def real_input():
    return AUDIT["input_metadata"]()


def test_real_input_pixel_values_coordinates_and_no_resize(real_input):
    rgb, meta = real_input
    assert rgb.shape == (1095, 876, 3)
    assert meta["resizing"] is False and meta["source_dtype"] == "uint8"
    r = GeoRaster(np.ones(rgb.shape[:2]), np.zeros(rgb.shape[:2]), .1)
    np.testing.assert_allclose(r.pixel_to_world([0,1094], [0,875]), [[.05,109.45],[87.55,.05]])
    np.testing.assert_allclose(meta["omega_xyxy_m"], [0,0,87.6,109.5])


@pytest.mark.parametrize("feature,mode", [("lab", "crowns"), ("lab", "components"), ("hsv", "crowns")])
def test_real_image_audit_and_raw_ring_validity(real_input, feature, mode):
    rgb, _ = real_input
    params = SegmentationParams(region_mode=mode, veg_feature=feature)
    seg = segment_rgb(rgb, .1, params)
    report = AUDIT["segmentation_metrics"](seg, params)
    if mode == "crowns":
        # Validate that the auditor exposes the observed defect, without accepting it.
        assert report["status"] == "FAIL"
        assert report["unlabelled_canopy_pixels"] > 0
        assert [k for k, v in report["checks"].items() if not v] == ["canopy_equals_positive_labels"]
    else:
        assert report["status"] == "PASS"
    family = find_canopy_regions(seg.raster)
    assert AUDIT["compact_metrics"](seg.raster, family)["status"] == "PASS"
    assert all(shapely.Polygon(r).is_valid for reg in family.regions for r in reg.rings)


@pytest.mark.parametrize("feature", ["lab", "hsv"])
@pytest.mark.xfail(strict=True, reason="Observed watershed leaves unlabelled canopy pixels; no production fix authorized")
def test_crowns_full_canopy_coverage_acceptance(real_input, feature):
    rgb, _ = real_input
    seg = segment_rgb(rgb, .1, SegmentationParams(region_mode="crowns", veg_feature=feature))
    assert np.array_equal(seg.canopy, seg.raster.labels > 0)


def test_holes_disconnected_parent_ids_and_border_closure(tmp_path):
    labels = np.zeros((70,100), np.int32)
    labels[0:20,0:20] = 7  # border clipping and closed contour
    labels[25:55,5:35] = 22
    labels[33:45,13:27] = 0  # hole
    labels[4:15,50:60] = 91
    labels[35:48,60:75] = 91  # disconnected same parent
    r = raster(labels)
    family = find_canopy_regions(r)
    report = AUDIT["compact_metrics"](r, family)
    assert report["status"] == "PASS"
    assert family.ids() == [7,22,91]
    assert report["total_holes"] == 1 and report["n_multi_component"] == 1
    assert not family.geoms[22].covers(shapely.Point(2., 3.))
    assert family.geoms[91].geom_type == "MultiPolygon"
    output = tmp_path/"topology.geojson"
    family.to_geojson(str(output))
    import json
    features = json.loads(output.read_text())["features"]
    assert all(shapely.geometry.shape(f["geometry"]).equals(family.geoms[f["properties"]["region_id"]]) for f in features)


def test_touching_instances_symmetric_area_loss():
    labels = np.zeros((60,90), np.int32)
    labels[10:40,5:35] = 5
    labels[10:40,35:65] = 13
    labels[45:55,70:80] = 42
    r = raster(labels)
    family = find_canopy_regions(r)
    report = AUDIT["compact_metrics"](r, family)
    assert report["status"] == "PASS"
    assert report["separation_pixels_removed"] == 60
    assert report["separation_pixel_area_loss_m2"] == pytest.approx(.6)
    assert report["polygon_area_loss_m2"] == pytest.approx(.6)
    assert report["min_pair_gap_m"] == pytest.approx(.2)
    assert set(family.ids()) == {5,13,42}
    swapped = labels.copy()
    swapped[labels == 5], swapped[labels == 13] = 13, 5
    assert np.array_equal(separate_touching(swapped) > 0, family.labels > 0)


def test_diagonal_adjacency_remains_disjoint_polygonally():
    labels = np.zeros((40,60), np.int32)
    labels[5:15,5:15] = 8
    labels[15:25,15:25] = 24
    labels[5:15,40:50] = 55
    r = raster(labels)
    family = find_canopy_regions(r)
    report = AUDIT["compact_metrics"](r, family)
    assert report["status"] == "PASS" and report["separation_pixels_removed"] == 0
    assert report["min_pair_gap_m"] > 0


def test_audit_detects_dropped_tiny_region_ids():
    labels = np.zeros((40,60), np.int32)
    labels[5:15,5:15] = 2
    labels[20:30,20:30] = 9
    labels[5:15,40:50] = 33
    labels[35,55] = 70
    r = raster(labels)
    report = AUDIT["compact_metrics"](r, find_canopy_regions(r))
    assert report["status"] == "FAIL"
    assert report["discarded_ids"] == [70]
    assert not report["checks"]["original_ids_preserved"]


def test_audit_detects_nonfinite_fields(real_input):
    rgb, _ = real_input
    params = SegmentationParams(region_mode="components")
    seg = segment_rgb(rgb, .1, params)
    seg.raster.G[0,0] = np.nan
    seg.raster.Phi[1,1] = np.inf
    report = AUDIT["segmentation_metrics"](seg, params)
    assert report["status"] == "FAIL"
    assert not report["checks"]["g_finite"] and not report["checks"]["phi_finite"]


def test_region_even_odd_geometry_preserves_hole_and_components():
    exterior = np.array([[0,0],[4,0],[4,4],[0,4]], float)
    hole = np.array([[1,1],[3,1],[3,3],[1,3]], float)
    separate = np.array([[6,0],[7,0],[7,1],[6,1]], float)
    geom = region_geometry(Region(71, [exterior, hole, separate]))
    assert geom.is_valid and geom.geom_type == "MultiPolygon"
    assert geom.area == pytest.approx(13)
    assert not geom.covers(shapely.Point(2,2))
