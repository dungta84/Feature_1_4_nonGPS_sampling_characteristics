"""Regression coverage for archived legacy discovery and safe relocation planning."""
import pytest

from experiments.algorithm_1.testing.code.index_results import output_folders
from experiments.algorithm_1.testing.code import organize_approved_flow as organization


def test_index_discovers_primary_legacy_and_nested_trials_without_duplicates(tmp_path):
    expected = ['run_main_approved_flow', 'trials/output_real',
                'trials/fixed_heading_single_2026_10_04',
                'trials/crop_rotate_scale/run_20261001', 'trials/segmentation_comparison']
    for name in expected:
        folder = tmp_path/name
        folder.mkdir(parents=True)
        (folder/'summary.json').write_text('{}')
    found = list(output_folders(tmp_path))
    assert {p.relative_to(tmp_path).as_posix() for p in found} == set(expected)
    assert len(found) == len(set(found))


def test_empty_runs_directory_is_not_a_fake_result(tmp_path):
    (tmp_path/'trials').mkdir()
    assert list(output_folders(tmp_path)) == []
    assert list(output_folders(tmp_path/'missing')) == []


def test_relocation_checks_resolved_containment(tmp_path, monkeypatch):
    testing = tmp_path/'testing'
    testing.mkdir()
    monkeypatch.setattr(organization, 'TESTING', testing)
    assert organization.safe(testing/'phase_05_candidates/runs/trials/new').is_relative_to(testing)
    for unsafe in (tmp_path/'elsewhere', testing, testing/'../outside'):
        with pytest.raises(ValueError, match='escapes testing'):
            organization.safe(unsafe)


def test_planning_does_not_move_sources_or_nested_archives(tmp_path, monkeypatch):
    testing = tmp_path/'testing'
    runs = testing/'phase_08_localization/results'
    source = runs/'output_real'
    source.mkdir(parents=True)
    (source/'result.json').write_text('original')
    (runs/'trials/already_archived').mkdir(parents=True)
    monkeypatch.setattr(organization, 'TESTING', testing)
    assert organization.archive_moves() == [(source, runs/'trials/output_real')]
    assert (source/'result.json').read_text() == 'original'
    assert not (runs/'trials/output_real').exists()


def test_archive_collision_never_merges_or_overwrites(tmp_path, monkeypatch):
    testing = tmp_path/'testing'
    runs = testing/'phase_05_candidates/runs'
    (runs/'run_old').mkdir(parents=True)
    (runs/'trials/run_old').mkdir(parents=True)
    monkeypatch.setattr(organization, 'TESTING', testing)
    with pytest.raises(FileExistsError):
        organization.archive_moves()


def test_existing_approved_output_refuses_second_organization(tmp_path, monkeypatch):
    testing = tmp_path/'testing'
    (testing/'phase_06_descriptor/runs/run_existing_approved_flow').mkdir(parents=True)
    monkeypatch.setattr(organization, 'TESTING', testing)
    with pytest.raises(ValueError, match='already exist'):
        organization.archive_moves()
