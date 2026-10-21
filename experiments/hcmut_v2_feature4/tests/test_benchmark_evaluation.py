"""Metric definitions, failure denominators, ranking semantics and scoring gate."""
import json

import numpy as np
import pytest

from experiments.hcmut_v2_feature4.evaluate_benchmark import (
    error_statistics, nearest_gallery_recall, verify_predictions, load_shared_scorer, baseline_evidence,
)
from experiments.hcmut_v2_feature4.gallery_index import DEFAULT_DATASET_ROOT, file_sha256
from experiments.hcmut_v2_feature4.reference_database import write_json
from experiments.hcmut_v2_feature4.run_benchmark import prediction_tables


def test_error_statistics_match_numpy_and_failures_stay_in_denominators():
    errors = [0., 10., 20., 50., 100.]
    got = error_statistics(errors)
    assert got['mean_top1_error_m'] == np.mean(errors)
    assert got['median_top1_error_m'] == np.median(errors)
    assert got['p90_top1_error_m'] == np.percentile(errors, 90)
    assert got['max_top1_error_m'] == 100
    assert got['success_at_m'] == {'10': .4, '20': .6, '50': .8}
    failed = error_statistics([0., 10., np.inf])
    assert failed['failure_count'] == 1 and failed['failure_rate'] == 1/3
    assert failed['mean_top1_error_m'] == failed['max_top1_error_m'] == failed['p90_top1_error_m'] == 'inf'
    assert failed['median_top1_error_m'] == 10
    assert failed['success_at_m']['10'] == 2/3
    assert failed['conditional_on_finite_predictions']['count'] == 2


def test_nearest_identity_and_spatial_radius_are_different_targets():
    queries = [dict(query_id='q', easting_m='0', northing_m='0')]
    gallery = [dict(gallery_id='nearest', easting_m='1', northing_m='0'),
               dict(gallery_id='nearby', easting_m='9', northing_m='0')]
    predictions = [dict(query_id='q', rank='1', gallery_id='nearby'),
                   dict(query_id='q', rank='2', gallery_id='nearest')]
    identities, _ = nearest_gallery_recall(queries, gallery, predictions)
    assert identities['recall_at_1'] == 0 and identities['recall_at_5'] == 1
    scorer, _ = load_shared_scorer(DEFAULT_DATASET_ROOT)
    spatial, _ = scorer.score(queries, gallery, predictions)
    assert spatial['overall']['recall_at_1']['10'] == 1


def test_gallery_center_scoring_is_not_continuous_center_scoring():
    scorer, _ = load_shared_scorer(DEFAULT_DATASET_ROOT)
    queries = [dict(query_id='q', easting_m='0', northing_m='0')]
    gallery = [dict(gallery_id='g', easting_m='20', northing_m='0')]
    g, _ = scorer.score(queries, gallery, [dict(query_id='q', rank='1', gallery_id='g')])
    c, _ = scorer.score(queries, gallery, [dict(query_id='q', rank='1', easting_m='1', northing_m='0', matched_gallery_id='g')])
    assert g['overall']['mean_top1_error_m'] == 20
    assert c['overall']['mean_top1_error_m'] == 1


def test_ambiguous_and_empty_outcomes_export_explicit_primary_failure_rows():
    results = [dict(query_id='a', status='ambiguous', prediction=None, ranked_galleries=[],
                    total_seconds=1, minimum_tie_count=3),
               dict(query_id='b', status='no_query_candidates', prediction=None,
                    ranked_galleries=[], total_seconds=2)]
    gallery, centers, diagnostics, statuses = prediction_tables(results)
    assert len(gallery) == len(centers) == len(statuses) == 2
    assert all(row['status'] == 'failure' for row in gallery+centers)
    assert {row['query_id'] for row in gallery} == {'a', 'b'} and not diagnostics
    summary = error_statistics([np.inf, np.inf])
    assert summary['failure_rate'] == 1 and summary['success_at_m']['50'] == 0


def test_scoring_gate_rejects_missing_incomplete_or_tampered_predictions(tmp_path):
    with pytest.raises(FileNotFoundError):
        verify_predictions(tmp_path)
    (tmp_path/'prediction_manifest.json').write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError):
        verify_predictions(tmp_path)
    required = ['config.json', 'gallery_predictions.csv', 'center_predictions.csv', 'query_status.csv']
    for name in required:
        (tmp_path/name).write_text('original', encoding='utf-8')
    manifest = dict(schema='hcmut_feature4_predictions_v1', complete=True, full_benchmark=True,
        query_count=112, gallery_count=393, ground_truth_positions_used_for_inference=False,
        query_ids=[f'q{i}' for i in range(112)], artifact_sha256={n: file_sha256(tmp_path/n) for n in required})
    (tmp_path/'prediction_manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    assert verify_predictions(tmp_path)['query_count'] == 112
    (tmp_path/'center_predictions.csv').write_text('changed', encoding='utf-8')
    with pytest.raises(ValueError, match='checksum'):
        verify_predictions(tmp_path)


def test_saved_denseuav_notebook_has_verified_spatial_threshold_definitions():
    baseline = baseline_evidence(DEFAULT_DATASET_ROOT)
    assert baseline['verified_spatial_recall_at_1'] == pytest.approx({'10': .4554, '20': .8214, '50': .9196}, abs=1e-12)
    assert baseline['verified_spatial_recall_at_5'] == pytest.approx({'10': .7321, '20': .9821, '50': .9821}, abs=1e-12)
    assert baseline['reported_unqualified_recall_at_1'] == .5268
    assert 'Not established' in baseline['unqualified_recall_target_definition']
