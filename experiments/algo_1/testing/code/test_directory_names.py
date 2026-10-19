"""Directory migrations keep saved bytes readable and new runs timestamp free."""
import ast
from importlib import import_module
from pathlib import Path

import pytest

from experiments.algo_1 import common


def test_new_run_names_preserve_existing_results(tmp_path):
    first = common.new_run_path(tmp_path, 'run_candidates')
    assert first.relative_to(tmp_path).as_posix() == 'run_candidates'
    first.mkdir()
    (first/'result.json').write_text('saved')
    second = common.new_run_path(tmp_path, 'run_candidates')
    assert second.name == 'run_candidates_2'
    second.mkdir()
    assert common.new_run_path(tmp_path, 'run_candidates').name == 'run_candidates_3'
    assert (first/'result.json').read_text() == 'saved'


@pytest.mark.parametrize('name', ['', '.', '..', '../outside', 'nested/run'])
def test_run_name_cannot_escape_parent(tmp_path, name):
    with pytest.raises(ValueError):
        common.new_run_path(tmp_path, name)


def test_old_checkout_timestamp_and_phase_paths_resolve_without_editing_bytes(tmp_path, monkeypatch):
    monkeypatch.setattr(common, 'ROOT', tmp_path)
    target = tmp_path/'experiments/algo_1/testing/05_candidates/runs/trials/run_candidates/result.json'
    target.parent.mkdir(parents=True)
    target.write_text('{"source": "original historical path"}')
    old = tmp_path/'old-checkout/experiments/algorithm_1/testing/phase_05_candidates/runs/trials/run_20261019_123456_123456_candidates/result.json'
    assert common.long_path(old).read_bytes() == target.read_bytes()
    assert common.read_json(old) == {'source': 'original historical path'}


@pytest.mark.parametrize('module', [
    '01_input.code.generate_query', '04_gvd.code.geometry',
    '05_candidates.code.run_hull_distance_candidates',
    '06_descriptor.code.run_integral_descriptor',
    '07_matching.code.reference_database', '08_localization.code.run_algorithm_1',
])
def test_numbered_module_imports(module):
    imported = import_module('experiments.algo_1.'+module)
    assert Path(imported.__file__).is_relative_to(common.ROOT/'experiments/algo_1')


def test_no_timestamp_generators_in_algorithm_sources():
    for path in (common.ROOT/'experiments/algo_1').rglob('*.py'):
        if {'runs', 'results'} & set(path.parts):
            continue
        tree = ast.parse(path.read_text(encoding='utf-8-sig'))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert node.module != 'datetime', path
                assert not (node.module or '').startswith('experiments.algorithm_1'), path


def test_historical_alias_beats_unrelated_shortened_run(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(common, 'ROOT', tmp_path)
    testing = tmp_path/'experiments/algo_1/testing'
    source = 'experiments/algorithm_1/testing/phase_07_matching/runs/trials/run_20261019_123456_123456'
    target = 'experiments/algo_1/testing/07_matching/runs/run_'
    primary = tmp_path/target/'value.txt'
    primary.parent.mkdir(parents=True)
    primary.write_text('primary')
    unrelated = testing/'07_matching/runs/trials/run_/value.txt'
    unrelated.parent.mkdir(parents=True)
    unrelated.write_text('unrelated')
    (testing/'CURRENT_OUTPUTS.json').write_text(json.dumps({'outputs': [{'source': source, 'target': target}]}))
    old_checkout = tmp_path/'old-checkout'/source/'value.txt'
    assert common.long_path(old_checkout).read_text() == 'primary'
    assert common.long_path(unrelated).read_text() == 'unrelated'
