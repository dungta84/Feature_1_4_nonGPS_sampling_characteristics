"""Unchanged Feature 4 primitives, deterministic extraction and visible rejections."""
import numpy as np
import pytest

from experiments.hcmut_v2_feature4 import features


def three_crowns():
    image = np.full((64, 64, 3), [90, 60, 40], dtype=np.uint8)
    yy, xx = np.indices((64, 64))
    for x, y in [(12, 12), (51, 12), (32, 50)]:
        image[(xx-x)**2+(yy-y)**2 < 8**2] = [20, 180, 20]
    return image


def test_real_primitive_extraction_is_deterministic_with_raw_layout():
    first, report = features.extract_features(three_crowns())
    second, again = features.extract_features(three_crowns())
    assert report['status'] == 'ready' and report['hull_count'] >= 3
    assert len(first['S']) > 0 and first['S'].shape[1] == 128
    np.testing.assert_array_equal(first['S'], np.c_[first['W_geom'], first['W_app']])
    for key in first:
        np.testing.assert_array_equal(first[key], second[key])
    assert report['descriptor_count'] == again['descriptor_count']
    assert report['boundary_limited_count'] == len(first['S'])  # keep clipped disks


def test_empty_regions_are_an_explicit_outcome():
    arrays, report = features.extract_features(np.full((32, 32, 3), 255, dtype=np.uint8))
    assert report['status'] == 'no_usable_regions'
    assert arrays['S'].shape == (0, 128) and arrays['centers_px'].shape == (0, 2)
    assert report['raw_candidate_count'] == report['descriptor_count'] == 0


def test_no_numerical_candidates_is_explicit(monkeypatch):
    monkeypatch.setattr(features, 'union_candidates', lambda *args: ([], [], []))
    arrays, report = features.extract_features(three_crowns())
    assert report['status'] == 'no_valid_candidates' and arrays['S'].shape == (0, 128)


def test_invalid_descriptor_rejection_retains_local_id(monkeypatch):
    def invalid(*args):
        return np.zeros(64), np.zeros(64), np.full(128, np.nan)
    monkeypatch.setattr(features, 'compute_integral_descriptor', invalid)
    config = features.FeatureConfig()
    records = [dict(index=17, x_m=10*config.gsd_m_per_px, y_m=15*config.gsd_m_per_px)]
    arrays, rejections = features.describe_candidates(three_crowns(), records, config)
    assert arrays['S'].shape == (0, 128)
    assert rejections[0]['local_candidate_id'] == 17 and rejections[0]['reason'] == 'invalid_descriptor'


def test_zero_descriptor_is_retained_and_not_a_matching_success():
    config = features.FeatureConfig()
    records = [dict(index=1, x_m=10*config.gsd_m_per_px, y_m=15*config.gsd_m_per_px)]
    arrays, rejections = features.describe_candidates(np.zeros((32, 32, 3), dtype=np.uint8), records, config)
    assert not rejections and len(arrays['S']) == 1
    assert not arrays['S'].any()


@pytest.mark.parametrize('config', [dict(radius_px=0), dict(gsd_m_per_px=-1), dict(tau_s_px=np.nan), dict(steps_px=(1, 1))])
def test_invalid_feature_config(config):
    with pytest.raises(ValueError):
        features.FeatureConfig(**config)
