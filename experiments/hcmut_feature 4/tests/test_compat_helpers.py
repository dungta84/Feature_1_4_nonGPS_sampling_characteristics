"""The current query pipeline remains independent of the retired gallery experiment."""
from importlib import import_module
import json

import pytest

base = 'experiments.hcmut_feature 4.src.'
common = import_module(base+'common')
io = import_module(base+'m2_io')
query = import_module(base+'m2_query')
preprocessing = import_module(base+'compat.preprocessing')


@pytest.mark.parametrize('name', ['preprocessing.py', 'georeference.py'])
def test_preserved_helpers_match_recorded_source_bytes(name):
    recorded = common.read_json(common.PROJECT/'src/compat/provenance.json')[name]
    assert common.sha(common.PROJECT/'src/compat'/name) == recorded['sha256']


def test_query_imports_preserved_preprocessing_directly():
    assert query.QueryFrame is preprocessing.QueryFrame
    assert query.prepare_rgb is preprocessing.prepare_rgb


@pytest.fixture
def missing_source(tmp_path, monkeypatch):
    project = tmp_path/'current'
    archived = project/'src/compat/preprocessing.py'
    archived.parent.mkdir(parents=True)
    archived.write_text('preserved preprocessing\n', encoding='utf-8')
    (archived.parent/'provenance.json').write_text(json.dumps({
        'preprocessing.py': {'sha256': common.sha(archived)},
    }), encoding='utf-8')
    monkeypatch.setattr(io, 'REPOSITORY', tmp_path)
    monkeypatch.setattr(io, 'PROJECT', project)
    return archived


def test_historical_source_path_resolves_to_verified_copy(missing_source):
    assert io.source_file('experiments/hcmut_v2_feature4/preprocessing.py') == missing_source


def test_changed_preserved_source_is_rejected(missing_source):
    missing_source.write_text('changed preprocessing\n', encoding='utf-8')
    with pytest.raises(ValueError, match='Archived preprocessing source changed'):
        io.source_file('experiments/hcmut_v2_feature4/preprocessing.py')


def test_source_hashes_retain_historical_preprocessing_identity():
    recorded = common.read_json(common.PROJECT/'src/compat/provenance.json')['preprocessing.py']
    assert io.source_hashes()[recorded['original_path']] == recorded['sha256']
