"""Fresh RGB-only reference/query integration; generated and external query agree."""
import numpy as np
import pytest
from PIL import Image

from experiments.algorithm_1.common import ROOT, long_path, read_json, sha256, write_json
from experiments.algorithm_1 import run_end_to_end as pipeline


@pytest.mark.parametrize('size,query,expected', [
    ([876, 1095], [233, 299], [321, 398, 233, 299]),
    ([10, 10], [3, 5], [3, 2, 3, 5]),
    ([10, 10], [10, 10], [0, 0, 10, 10]),
])
def test_centre_crop_rounds_left_top_down(size, query, expected):
    assert pipeline.crop_rectangle(size, crop_size=query) == expected


@pytest.mark.parametrize('kwargs', [
    dict(crop_size=[0, 5]), dict(crop_size=[11, 5]), dict(crop_size=[3.5, 5]),
    dict(crop=[-1, 0, 5, 5]), dict(crop=[8, 8, 3, 3]),
    dict(crop_size=[3, 3], crop=[0, 0, 3, 3]), {},
])
def test_invalid_crop_before_any_outputs(kwargs):
    with pytest.raises(ValueError):
        pipeline.crop_rectangle([10, 10], **kwargs)


@pytest.mark.parametrize('options', [
    dict(), dict(reference='x'), dict(reference='x', query='q', crop_size=[2, 2]),
    dict(reference='x', crop_size=[2, 2], ground_truth='gt'),
    dict(reference='x', query='q', lambda_a=0),
    dict(reference='x', query='q', radius=np.nan),
    dict(reference='x', query='q', top_k=True),
    dict(reference='x', query='q', raw_cache='not_allowed'),
])
def test_bad_config_is_rejected(options):
    with pytest.raises(ValueError):
        pipeline.resolved_config(options)


@pytest.fixture(scope='module')
def fresh_rgb_trial(tmp_path_factory):
    folder = long_path(tmp_path_factory.mktemp('fresh'))
    reference = folder/'standalone_reference.png'
    # Fresh local image; no labels, descriptor cache or historical run is used.
    with Image.open(ROOT/'examples/rung-ngap-man-can-gio-viviu-14.jpg') as rgb:
        rgb.crop((438, 401, 711, 740)).save(reference)
    run = pipeline.run_end_to_end(dict(reference=str(reference), crop=[20, 20, 233, 299]),
                                 output=folder/'generated')
    return folder, reference, run, read_json(run/'summary.json')


def test_fresh_reference_build_and_query_are_independent(fresh_rgb_trial):
    folder, reference, run, summary = fresh_rgb_trial
    assert summary['reference_count'] > 0 and summary['query_count'] > 0
    assert summary['historical_cache_used'] is False
    assert summary['reference_built_from_rgb'] is True
    assert summary['ground_truth_used_for_inference'] is False
    assert summary['reference_centers_used_for_query_detection'] is False
    assert summary['status'] in ('matched', 'ambiguous')
    for relative in ('reference/phase_05_candidates', 'query/query_candidates'):
        meta = read_json(run/relative/'metrics/summary.json')
        assert not meta['raw_cache_reused'] and meta['source_run'] == ''
        assert str(run) in str(long_path(ROOT/meta['reference_image']))
    assert sha256(reference) == summary['input_sha256'][str(reference)]
    db = run/summary['reference_descriptor_bundle']/'database'
    assert read_json(db/'metadata.json')['reference_image_sha256'] == sha256(run/'input/reference.png')
    assert 'run_20261018' not in (run/'config.json').read_text()
    manifest = read_json(run/'manifest.json')
    assert all(sha256(run/p) == digest for p, digest in manifest['files'].items())
    assert all(sha256(p) == digest for p, digest in manifest['input_sha256'].items())


def test_external_query_same_pixels_and_changed_truth_leave_prediction_identical(fresh_rgb_trial):
    folder, reference, generated, first = fresh_rgb_trial
    changed_truth = folder/'external_truth.json'
    truth = read_json(generated/'evaluation/ground_truth.json')
    write_json(changed_truth, dict(truth, x0=truth['x0']+3, y0=truth['y0']+4,
                                  center_x=truth['center_x']+3, center_y=truth['center_y']+4))
    external = pipeline.run_end_to_end(dict(reference=str(reference),
        query=str(generated/'input/query.png'), ground_truth=str(changed_truth)), output=folder/'external')
    second = read_json(external/'summary.json')
    assert second['prediction'] == first['prediction']
    assert second['reference_count'] == first['reference_count']
    assert second['query_count'] == first['query_count']
    assert second['evaluation'] != first['evaluation']
    np.testing.assert_array_equal(np.load(external/'query/metrics/distances.npz')['distances'],
                                  np.load(generated/'query/metrics/distances.npz')['distances'])


def test_external_query_without_truth_has_no_reported_error(fresh_rgb_trial):
    folder, reference, generated, first = fresh_rgb_trial
    run = pipeline.run_end_to_end(dict(reference=str(reference), query=str(generated/'input/query.png')),
                                 output=folder/'no_truth')
    result = read_json(run/'summary.json')
    assert result['prediction'] == first['prediction']
    assert result['evaluation'] == dict(status='not_provided')
    assert not (run/'evaluation/ground_truth.json').exists()


def test_empty_reference_writes_null_prediction_and_skips_query(tmp_path):
    reference = tmp_path/'empty_reference.png'
    Image.new('RGB', (130, 160), 'white').save(reference)
    run = pipeline.run_end_to_end(dict(reference=reference, crop_size=[60, 80]),
                                 output=tmp_path/'no_reference')
    summary = read_json(run/'summary.json')
    assert summary['status'] == 'no_reference_candidates'
    assert summary['prediction'] is None and summary['reference_count'] == 0
    assert summary['query_stage_skipped'] and summary['query_count'] is None
    assert not list(run.rglob('reference_descriptors.npz'))
    assert (run/'manifest.json').exists() and (run/'figures/localization.png').exists()


def test_empty_query_writes_null_prediction(fresh_rgb_trial):
    folder, reference, _, _ = fresh_rgb_trial
    blank = folder/'empty_query.png'
    Image.new('RGB', (80, 90), 'white').save(blank)
    run = pipeline.run_end_to_end(dict(reference=str(reference), query=str(blank)), output=folder/'no_query')
    result = read_json(run/'summary.json')
    assert result['status'] == 'no_query_candidates' and result['prediction'] is None
    assert result['query_count'] == 0 and not result['query_stage_skipped']
    assert result['evaluation'] == dict(status='not_provided')


def test_reference_hash_is_enforced_before_query_inference(fresh_rgb_trial, monkeypatch):
    folder, reference, _, _ = fresh_rgb_trial
    original = pipeline.run_localization

    def corrupt_derived_reference(**kwargs):
        meta = read_json(kwargs['database']/'metadata.json')
        path = long_path(ROOT/meta['reference_image_id'])
        with Image.open(path) as image:
            rgb = np.asarray(image).copy()
        rgb[0, 0] ^= 255
        Image.fromarray(rgb).save(path)
        return original(**kwargs)

    monkeypatch.setattr(pipeline, 'run_localization', corrupt_derived_reference)
    with pytest.raises(ValueError, match='Reference RGB hash mismatch'):
        pipeline.run_end_to_end(dict(reference=str(reference), crop=[20, 20, 233, 299]),
                                output=folder/'corrupt')
    assert not (folder/'corrupt/manifest.json').exists()
    assert not (folder/'corrupt/query').exists()


def test_cli_precedence_and_query_mode_override(tmp_path, monkeypatch):
    config = tmp_path/'config.json'
    write_json(config, dict(reference='reference.png', crop_size=[20, 30], tau_s=80, radius=80))
    result = tmp_path/'fake_run'
    result.mkdir()
    write_json(result/'summary.json', dict(status='matched'))
    captured = []

    def fake_run(cfg, output=None):
        captured.append(cfg)
        return result

    monkeypatch.setattr(pipeline, 'run_end_to_end', fake_run)
    assert pipeline.main(['--config', str(config), '--query', 'query.png', '--tau-s', '60']) == 0
    assert captured[0]['query'] == 'query.png' and 'crop_size' not in captured[0]
    assert captured[0]['tau_s'] == 60 and captured[0]['radius'] == 80
    assert captured[0]['lambda_a'] == .5


def test_cli_output_is_resolved_against_repository_root(tmp_path, monkeypatch):
    result = tmp_path/'fake_result'
    result.mkdir()
    write_json(result/'summary.json', dict(status='matched'))
    captured = []
    def fake_run(cfg, output=None):
        captured.append(output)
        return result
    monkeypatch.setattr(pipeline, 'run_end_to_end', fake_run)
    relative = 'experiments/algorithm_1/testing/phase_08_localization/runs/trials/test_cli_target'
    assert pipeline.main(['--reference', 'ref.png', '--crop-size', '20', '30', '--out', relative]) == 0
    assert captured == [(ROOT/relative).resolve()]


def test_outside_crop_and_existing_run_do_not_overwrite(fresh_rgb_trial, tmp_path):
    _, reference, generated, _ = fresh_rgb_trial
    with pytest.raises(ValueError, match='fit inside'):
        pipeline.run_end_to_end(dict(reference=reference, crop=[270, 0, 5, 5]),
                                output=tmp_path/'invalid')
    assert not (tmp_path/'invalid').exists()
    digest = sha256(generated/'manifest.json')
    with pytest.raises(FileExistsError):
        pipeline.run_end_to_end(dict(reference=reference, crop_size=[50, 50]), output=generated)
    assert sha256(generated/'manifest.json') == digest
