"""Workspace orchestration, independent RGB crops and real pipeline integration."""
import json
from pathlib import Path
import sys
import subprocess

import numpy as np
from PIL import Image
import pytest

from experiments.algo_1.common import ROOT, long_path, read_json, sha256, write_json
from experiments.reference_query_workspace import run as workspace


def create_case(root, name='scene', size=(24, 20), crops=None):
    case = root/name
    case.mkdir(parents=True)
    rgb = np.random.default_rng(7).integers(0, 256, (size[1], size[0], 3), dtype=np.uint8)
    Image.fromarray(rgb).save(case/'reference.png')
    crops = crops or [dict(name='left', x0=1, y0=2, width=10, height=9),
                      dict(name='right', x0=12, y0=8, width=12, height=12)]
    (case/'config.json').write_text(json.dumps(dict(reference='reference.png', crops=crops)), encoding='utf-8')
    return case, rgb


def test_prepare_pixels_positions_and_versioned_outputs(tmp_path):
    case, rgb = create_case(tmp_path)
    before = sha256(case/'reference.png')
    report = workspace.run_case(case, prepare_only=True)
    assert report['status'] == 'prepared'
    assert report['parameters'] == workspace.DEFAULTS
    assert report['inputs_unchanged'] and sha256(case/'reference.png') == before
    for row in report['crops']:
        folder = long_path(case/row['output'])
        actual = np.asarray(Image.open(folder/'input/query.png'))
        np.testing.assert_array_equal(actual, rgb[row['y0']:row['y0']+row['height'], row['x0']:row['x0']+row['width']])
        metadata = read_json(folder/'evaluation/ground_truth.json')
        assert metadata == {k: row[k] for k in ('x0', 'y0', 'width', 'height', 'center_x', 'center_y')}
        assert (folder/'figures/crop_location.png').is_file()
        assert not (folder/'pipeline').exists()
    first_hash = sha256(case/'output/run/summary.json')
    second = workspace.run_case(case, prepare_only=True)
    assert second['run'] == 'run_2'
    assert all('/run_2' in row['output'] for row in second['crops'])
    assert sha256(case/'output/run/summary.json') == first_hash
    assert (case/'output/run_2/figures/crops_overview.png').is_file()
    assert (case/'output/run/summary.csv').is_file()
    manifest = read_json(case/'output/run/manifest.json')
    assert all(sha256(case/'output/run'/p) == value for p, value in manifest['files'].items())
    assert all(sha256(case/p) == value for p, value in report['crop_manifests'].items())


@pytest.mark.parametrize('change', [
    lambda c: c['crops'].append(dict(c['crops'][0])),
    lambda c: c['crops'][1].update(name='LEFT'),
    lambda c: c['crops'][0].update(name='../escape'),
    lambda c: c['crops'][0].update(name='CON'),
    lambda c: c['crops'][0].update(width=0),
    lambda c: c['crops'][0].update(x0=-1),
    lambda c: c['crops'][0].update(x0=True),
    lambda c: c['crops'][0].update(width=2.5),
    lambda c: c['crops'][1].update(width=100),
    lambda c: c.update(parameters={'top_k': 0}),
    lambda c: c.update(parameters={'radius': -1}),
    lambda c: c.update(reference='../outside.png'),
])
def test_invalid_config_writes_nothing(tmp_path, change):
    case, _ = create_case(tmp_path)
    config = read_json(case/'config.json')
    change(config)
    write_json(case/'config.json', config)
    with pytest.raises((ValueError, FileNotFoundError)):
        workspace.run_case(case, prepare_only=True)
    assert not (case/'output').exists()
    assert not (case/'crops').exists()


def test_reservation_skips_orphan_crop_outputs(tmp_path):
    case, _ = create_case(tmp_path)
    old = case/'crops/left/output/run'
    old.mkdir(parents=True)
    (old/'preserved.txt').write_text('saved')
    report = workspace.run_case(case, prepare_only=True)
    assert report['run'] == 'run_2'
    assert (old/'preserved.txt').read_text() == 'saved'


def test_all_preflights_every_case_before_writing(tmp_path):
    valid, _ = create_case(tmp_path, 'valid')
    invalid, _ = create_case(tmp_path, 'invalid')
    config = read_json(invalid/'config.json')
    config['crops'][0]['width'] = 10000
    write_json(invalid/'config.json', config)
    with pytest.raises(SystemExit) as exc:
        workspace.main(['--all', '--cases-root', str(tmp_path), '--prepare-only'])
    assert exc.value.code == 2
    assert not (valid/'output').exists() and not (invalid/'output').exists()


def test_cli_all_prepare(tmp_path):
    create_case(tmp_path, 'first')
    create_case(tmp_path, 'second')
    result = subprocess.run([sys.executable, '-B', '-m', 'experiments.reference_query_workspace.run',
        '--all', '--cases-root', str(tmp_path), '--prepare-only'], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert (tmp_path/'first/output/run/summary.json').exists()
    assert (tmp_path/'second/output/run/summary.json').exists()


def test_failed_crop_continues_and_reference_built_once(tmp_path, monkeypatch):
    case, _ = create_case(tmp_path)
    builds, calls = [], []

    def build(config, output):
        builds.append(config)
        folder = workspace.descriptor_folder(output, workspace.DEFAULTS)
        folder.mkdir(parents=True)
        write_json(folder/'metadata.json', dict(retained_candidate_count=1))
        return output

    def localize(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            raise RuntimeError('one broken crop')
        folder = long_path(kwargs['output'])
        folder.mkdir()
        write_json(folder/'summary.json', dict(status='no_query_candidates', prediction=None,
                   evaluation={'status': 'no_prediction'}, query_count=0))
        return folder

    monkeypatch.setattr(workspace, 'run_pipeline', build)
    monkeypatch.setattr(workspace.localization, 'run_localization', localize)
    report = workspace.run_case(case)
    assert len(builds) == 1 and len(calls) == 2
    assert calls[0]['database'] == calls[1]['database']
    assert report['status'] == 'error'
    assert [row['status'] for row in report['crops']] == ['error', 'no_query_candidates']
    assert (case/'crops/left/output/run/error.txt').is_file()
    assert (case/'crops/right/output/run/summary.json').is_file()
    assert all(set(c) >= {'query', 'database', 'ground_truth'} for c in calls)


def test_reference_failure_still_exports_each_crop(tmp_path, monkeypatch):
    case, _ = create_case(tmp_path)
    def fail(*args, **kwargs):
        raise RuntimeError('reference failed')
    monkeypatch.setattr(workspace, 'run_pipeline', fail)
    report = workspace.run_case(case)
    assert report['status'] == 'error'
    assert all(row['status'] == 'reference_error' for row in report['crops'])
    assert all((case/row['output']/'input/query.png').exists() for row in report['crops'])


def test_real_empty_reference_and_query_are_reported(tmp_path):
    case, _ = create_case(tmp_path)
    Image.new('RGB', (24, 20), 'white').save(case/'reference.png')
    report = workspace.run_case(case)
    assert report['reference_count'] == 0
    assert report['status'] == 'completed_with_unmatched'
    for row in report['crops']:
        assert row['status'] == 'no_reference_candidates'
        folder = long_path(case/row['output'])
        summary = read_json(folder/'summary.json')
        assert summary['prediction'] is None and summary['query_count'] == 0
        assert summary['evaluation']['status'] == 'no_prediction'
        assert (folder/'pipeline/05_candidates/metrics/summary.json').exists()
        assert (folder/'pipeline/figures/localization.png').exists()


@pytest.fixture(scope='module')
def real_case(tmp_path_factory):
    case = tmp_path_factory.mktemp('workspace_real')/'forest'
    case.mkdir()
    with Image.open(ROOT/'examples/rung-ngap-man-can-gio-viviu-14.jpg') as image:
        image.crop((438, 401, 711, 740)).save(case/'reference.png')
    crops = [dict(name='first', x0=20, y0=20, width=233, height=299),
             dict(name='second', x0=15, y0=15, width=233, height=299),
             dict(name='small', x0=0, y0=0, width=8, height=8)]
    write_json(case/'config.json', dict(reference='reference.png', crops=crops))
    calls = []
    build = workspace.run_pipeline
    with pytest.MonkeyPatch.context() as patch:
        def counted(*args, **kwargs):
            calls.append(kwargs['output'])
            return build(*args, **kwargs)
        patch.setattr(workspace, 'run_pipeline', counted)
        report = workspace.run_case(case)
    return case, report, calls


def test_real_shared_database_and_independent_query_detection(real_case):
    case, report, builds = real_case
    assert len(builds) == 1
    assert report['reference_count'] > 0
    assert report['inputs_unchanged']
    database_ids = []
    for row in report['crops']:
        folder = long_path(case/row['output'])
        summary = read_json(folder/'summary.json')
        if row['name'] == 'small':
            assert summary['status'] == 'no_query_candidates'
            assert summary['query_count'] == 0 and summary['prediction'] is None
        else:
            assert summary['status'] in ('matched', 'ambiguous')
            assert summary['query_count'] > 0
        assert summary['ground_truth_used_for_inference'] is False
        assert summary['reference_centers_used_for_query_detection'] is False
        database_ids.append(summary['configuration']['database'])
        assert (folder/'pipeline/figures/localization.png').is_file()
        detection = read_json(folder/'pipeline/query_candidates/metrics/summary.json')
        assert not detection['raw_cache_reused'] and detection['source_run'] == ''
        assert long_path(ROOT/detection['reference_image']).is_relative_to(folder)
        assert row['image_center_error_px'] == summary['evaluation'].get('image_center_error_px')
    assert len(set(database_ids)) == 1


def test_changed_ground_truth_does_not_change_prediction(real_case, tmp_path, monkeypatch):
    case, report, _ = real_case
    folder = long_path(case/report['crops'][0]['output'])
    before = read_json(folder/'pipeline/summary.json')
    truth = read_json(folder/'evaluation/ground_truth.json')
    changed = long_path(tmp_path/'changed_truth.json')
    write_json(changed, dict(truth, x0=truth['x0']+1, center_x=truth['center_x']+1))
    destination = long_path(tmp_path/'reevaluated')
    original = workspace.localization.read_json
    def checked_read(path):
        if Path(path) == changed:
            assert (destination/'prediction.json').is_file()
        return original(path)
    monkeypatch.setattr(workspace.localization, 'read_json', checked_read)
    workspace.localization.run_localization(database=before['configuration']['database'],
        query=folder/'input/query.png', ground_truth=changed, lambda_g=1, lambda_a=.5,
        gsd=.1, tau_s=60, top_k=5, output=destination)
    after = read_json(destination/'summary.json')
    assert after['prediction'] == before['prediction']
    assert after['evaluation'] != before['evaluation']
    with np.load(destination/'metrics/distances.npz') as left, np.load(folder/'pipeline/metrics/distances.npz') as right:
        np.testing.assert_array_equal(left['distances'], right['distances'])
