"""Independent crop, database and lookup tools reuse saved reference artifacts."""
from pathlib import Path

import numpy as np
from PIL import Image
import pytest

from experiments.algo_1.common import ROOT, long_path, read_json, sha256, write_json
from experiments.reference_query_workspace import crop, database, locate
from experiments.reference_query_workspace import run as workspace


def case_config(case, reference='reference.png', **extra):
    write_json(case/'config.json', dict(reference=reference, **extra))


def test_crop_tool_without_configured_crops_preserves_pixels_and_versions(tmp_path):
    case = tmp_path/'scene'
    case.mkdir()
    rgb = np.random.default_rng(15).integers(0, 256, (30, 40, 3), dtype=np.uint8)
    Image.fromarray(rgb).save(case/'reference.png')
    case_config(case)
    source_hash = sha256(case/'reference.png')
    first = crop.export_crop(case, 'corner', 5, 7, 13, 11)
    np.testing.assert_array_equal(np.asarray(Image.open(first/'query.png')), rgb[7:18, 5:18])
    assert read_json(first/'ground_truth.json') == dict(x0=5, y0=7, width=13, height=11, center_x=11.5, center_y=12.5)
    assert read_json(first/'metadata.json')['query_size_wh'] == [13, 11]
    before = sha256(first/'query.png')
    second = crop.export_crop(case, 'corner', 6, 7, 13, 11)
    assert first.name == 'run' and second.name == 'run_2'
    assert sha256(first/'query.png') == before and sha256(case/'reference.png') == source_hash
    assert not (case/'database').exists()
    with pytest.raises(ValueError):
        crop.export_crop(case, 'outside', 35, 7, 13, 11)
    assert not (case/'crops/outside').exists()


def test_crop_cli_config_mode_and_explicit_mode(tmp_path):
    case = tmp_path/'scene'
    case.mkdir()
    Image.new('RGB', (40, 30), 'white').save(case/'reference.png')
    case_config(case, crops=[dict(name='one', x0=0, y0=0, width=20, height=20)])
    assert crop.main(['--case', 'scene', '--cases-root', str(tmp_path), '--from-config']) == 0
    assert crop.main(['--case', 'scene', '--cases-root', str(tmp_path), '--name', 'two',
                     '--x0', '1', '--y0', '2', '--width', '15', '--height', '12']) == 0
    assert (case/'crops/one/input/run/ground_truth.json').exists()
    assert (case/'crops/two/input/run/query.png').exists()
    with pytest.raises(SystemExit):
        crop.main(['--case', 'scene', '--cases-root', str(tmp_path), '--from-config', '--width', '12'])


@pytest.fixture(scope='module')
def tools_case(tmp_path_factory):
    case = tmp_path_factory.mktemp('tools_real')/'forest'
    case.mkdir()
    with Image.open(ROOT/'examples/rung-ngap-man-can-gio-viviu-14.jpg') as image:
        image.crop((438, 401, 711, 740)).save(case/'reference.png')
    # Database generation does not require any crop configuration or crop output.
    case_config(case)
    built = database.build_database(case)
    assert not (case/'crops').exists()
    generated = crop.export_crop(case, 'canopy', 20, 20, 233, 299)
    hashes = {p.relative_to(built).as_posix(): sha256(p) for p in built.rglob('*') if p.is_file()}
    result = locate.locate_crop(case, built.name, crop='canopy', evaluate=True)
    return case, built, generated, result, hashes


def test_database_layout_and_descriptor_partition(tools_case):
    case, built, _, result, _ = tools_case
    meta = read_json(built/'summary.json')
    assert meta['status'] == 'ready' and meta['count'] > 0
    assert meta['parameters']['tau_s'] == meta['parameters']['radius'] == 60
    assert meta['descriptor_config']['ring_edges_px'] == [0, 15, 30, 45, 60]
    assert meta['angular_sectors'] == 16 and meta['angular_sector_degrees'] == 22.5
    assert meta['cells'] == 64 and meta['descriptor_dimension'] == 128
    with np.load(built/'descriptors/reference_descriptors.npz') as arrays:
        assert arrays['S'].shape == (meta['count'], 128)
    assert (built/'descriptors/reference_candidates.csv').is_file()
    output = read_json(result/'summary.json')
    assert output['status'] == 'matched' and output['database_rebuilt'] is False
    assert output['evaluation']['status'] == 'evaluated'
    assert (result/'pipeline/figures/localization.png').is_file()


def test_lookup_reuses_database_and_does_not_require_ground_truth(tools_case, monkeypatch):
    case, built, _, _, hashes = tools_case
    def forbidden(*args, **kwargs):
        raise AssertionError('Lookup must not build a reference database')
    monkeypatch.setattr(database, 'run_pipeline', forbidden)
    # Query-only localization uses its own detectors, not the batch reference builder.
    monkeypatch.setattr(workspace, 'run_pipeline', forbidden)
    result = locate.locate_crop(case, built.name, crop='canopy')
    summary = read_json(result/'summary.json')
    assert summary['evaluation'] == dict(status='not_provided')
    assert summary['ground_truth_used_for_inference'] is False
    assert all(sha256(built/path) == value for path, value in hashes.items())


def test_external_query_changed_truth_leaves_prediction_identical(tools_case, monkeypatch):
    case, built, generated, first, _ = tools_case
    truth = read_json(generated/'ground_truth.json')
    changed = long_path(generated/'changed_truth.json')
    write_json(changed, dict(truth, x0=truth['x0']+1, center_x=truth['center_x']+1))
    original_read = locate.localization.read_json
    seen = []
    def checked_read(path):
        if Path(path) == changed:
            assert (case/'queries/external/output/run/pipeline/prediction.json').is_file()
            seen.append(True)
        return original_read(path)
    monkeypatch.setattr(locate.localization, 'read_json', checked_read)
    result = locate.locate_crop(case, built.name, query=generated/'query.png', ground_truth=changed)
    before, after = read_json(first/'summary.json'), read_json(result/'summary.json')
    assert seen
    assert before['prediction'] == after['prediction']
    assert before['evaluation'] != after['evaluation']
    with np.load(first/'pipeline/metrics/distances.npz') as a, np.load(result/'pipeline/metrics/distances.npz') as b:
        np.testing.assert_array_equal(a['distances'], b['distances'])


def test_tampered_reference_is_rejected_before_lookup_output(tools_case, tmp_path):
    _, built, _, _, _ = tools_case
    case = tmp_path/'different'
    case.mkdir()
    Image.new('RGB', (273, 339), 'white').save(case/'reference.png')
    case_config(case)
    import shutil
    shutil.copytree(built, case/'database/run')
    with pytest.raises(ValueError, match='differs from the database source'):
        locate.locate_crop(case, 'run', query=case/'reference.png')
    assert not (case/'queries').exists()


def test_empty_database_and_empty_query_keep_explicit_status(tmp_path):
    case = tmp_path/'empty'
    case.mkdir()
    Image.new('RGB', (24, 20), 'white').save(case/'reference.png')
    case_config(case)
    built = database.build_database(case)
    assert read_json(built/'summary.json')['status'] == 'no_reference_candidates'
    assert not (built/'descriptors').exists()
    crop.export_crop(case, 'tiny', 0, 0, 8, 8)
    result = locate.locate_crop(case, built.name, crop='tiny')
    summary = read_json(result/'summary.json')
    assert summary['status'] == 'no_reference_candidates'
    assert summary['prediction'] is None and summary['evaluation'] == dict(status='not_provided')
    assert (result/'pipeline/figures/localization.png').is_file()
