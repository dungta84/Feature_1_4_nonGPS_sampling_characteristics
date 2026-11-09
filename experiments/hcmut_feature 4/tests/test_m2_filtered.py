"""Scientific contracts for m2_filtered: ledger completeness, NPZ containment, checksum guards."""
from importlib import import_module
import csv
import json
import os
from pathlib import Path

import numpy as np
import pytest

base = 'experiments.hcmut_feature 4.src.'
io = import_module(base + 'm2_io')
common = import_module(base + 'common')


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_json(path, obj):
    Path(path).write_text(json.dumps(obj), encoding='utf-8')


def _make_filter_run(tmp_path, *, complete=True, gt_flag=False, artifact_sha='correct'):
    """Build a minimal filter-run directory tree in tmp_path."""
    meta = tmp_path / 'metadata'
    meta.mkdir()
    cands = tmp_path / 'candidates'
    cands.mkdir()
    retained = cands / 'retained_vertices.csv'
    retained.write_text('vertex_id\nv_001\n', encoding='utf-8')
    real_sha = common.sha(retained)
    used_sha = real_sha if artifact_sha == 'correct' else 'badhash000'
    manifest = {
        'complete': complete,
        'query_ground_truth_read': gt_flag,
        'source_run': io.config()['m1_run_id'],
        'artifacts': {'candidates/retained_vertices.csv': used_sha},
    }
    _write_json(meta / 'manifest.json', manifest)
    return tmp_path


# ---------------------------------------------------------------------------
# Unit tests: filtered_m1_inputs() checksum validation
# These raise before reaching m1_inputs(), so no real M1 data is needed.
# contained() is monkeypatched so tmp_path outside PROJECT is accepted.
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=False)
def bypass_contained(monkeypatch):
    monkeypatch.setattr(io, 'contained', lambda p: Path(p).resolve())


def test_filtered_m1_inputs_rejects_incomplete_manifest(tmp_path, bypass_contained):
    run = _make_filter_run(tmp_path, complete=False)
    with pytest.raises(ValueError, match='not complete'):
        io.filtered_m1_inputs(io.config(), run)


def test_filtered_m1_inputs_rejects_gt_flag(tmp_path, bypass_contained):
    run = _make_filter_run(tmp_path, gt_flag=True)
    with pytest.raises(ValueError, match='forbidden'):
        io.filtered_m1_inputs(io.config(), run)


def test_filtered_m1_inputs_rejects_changed_artifact(tmp_path, bypass_contained):
    run = _make_filter_run(tmp_path, artifact_sha='badhash')
    with pytest.raises(ValueError, match='artifact'):
        io.filtered_m1_inputs(io.config(), run)


# ---------------------------------------------------------------------------
# Integration tests: structural contracts on a real filtered M2 DB run.
# Skipped unless HCMUT_M2_FILTERED_RUN env var points to a completed run.
# ---------------------------------------------------------------------------

@pytest.fixture(scope='module')
def real_filtered_db():
    run = os.environ.get('HCMUT_M2_FILTERED_RUN')
    if not run:
        pytest.skip('Set HCMUT_M2_FILTERED_RUN=<m2_reference_db filtered run path> to run artifact checks')
    folder = common.contained(Path(run))
    return folder


def test_ledger_has_full_m1_count(real_filtered_db):
    ledger = io.rows(real_filtered_db / 'reference_candidates.csv')
    assert len(ledger) == 4408, f'Expected 4408 ledger rows; got {len(ledger)}'


def test_ledger_vertex_ids_match_m1(real_filtered_db):
    cfg = io.config()
    upstream = io.m1_inputs(cfg)
    m1_ids = {r['vertex_id'] for r in io.rows(upstream['vertices'])}
    ledger_ids = {r['vertex_id'] for r in io.rows(real_filtered_db / 'reference_candidates.csv')}
    assert ledger_ids == m1_ids


def test_npz_ids_subset_of_m1(real_filtered_db):
    cfg = io.config()
    upstream = io.m1_inputs(cfg)
    m1_ids = {r['vertex_id'] for r in io.rows(upstream['vertices'])}
    with np.load(real_filtered_db / 'reference_descriptors.npz', allow_pickle=False) as data:
        npz_ids = set(data['vertex_ids'].tolist())
    assert npz_ids <= m1_ids
    assert len(npz_ids) < len(m1_ids), 'Filtered DB should have fewer descriptors than total M1 candidates'


def test_ledger_excluded_have_reason(real_filtered_db):
    ledger = io.rows(real_filtered_db / 'reference_candidates.csv')
    for row in ledger:
        if row['descriptor_status'] == 'excluded':
            assert row['descriptor_reason'], f'Excluded row {row["vertex_id"]} has no reason'


def test_npz_order_matches_included_ledger(real_filtered_db):
    ledger = io.rows(real_filtered_db / 'reference_candidates.csv')
    included_ids = [r['vertex_id'] for r in ledger if r['descriptor_status'] == 'included']
    with np.load(real_filtered_db / 'reference_descriptors.npz', allow_pickle=False) as data:
        npz_ids = data['vertex_ids'].tolist()
    assert included_ids == npz_ids


def test_s_block_is_concat_of_geometry_and_appearance(real_filtered_db):
    with np.load(real_filtered_db / 'reference_descriptors.npz', allow_pickle=False) as data:
        W_geom = data['W_geom']
        W_app = data['W_app']
        S = data['S']
    np.testing.assert_array_equal(S, np.c_[W_geom, W_app])


def test_manifest_complete_and_artifacts_intact(real_filtered_db):
    manifest = common.read_json(real_filtered_db / 'manifest.json')
    assert manifest.get('complete') is True
    for name, digest in manifest['artifacts'].items():
        path = (real_filtered_db / name).resolve()
        assert path.is_relative_to(real_filtered_db)
        assert common.sha(path) == digest, f'Artifact changed: {name}'


def test_summary_has_spatial_filter_fields(real_filtered_db):
    summary = common.read_json(real_filtered_db / 'summary.json')
    assert 'tau_s_px' in summary
    assert 'filter_run' in summary
    assert summary['spatial_filter_retained'] > 0
    assert summary['spatial_filter_retained'] < summary['m1_vertex_count']
    assert summary['m1_vertex_count'] == 4408


def test_descriptor_schema_selection_applied(real_filtered_db):
    schema = common.read_json(real_filtered_db / 'descriptor_schema.json')
    assert schema.get('selection_tau_s_applied') is True
    assert 'tau_s_px' in schema
    assert 'retained_count' in schema
