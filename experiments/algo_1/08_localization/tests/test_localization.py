"""Pixel localization, honest crop evaluation and independent query integration."""
from importlib import import_module
import copy
from pathlib import Path
import numpy as np
import pytest
from PIL import Image

from experiments.algo_1.common import ROOT, long_path, read_json, sha256, write_json
localize_match = import_module('experiments.algo_1.08_localization.code.localization').localize_match
upper_left = import_module('experiments.algo_1.08_localization.code.localization').upper_left
evaluate_crop = import_module('experiments.algo_1.08_localization.code.evaluation').evaluate_crop
runner = import_module('experiments.algo_1.08_localization.code.run_algorithm_1')

BUNDLE = ('experiments/algo_1/testing/07_matching/runs/trials/'
          'run_/tau_60_R60')
QUERY = BUNDLE+'/query_crop_001/crop.png'
GT = BUNDLE+'/query_crop_001/crop.json'
DATABASE = BUNDLE+'/database'


def synthetic_prediction():
    return localize_match(dict(query_row=0, reference_row=1, query_id=5, reference_id=99, distance=.25),
                          [[20, 40]], [[10, 20], [300, 500]], [100, 80], [1000, 1000])


def test_candidate_lookup_and_separate_image_center_extension():
    prediction = synthetic_prediction()
    assert prediction['candidate']['reference_px_lower_left'] == [300, 500]
    assert prediction['candidate']['reference_px_upper_left'] == [300, 500]
    assert prediction['candidate']['query_id'] == 5 and prediction['candidate']['reference_id'] == 99
    extension = prediction['image_center_extension']
    assert extension['reference_px_lower_left'] == [330, 500]
    assert extension['reference_px_upper_left'] == [330, 500]
    assert extension['footprint_ref_lower_left_xywh'] == [280, 460, 100, 80]
    assert extension['part_of_algorithm_1'] is False and prediction['georeferenced'] is False


def test_upper_left_conversion_is_its_own_inverse_without_half_pixel_shift():
    assert upper_left([10.25, 20.75], 300) == [10.25, 279.25]
    assert upper_left(upper_left([10.25, 20.75], 300), 300) == [10.25, 20.75]


def test_crop_evaluation_known_zero_and_shifted_truth_does_not_mutate_prediction():
    prediction = synthetic_prediction()
    saved = copy.deepcopy(prediction)
    truth = dict(x0=280, y0=460, width=100, height=80)
    result = evaluate_crop(prediction, truth, [100, 80], [1000, 1000])
    assert result['candidate_error_px'] == result['image_center_error_px'] == 0
    shifted = evaluate_crop(prediction, dict(truth, x0=283, y0=464), [100, 80], [1000, 1000])
    assert shifted['candidate_error_px'] == shifted['image_center_error_px'] == 5
    assert prediction == saved


def test_no_prediction_or_ground_truth_is_explicit():
    assert localize_match(None, [], [], [100, 80], [1000, 1000]) is None
    assert evaluate_crop(None, None, [100, 80], [1000, 1000]) == dict(status='not_provided')
    result = evaluate_crop(None, dict(x0=0, y0=0, width=100, height=80), [100, 80], [1000, 1000])
    assert result['status'] == 'no_prediction' and 'image_center_error_px' not in result


@pytest.mark.parametrize('truth', [
    dict(x0=-1, y0=0, width=100, height=80), dict(x0=0, y0=0, width=99, height=80),
    dict(x0=999, y0=0, width=100, height=80), dict(x0=0, y0=0, width=100, height=80, center_x=99),
])
def test_invalid_evaluation_rectangles(truth):
    with pytest.raises(ValueError):
        evaluate_crop(synthetic_prediction(), truth, [100, 80], [1000, 1000])


@pytest.fixture(scope='module')
def real_trial(tmp_path_factory):
    folder = tmp_path_factory.mktemp('localize')
    run = runner.run_localization(database=DATABASE, query=QUERY, ground_truth=GT,
                                  lambda_g=1, lambda_a=.5, output=folder/'run')
    return run, read_json(run/'summary.json')


def test_real_query_is_detected_independently_and_distance_ids_are_traceable(real_trial):
    run, summary = real_trial
    assert summary['reference_count'] == 41 and summary['query_count'] == 3
    assert summary['query_hull_count'] == 7 and summary['query_raw_candidate_count'] == 4
    assert summary['reference_centers_used_for_query_detection'] is False
    assert summary['ground_truth_used_for_inference'] is False
    query = run/'query_descriptor/tau_60/R_60'
    with np.load(query/'descriptors.npz') as arrays, np.load(run/'metrics/distances.npz') as distances:
        assert arrays['candidate_ids'].tolist() == [1, 2, 3]
        assert arrays['S'].shape == (3, 128)
        np.testing.assert_array_equal(arrays['S'], np.c_[arrays['W_geom'], arrays['W_app']])
        np.testing.assert_array_equal(distances['query_ids'], arrays['candidate_ids'])
        assert distances['distances'].shape == (3, 41)
        assert np.isfinite(distances['distances']).all()
        winner = summary['winner']
        assert distances['query_ids'][winner['query_row']] == winner['query_id']
        assert distances['reference_ids'][winner['reference_row']] == winner['reference_id']
        assert distances['distances'][winner['query_row'], winner['reference_row']] == winner['distance']
        assert winner['distance'] == distances['distances'].min()
    assert summary['evaluation']['ground_truth_center_px_upper_left'] == [574.5, 570.5]
    assert summary['evaluation']['candidate_error_px'] == pytest.approx(summary['evaluation']['image_center_error_px'])
    meta = read_json(run/'query_candidates/metrics/summary.json')
    assert not meta['raw_cache_reused'] and meta['config']['image'].endswith('/input/query.png')
    assert read_json(run/'query_descriptor/metrics/summary.json')['full_image_audit'] is True


def test_manifests_input_preservation_and_csv_outputs(real_trial):
    run, summary = real_trial
    assert summary['inputs_unchanged']
    manifest = read_json(run/'manifest.json')
    for relative, digest in manifest['files'].items():
        assert sha256(run/relative) == digest
    for source, digest in manifest['input_sha256'].items():
        assert sha256(source) == digest
    assert sha256(run/'input/query.png') == sha256(ROOT/QUERY)
    import csv
    with (run/'metrics/all_pairs.csv').open(newline='') as stream:
        assert len(list(csv.DictReader(stream))) == 123
    with (run/'metrics/top_matches.csv').open(newline='') as stream:
        assert len(list(csv.DictReader(stream))) == 15
    assert (run/'figures/localization.png').is_file()


def test_ground_truth_is_opened_after_prediction_and_detection_receives_only_rgb(real_trial, tmp_path, monkeypatch):
    original_read, original_detection = runner.read_json, runner.run_candidates
    run_path = long_path(tmp_path/'changed_gt')
    gt = read_json(ROOT/GT)
    changed = dict(gt, x0=gt['x0']+3, y0=gt['y0']+4,
                   center_x=gt['center_x']+3, center_y=gt['center_y']+4)
    truth_path = tmp_path/'changed.json'
    write_json(truth_path, changed)
    observed = []

    def checked_read(path):
        if Path(path).name == 'changed.json':
            assert (run_path/'prediction.json').is_file()
            observed.append('gt_after_prediction')
        return original_read(path)

    def checked_detection(**kwargs):
        assert 'raw_cache' not in kwargs and 'source_run' not in kwargs
        assert set(kwargs) == {'image', 'taus', 'gsd', 'segmentation', 'output'}
        assert Path(kwargs['image']).name == 'query.png'
        observed.append('independent_rgb_detection')
        return original_detection(**kwargs)

    monkeypatch.setattr(runner, 'read_json', checked_read)
    monkeypatch.setattr(runner, 'run_candidates', checked_detection)
    second = runner.run_localization(database=DATABASE, query=QUERY, ground_truth=truth_path,
                                      lambda_g=1, lambda_a=.5, output=run_path)
    second_summary = read_json(second/'summary.json')
    assert observed == ['independent_rgb_detection', 'gt_after_prediction']
    assert second_summary['prediction'] == real_trial[1]['prediction']
    assert second_summary['evaluation'] != real_trial[1]['evaluation']


def test_empty_rgb_writes_failure_artifacts_without_fabricating_position(tmp_path):
    query = tmp_path/'blank.png'
    Image.new('RGB', (130, 160), 'white').save(query)
    run = runner.run_localization(database=DATABASE, query=query, lambda_g=1, lambda_a=.5,
                                  output=tmp_path/'empty')
    summary = read_json(run/'summary.json')
    assert summary['status'] == 'no_query_candidates' and summary['prediction'] is None
    assert summary['evaluation']['status'] == 'not_provided'
    with np.load(run/'metrics/distances.npz') as arrays:
        assert arrays['distances'].shape == (0, 41)
    assert (run/'manifest.json').is_file()


def test_no_overwrite_and_invalid_weights_before_creating_outputs(real_trial, tmp_path):
    with pytest.raises(FileExistsError):
        runner.run_localization(database=DATABASE, query=QUERY, lambda_g=1, lambda_a=.5,
                                output=real_trial[0])
    with pytest.raises(ValueError):
        runner.run_localization(database=DATABASE, query=QUERY, lambda_g=0, lambda_a=.5,
                                output=tmp_path/'invalid')
    assert not (tmp_path/'invalid').exists()
