from math import radians, tan

import pytest

from experiments.rung_sac.exif_calibration import north_up_angle, variants


def test_clockwise_yaw_becomes_counter_clockwise_north_up_rotation():
    assert north_up_angle(0) == 0
    assert north_up_angle(90) == 270  # facing east: turn the image a quarter clockwise
    assert north_up_angle(169.05) == pytest.approx(190.95)
    assert north_up_angle(-10) == pytest.approx(10)


def test_variants_take_yaw_medians_and_the_exif_footprint_scale():
    rows = [dict(RelativeAltitude=70.0, FOV=73.74, FlightYawDegree=yaw, GimbalYawDegree=173.3)
            for yaw in (171.0, 171.1, 171.2)]
    registered = dict(native_size_wh=[4000, 3000], angle_ccw_deg=190.95, px_per_native_px=0.1)
    chosen, exif_factor = variants(rows, registered)
    assert exif_factor == pytest.approx(2 * 70 * tan(radians(73.74) / 2) / 0.2 / 4000)
    assert chosen['exif_flight_yaw_exif_scale'] == pytest.approx((188.9, exif_factor))
    assert chosen['exif_gimbal_yaw_exif_scale'][0] == pytest.approx(186.7)
    assert chosen['exif_flight_yaw_calib_scale'][1] == 0.1
    assert chosen['calib_angle_exif_scale'][0] == 190.95
