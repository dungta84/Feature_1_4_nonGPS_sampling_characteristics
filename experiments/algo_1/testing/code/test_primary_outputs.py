"""Primary outputs retain bytes and frozen source-path provenance after promotion."""
from importlib import import_module
import hashlib
from pathlib import Path
import json
import pytest

from experiments.algo_1 import common
load_database = import_module('experiments.algo_1.07_matching.code.reference_database').load_database
OUTPUT_ROOT = import_module('experiments.algo_1.08_localization.code.run_algorithm_1').OUTPUT_ROOT


def test_current_primary_output_files_and_legacy_aliases_are_byte_identical():
    testing = common.ROOT/'experiments/algo_1/testing'
    locations = common.read_json(testing/'CURRENT_OUTPUTS.json')
    relocation = common.read_json(common.ROOT/locations['relocation_manifest'])
    assert relocation['all_hashes_verified']
    assert len(locations['outputs']) == 3
    for output in locations['outputs']:
        assert not (common.ROOT/output['source']).exists()
        assert common.long_path(common.ROOT/output['target']).is_dir()
        assert '/runs/trials/' not in output['target']
    for record in relocation['files']:
        assert common.sha256(common.ROOT/record['target']) == record['sha256']
        assert common.sha256(common.ROOT/record['source']) == record['sha256']
    database = next(row for row in locations['outputs'] if row['id'] == 'phase07_reference_tau60')
    arrays, meta = load_database(common.ROOT/database['source']/'tau_60_R60/database')
    assert arrays['S'].shape == (41, 128) and meta['georeferenced'] is False
    assert OUTPUT_ROOT.name == 'runs'


def fake_locations(tmp_path, monkeypatch, source, target):
    monkeypatch.setattr(common, 'ROOT', tmp_path)
    testing = tmp_path/'experiments/algo_1/testing'
    testing.mkdir(parents=True)
    (testing/'CURRENT_OUTPUTS.json').write_text(json.dumps(dict(outputs=[dict(source=source, target=target)])))
    return testing


def test_missing_legacy_paths_resolve_once_and_existing_input_paths_win(tmp_path, monkeypatch):
    source = 'experiments/algo_1/testing/08_localization/runs/trials/old'
    target = 'experiments/algo_1/testing/08_localization/runs/old'
    fake_locations(tmp_path, monkeypatch, source, target)
    destination = tmp_path/target/'input/file.json'
    destination.parent.mkdir(parents=True)
    destination.write_text('original')
    old = tmp_path/source/'input/file.json'
    assert common.long_path(old).read_text() == 'original'
    assert common.sha256(old) == hashlib.sha256(b'original').hexdigest()
    old.parent.mkdir(parents=True)
    old.write_text('existing')
    assert common.long_path(old).read_text() == 'existing'
    # A missing target stays a missing target; aliases never recurse in a cycle.
    missing = Path(str(common.long_path(tmp_path/source/'missing')).removeprefix('\\\\?\\'))
    assert missing == tmp_path/target/'missing' and not missing.exists()


@pytest.mark.parametrize('source,target', [
    ('outside', 'experiments/algo_1/testing/08_localization/runs/a'),
    ('experiments/algo_1/testing/08_localization/runs/a', 'outside'),
    ('experiments/algo_1/testing', 'experiments/algo_1/testing/08_localization/runs/a'),
])
def test_relocation_aliases_cannot_escape_testing(tmp_path, monkeypatch, source, target):
    fake_locations(tmp_path, monkeypatch, source, target)
    with pytest.raises(ValueError, match='escapes testing'):
        common.long_path(tmp_path/source/'missing')
