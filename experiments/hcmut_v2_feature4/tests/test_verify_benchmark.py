"""Completion audit rejects corrupted artifacts and incorrect geographic output."""
from copy import deepcopy

import numpy as np
import pytest

from experiments.algo_1.common import descriptor_config
from experiments.hcmut_v2_feature4.benchmark_inputs import load_policy
from experiments.hcmut_v2_feature4.benchmark_matching import match_candidates
from experiments.hcmut_v2_feature4.gallery_index import file_sha256
from experiments.hcmut_v2_feature4.verify_benchmark import verify_cached_match, verify_hashes


def test_hash_verification_rejects_tampering_and_parent_escape(tmp_path):
    root = tmp_path/'run'
    root.mkdir()
    file = root/'predictions.csv'
    file.write_text('frozen', encoding='utf-8')
    digest = file_sha256(file)
    assert verify_hashes(root, {'predictions.csv': digest}) == 1
    file.write_text('changed', encoding='utf-8')
    with pytest.raises(ValueError, match='Checksum'):
        verify_hashes(root, {'predictions.csv': digest})
    outside = tmp_path/'outside'
    outside.write_text('frozen', encoding='utf-8')
    with pytest.raises(ValueError, match='unsafe'):
        verify_hashes(root, {'../outside': file_sha256(outside)})


def test_completion_audit_rejects_wrong_center_and_changed_tie_outcome():
    query = dict(local_candidate_ids=np.array([3]), W_geom=np.ones((1, 64)), W_app=np.ones((1, 64)),
                 centers_px=np.array([[20., 30.]]), boundary_limited=np.array([False]))
    reference = dict(candidate_ids=np.array([0]), local_candidate_ids=np.array([7]), gallery_ids=np.array(['a']),
        W_geom=np.ones((1, 64)), W_app=np.ones((1, 64)), centers_px=np.array([[300., 250.]]),
        centers_utm=np.array([[681330., 1191098.828125]]), boundary_limited=np.array([False]))
    frames = dict(a=dict(image_size_wh=[512, 512], center_utm=[681320., 1191100.],
        pixel_to_utm_affine=[.1953125, 0, 681270., 0, -.1953125, 1191150.]))
    config, policy = descriptor_config(), load_policy()
    saved = match_candidates(query, reference, frames, (100, 80), config, policy)
    saved['frame'] = dict(output_size_wh=[100, 80])
    assert verify_cached_match(query, reference, frames, config, policy, saved) == 1
    wrong = deepcopy(saved)
    wrong['ranked_galleries'][0]['estimated_query_center_utm'][0] += 1
    with pytest.raises(AssertionError):
        verify_cached_match(query, reference, frames, config, policy, wrong)
    wrong = deepcopy(saved)
    wrong['minimum_tie_count'] = 2
    with pytest.raises(ValueError, match='outcome'):
        verify_cached_match(query, reference, frames, config, policy, wrong)
