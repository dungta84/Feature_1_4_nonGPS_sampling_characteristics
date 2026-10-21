"""Independent analytic expectations for continuous pixel-edge affine coordinates."""
from importlib import import_module

import numpy as np
import pytest

from experiments.hcmut_v2_feature4.georeference import PixelUTMTransform, flip_vertical

EAST, NORTH = 681320., 1191100.
GSD = 100/512
TRANSFORM = PixelUTMTransform((GSD, 0, EAST-50, 0, -GSD, NORTH+50))


def test_gallery_center_and_corners_have_no_extra_half_pixel():
    points = [[256, 256], [0, 0], [512, 0], [512, 512], [0, 512]]
    expected = [[EAST, NORTH], [EAST-50, NORTH+50], [EAST+50, NORTH+50],
                [EAST+50, NORTH-50], [EAST-50, NORTH-50]]
    np.testing.assert_allclose(TRANSFORM.upper_left_to_utm(points), expected, rtol=0, atol=1e-8)
    # +u moves east, +v moves south. A pixel index isn't a pixel-edge coordinate.
    center, right, down = TRANSFORM.upper_left_to_utm([[256, 256], [257, 256], [256, 257]])
    np.testing.assert_array_equal(right-center, [GSD, 0])
    np.testing.assert_array_equal(down-center, [0, -GSD])
    np.testing.assert_array_equal(TRANSFORM.upper_left_to_utm([.5, .5]),
                                  [EAST-50+GSD/2, NORTH+50-GSD/2])


def test_roundtrips_both_directions_and_inverse_coefficients():
    pixels = np.array([[0, 0], [512, 512], [256, 256], [123.25, 456.75], [.5, 511.5], [-10, 550]])
    utm = TRANSFORM.upper_left_to_utm(pixels)
    np.testing.assert_allclose(TRANSFORM.utm_to_upper_left(utm), pixels, rtol=0, atol=1e-8)
    independent_utm = np.array([[681300.1234567, 1191123.456789], [EAST, NORTH], [EAST+100, NORTH-200]])
    np.testing.assert_allclose(TRANSFORM.upper_left_to_utm(TRANSFORM.utm_to_upper_left(independent_utm)),
                               independent_utm, rtol=0, atol=1e-8)
    inverse = PixelUTMTransform(TRANSFORM.inverse_affine)
    np.testing.assert_allclose(inverse.upper_left_to_utm(utm), pixels, rtol=0, atol=1e-8)


def test_feature4_boundaries_centers_and_arbitrary_points():
    local = np.array([[0, 0], [0, 512], [512, 0], [512, 512], [256, 256],
                      [123.25, 456.75], [.5, 511.5]])
    expected = np.column_stack((EAST+(local[:, 0]-256)*GSD, NORTH+(local[:, 1]-256)*GSD))
    utm = TRANSFORM.lower_left_to_utm(local, image_height=512)
    np.testing.assert_allclose(utm, expected, rtol=0, atol=1e-8)
    np.testing.assert_allclose(TRANSFORM.utm_to_lower_left(utm, image_height=512), local, rtol=0, atol=1e-8)
    # Check against the actual Feature 4 helper and descriptor pixel-center convention.
    upper_left = import_module('experiments.algo_1.08_localization.code.localization').upper_left
    for point in local:
        np.testing.assert_array_equal(flip_vertical(point, 512), upper_left(point, 512))
    np.testing.assert_array_equal(flip_vertical([.5, 511.5], 512), [.5, .5])


def test_general_affine_rotation_shear_and_unequal_scales():
    transform = PixelUTMTransform((.3, .07, EAST, -.04, -.2, NORTH))
    points = np.array([[10, 20], [0, 0], [300.125, 400.625]])
    expected = np.column_stack((EAST+.3*points[:, 0]+.07*points[:, 1],
                                NORTH-.04*points[:, 0]-.2*points[:, 1]))
    np.testing.assert_allclose(transform.upper_left_to_utm(points), expected, rtol=0, atol=1e-8)
    np.testing.assert_allclose(transform.utm_to_upper_left(expected), points, rtol=0, atol=1e-8)
    # Non-square image: the flip uses H, never W or H-1.
    np.testing.assert_allclose(transform.lower_left_to_utm([[10, 80]], image_height=100),
                               expected[:1], rtol=0, atol=1e-8)


def test_batch_empty_shapes_float64_and_input_preservation():
    points = np.arange(12, dtype=np.int32).reshape(2, 3, 2)
    before = points.copy()
    result = TRANSFORM.lower_left_to_utm(points, image_height=512)
    assert result.shape == points.shape and result.dtype == np.float64
    np.testing.assert_array_equal(points, before)
    np.testing.assert_allclose(TRANSFORM.utm_to_lower_left(result, image_height=512), points, rtol=0, atol=1e-8)
    assert TRANSFORM.upper_left_to_utm(np.empty((0, 2))).shape == (0, 2)
    assert TRANSFORM.lower_left_to_utm(np.empty((0, 2)), image_height=512).shape == (0, 2)
    assert TRANSFORM.upper_left_to_utm([256, 256]).shape == (2,)


@pytest.mark.parametrize('points', [[], [1], [[1, 2, 3]], [np.nan, 2], [1, np.inf],
                                     ['1', '2'], [True, False], [1j, 2]])
def test_invalid_coordinates_fail_closed(points):
    with pytest.raises(ValueError):
        TRANSFORM.upper_left_to_utm(points)
    with pytest.raises(ValueError):
        TRANSFORM.utm_to_upper_left(points)


@pytest.mark.parametrize('height', [0, -1, np.inf, np.nan, True, '512', [512]])
def test_invalid_height_fails_closed(height):
    with pytest.raises(ValueError):
        TRANSFORM.lower_left_to_utm([1, 2], image_height=height)


@pytest.mark.parametrize('affine', [[1, 2], [0, 0, 0, 0, 1, 0], [1, 2, 0, 2, 4, 0],
                                     [1, 0, np.nan, 0, 1, 0], ['1']*6, [True]*6])
def test_invalid_or_singular_affine_fails_closed(affine):
    with pytest.raises(ValueError):
        PixelUTMTransform(affine)
