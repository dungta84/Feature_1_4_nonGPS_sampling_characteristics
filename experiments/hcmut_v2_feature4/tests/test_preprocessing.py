"""Independent camera-scale and geometric/image orientation expectations."""
import numpy as np
import pytest

from experiments.hcmut_v2_feature4.preprocessing import QueryFrame, estimate_nadir_gsd, prepare_rgb


def test_explicit_camera_model_units_and_scale():
    assert estimate_nadir_gsd(height_agl_m=80, focal_length_mm=8,
                              sensor_width_mm=12, image_width_px=6000) == .02
    frame = QueryFrame((400, 200), .1, .2, 0)
    assert frame.scale == .5 and frame.output_size_wh == (200, 100)
    np.testing.assert_array_equal(frame.source_to_prepared_ul([[0, 0], [200, 100], [400, 200]]),
                                  [[0, 0], [100, 50], [200, 100]])
    before = np.array([100.25, 70.75])
    np.testing.assert_allclose(frame.prepared_to_source_ll(frame.source_to_prepared_ll(before)), before, rtol=0, atol=1e-10)
    np.testing.assert_array_equal(frame.source_to_prepared_ll([200, 100]), [100, 50])
    # Metric offsets are preserved under isotropic scale, not same pixel counts.
    difference = frame.source_to_prepared_ul([210, 100])-frame.source_to_prepared_ul([200, 100])
    np.testing.assert_array_equal(difference*.2, [1, 0])


@pytest.mark.parametrize('heading,k', [(0, 0), (90, -1), (180, 2), (270, 1), (-90, 1)])
def test_right_angle_images_and_pixel_centers_match_numpy_rotation(heading, k):
    image = np.arange(6*8*3, dtype=np.uint8).reshape(6, 8, 3)
    frame = QueryFrame((8, 6), .1953125, .1953125, heading)
    np.testing.assert_array_equal(prepare_rgb(image, frame), np.rot90(image, k=k))
    center = np.array(frame.source_size_wh)/2
    np.testing.assert_allclose(frame.source_to_prepared_ul(center), np.array(frame.output_size_wh)/2, rtol=0, atol=1e-12)


@pytest.mark.parametrize('heading', [13.7, 45, 123.1, -162])
def test_arbitrary_rotation_crop_is_valid_centered_and_invertible(heading):
    frame = QueryFrame((200, 100), .05, .1953125, heading)
    w, h = frame.output_size_wh
    corners = frame.prepared_to_source_ul([[0, 0], [w, 0], [w, h], [0, h]])
    assert (corners >= -1e-8).all() and (corners <= [200+1e-8, 100+1e-8]).all()
    points = np.array([[.5, .5], [100, 50], [12.25, 30.75]])
    np.testing.assert_allclose(frame.prepared_to_source_ul(frame.source_to_prepared_ul(points)), points, rtol=0, atol=1e-10)
    np.testing.assert_allclose(frame.linear.T@frame.linear, np.eye(2)*frame.scale**2, rtol=0, atol=1e-12)
    image = np.full((100, 200, 3), 173, dtype=np.uint8)
    np.testing.assert_array_equal(prepare_rgb(image, frame), np.full((h, w, 3), 173, dtype=np.uint8))
    assert frame.as_dict()['translation_to_utm'] is None


def test_heading_sign_maps_image_top_east_at_clockwise_90():
    frame = QueryFrame((200, 100), .1, .1, 90)
    center, top = frame.source_to_prepared_ul([[100, 50], [100, 40]])
    np.testing.assert_allclose(top-center, [10, 0], rtol=0, atol=1e-10)


@pytest.mark.parametrize('gsd,heading', [(0, 0), (-1, 0), (np.nan, 0), (.1, np.inf), (.1, True)])
def test_invalid_scale_or_heading_rejected(gsd, heading):
    with pytest.raises(ValueError):
        QueryFrame((400, 200), gsd, .1953125, heading)


def test_camera_estimate_does_not_supply_missing_sensor_or_agl():
    with pytest.raises(TypeError):
        estimate_nadir_gsd(focal_length_mm=8.38, image_width_px=5472)
    with pytest.raises(ValueError):
        estimate_nadir_gsd(height_agl_m=-1, focal_length_mm=8, sensor_width_mm=12, image_width_px=6000)
