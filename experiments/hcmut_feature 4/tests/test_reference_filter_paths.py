"""Renamed outputs preserve historical paths and filtered-database input checks."""
from importlib import import_module
import json
from pathlib import Path

import pytest

paths = import_module('experiments.hcmut_feature 4.src.reference_filter_paths')
io = import_module('experiments.hcmut_feature 4.src.m2_io')
common = import_module('experiments.hcmut_feature 4.src.common')


@pytest.fixture
def output_root(tmp_path, monkeypatch):
    root = tmp_path/'reference_candidate_filter'
    root.mkdir()
    monkeypatch.setattr(paths, 'RUNS', root)
    return root


@pytest.mark.parametrize('old,new', common.read_json(paths.NAMES).items())
def test_old_run_and_descendant_resolve_to_renamed_output(output_root, old, new):
    target = output_root/new/'metrics/summary.json'
    target.parent.mkdir(parents=True)
    target.write_text('{}', encoding='utf-8')
    assert paths.resolve_filter_path(output_root/old) == output_root/new
    assert paths.resolve_filter_path(output_root/old/'metrics/summary.json') == target
    assert paths.resolve_filter_path(target) == target


def test_relative_path_uses_current_directory(output_root, monkeypatch):
    monkeypatch.chdir(output_root.parent)
    assert paths.resolve_filter_path(Path(output_root.name)/'run_83904dc4a9') == output_root/'tau_020px'


def test_unrelated_root_and_unlisted_run_are_unchanged(output_root):
    unrelated = output_root.parent/'other'/'run_83904dc4a9'
    assert paths.resolve_filter_path(unrelated) == unrelated
    assert paths.resolve_filter_path(output_root/'run_new') == output_root/'run_new'
    assert paths.resolve_filter_path(output_root) == output_root


def test_existing_legacy_file_is_not_replaced(output_root):
    original = output_root/'run_83904dc4a9'/'metrics/summary.json'
    original.parent.mkdir(parents=True)
    original.write_text('{}', encoding='utf-8')
    assert paths.resolve_filter_path(original) == original


def test_mapping_cannot_escape_output_root(output_root, tmp_path, monkeypatch):
    config = tmp_path/'names.json'
    config.write_text(json.dumps({'run_old': '../../outside'}), encoding='utf-8')
    monkeypatch.setattr(paths, 'NAMES', config)
    with pytest.raises(ValueError, match='escapes'):
        paths.resolve_filter_path(output_root/'run_old')


def test_filtered_database_accepts_old_path_and_keeps_checksum_guard(output_root, monkeypatch):
    run = output_root/'tau_020px'
    retained = run/'candidates/retained_vertices.csv'
    retained.parent.mkdir(parents=True)
    retained.write_text('vertex_id\nv_001\n', encoding='utf-8')
    manifest = run/'metadata/manifest.json'
    manifest.parent.mkdir()
    manifest.write_text(json.dumps({
        'complete': True, 'query_ground_truth_read': False, 'source_run': 'full_fixture',
        'artifacts': {'candidates/retained_vertices.csv': common.sha(retained)},
    }), encoding='utf-8')
    monkeypatch.setattr(io, 'contained', lambda path: Path(path).resolve())
    monkeypatch.setattr(io, 'm1_inputs', lambda cfg: {'frame': 'fixture'})
    result = io.filtered_m1_inputs({'m1_run_id': 'full_fixture'}, output_root/'run_83904dc4a9')
    assert result['filter_run'] == run
    assert result['filtered_vertices'] == retained
    retained.write_text('vertex_id\nchanged\n', encoding='utf-8')
    with pytest.raises(ValueError, match='artifact changed'):
        io.filtered_m1_inputs({'m1_run_id': 'full_fixture'}, output_root/'run_83904dc4a9')
