"""Coordinate adaptation, real input preservation, CC semantics and saved outputs."""
from copy import deepcopy
import csv
from importlib import import_module
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image
import pytest
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

filtering = import_module('experiments.hcmut_feature 4.src.reference_filter')
common = import_module('experiments.hcmut_feature 4.src.common')


def frame():
    return dict(size_wh=[1000, 800], gsd_m=.2, analysis_affine=[.2, 0, 681000, 0, -.2, 1192000],
                source_sha256='fixture')


def vertex(ident='v_a', u=10., v=20., residual=0., margin=1.):
    return dict(vertex_id=ident, analysis_global_u_px=str(u), analysis_global_v_px=str(v),
        easting_m=str(681000+.2*u), northing_m=str(1192000-.2*v), x_px='123.25', y_px='456.75',
        site_i='3', site_j='7', site_k='19', tie_residual=str(residual), active_fourth_margin=str(margin),
        status='retained', vertex_type='interior_order_three', valid_mask_member='True',
        outside_union='True', interior='True', source_sha256='fixture')


def adapt(rows):
    return filtering.adapt_vertices(rows, frame(), np.ones((800, 1000), bool))


def test_axes_and_id_order():
    rows = [vertex('v_b', 40.5, 30.5), vertex('v_a', 10.5, 20.5)]
    before = deepcopy(rows)
    records = adapt(rows)
    assert rows == before
    assert records == adapt(list(reversed(rows)))
    assert [r['index'] for r in records] == [0, 1]
    assert [r['vertex_id'] for r in records] == ['v_a', 'v_b']
    assert records[0]['x_m'] == 2.1 and records[0]['y_m'] == 155.9
    assert records[0]['active_region_ids'] == [3, 7, 19]
    assert all(all(actual[k] == original[k] for k in original) for actual, original in zip(records, reversed(rows)))


def test_mask_pixel_edge():
    mask = np.ones((800, 1000), bool)
    mask[20, 10] = False
    with pytest.raises(ValueError, match='valid domain'):
        filtering.adapt_vertices([vertex()], frame(), mask)
    # At integer v=20 M1 uses row 20, not row 19.
    mask[20, 10], mask[19, 10] = True, False
    assert len(filtering.adapt_vertices([vertex()], frame(), mask)) == 1


@pytest.mark.parametrize('field,value', [
    ('analysis_global_u_px', 'nan'), ('analysis_global_v_px', '800'), ('easting_m', '0'),
    ('site_k', '7'), ('tie_residual', '-1'), ('active_fourth_margin', 'nan'),
    ('source_sha256', 'changed'), ('status', 'rejected'), ('valid_mask_member', 'False'),
])
def test_bad_vertices(field, value):
    row = vertex()
    row[field] = value
    with pytest.raises(ValueError):
        adapt([row])


def test_duplicate_vertices():
    with pytest.raises(ValueError, match='Duplicate'):
        adapt([vertex(), vertex()])


def test_boundary_and_chain():
    records = adapt([vertex('v_a', 100), vertex('v_b', 180)])
    groups, assignments = filtering.filter_records(records, 80, .2)
    assert len(groups) == 2 and all(r['retained'] for r in assignments)
    records = adapt([vertex('v_a', 100), vertex('v_b', 160), vertex('v_c', 220)])
    before = deepcopy(records)
    groups, assignments = filtering.filter_records(records, 80, .2)
    assert records == before
    assert filtering.filter_records(list(reversed(records)), 80, .2) == (groups, assignments)
    assert len(groups) == 1 and groups[0]['representative_vertex_id'] == 'v_b'
    assert groups[0]['diameter_px'] == 120 and groups[0]['diameter_m'] == 24
    assert groups[0]['chained_beyond_threshold']
    assert [r['vertex_id'] for r in assignments if r['retained']] == ['v_b']
    summary = filtering.summarize(groups, assignments, 80, .2)
    assert summary['tau_s_m'] == 16 and summary['retained_count'] == 1


@pytest.mark.parametrize('residuals,margins,winner', [
    ([.1, .01], [1, 1], 'v_b'), ([0, 0], [1, 2], 'v_b'), ([0, 0], [1, 1], 'v_a'),
])
def test_medoid_ties(residuals, margins, winner):
    records = adapt([vertex('v_b', 110, residual=residuals[1], margin=margins[1]),
                     vertex('v_a', 100, residual=residuals[0], margin=margins[0])])
    groups, _ = filtering.filter_records(records, 80, .2)
    assert groups[0]['representative_vertex_id'] == winner


def test_empty_and_singleton():
    assert filtering.filter_records([], 80, .2) == ([], [])
    groups, rows = filtering.filter_records(adapt([vertex()]), 80, .2)
    assert len(groups) == len(rows) == 1 and rows[0]['retained']


def test_cache_and_fresh_run(tmp_path, monkeypatch):
    preserved = {k: os.environ.get(k) for k in ('TEMP', 'TMP', 'TMPDIR', 'PYTHONPATH')}
    for key in ('MPLCONFIGDIR', 'XDG_CACHE_HOME', 'NUMBA_CACHE_DIR', 'JOBLIB_TEMP_FOLDER',
                'CPL_TMPDIR', 'PYTHONDONTWRITEBYTECODE', 'GDAL_PAM_ENABLED', 'PROJ_NETWORK'):
        monkeypatch.setenv(key, os.environ.get(key, ''))
    filtering.configure_cache(tmp_path)
    assert preserved == {k: os.environ.get(k) for k in preserved}
    assert Path(os.environ['MPLCONFIGDIR']).is_relative_to(tmp_path)
    assert tmp_path.resolve().is_relative_to(common.PROJECT)
    monkeypatch.setattr(filtering, 'RUNS', tmp_path/'runs')
    a, b = filtering.new_run('test'), filtering.new_run('test')
    assert a != b and all((p/category).is_dir() for p in (a, b) for category in filtering.CATEGORIES)


def test_changed_input_and_unsafe_config(tmp_path):
    path = tmp_path/'input.txt'
    path.write_text('before', encoding='utf-8')
    hashes = {str(path): common.sha(path)}
    path.write_text('after', encoding='utf-8')
    with pytest.raises(ValueError, match='changed'):
        filtering.verify_hashes(hashes)
    cfg = common.read_json(filtering.CONFIG)
    cfg['source_run'] = '../../escape'
    config_path = tmp_path/'config.json'
    config_path.write_text(json.dumps(cfg), encoding='utf-8')
    with pytest.raises(ValueError, match='Unsafe'):
        filtering.load_inputs(config_path)


@pytest.fixture(scope='module')
def real_run():
    run = os.environ.get('HCMUT_REFERENCE_FILTER_RUN')
    if not run:
        pytest.skip('Use run_reference_filter.ps1 test --run <completed run> for artifact checks')
    folder = common.contained(run)
    manifest = common.read_json(folder/'metadata/manifest.json')
    assert manifest['complete']
    filtering.verify_hashes(manifest['input_sha256'])
    filtering.verify_hashes(manifest['source_sha256'])
    config_paths = [common.contained(path) for path in manifest['input_sha256']
                    if Path(path).suffix == '.json'
                    and common.read_json(path).get('schema') == 'hcmut_reference_candidate_filter_v1']
    assert len(config_paths) == 1, 'Exactly one frozen filter configuration is required'
    cfg, source_frame, rgb, valid, records, hashes = filtering.load_inputs(config_paths[0])
    assert manifest['source_run'] == cfg['source_run']
    assert cfg == common.read_json(folder/'metadata/config_snapshot.json')['config']
    filtering.verify_hashes(hashes)
    for name, digest in manifest['artifacts'].items():
        path = (folder/name).resolve()
        assert path.is_relative_to(folder) and common.sha(path) == digest
    with (folder/'candidates/assignments.csv').open(newline='', encoding='utf-8') as stream:
        assignments = list(csv.DictReader(stream))
    return folder, cfg, source_frame, records, assignments


def test_real_partition(real_run):
    folder, cfg, source_frame, records, assignments = real_run
    assert len(records) == len(assignments) == 4408
    source = {r['vertex_id']: r for r in records}
    assert {r['vertex_id'] for r in assignments} == set(source)
    for row in assignments:
        assert all(row[k] == value for k, value in source[row['vertex_id']].items() if isinstance(value, str))
    groups = common.read_json(folder/'candidates/clusters.json')
    with (folder/'candidates/retained_vertices.csv').open(newline='', encoding='utf-8') as stream:
        retained = list(csv.DictReader(stream))
    assert len(retained) == len(groups) == sum(r['retained'] == 'True' for r in assignments)
    assert retained == [r for r in assignments if r['retained'] == 'True']
    # Independently derive graph components with a spatial tree (strict radius).
    xy = np.array([[r['x_m'], r['y_m']] for r in records])/source_frame['gsd_m']
    pairs = cKDTree(xy).query_pairs(cfg['tau_s_px'], output_type='ndarray')
    pairs = pairs[np.linalg.norm(xy[pairs[:, 0]]-xy[pairs[:, 1]], axis=1) < cfg['tau_s_px']]
    graph = coo_matrix((np.ones(len(pairs), bool), (pairs[:, 0], pairs[:, 1])), shape=(len(xy), len(xy)))
    count, labels = connected_components(graph, directed=False)
    assert count == len(groups)
    actual = {frozenset(g['member_vertex_ids']) for g in groups}
    expected = {frozenset(records[i]['vertex_id'] for i in np.flatnonzero(labels == label)) for label in range(count)}
    assert actual == expected
    for group in groups:
        members = group['member_indices']
        rep = group['representative_index']
        # Scalar accumulation independently verifies the chosen medoid, without
        # allocating another complete NxN distance array.
        totals = [float(np.hypot(*(xy[members]-xy[i]).T).sum()) for i in members]
        assert totals[members.index(rep)] <= min(totals)+1e-8
        assert group['representative_vertex_id'] == records[rep]['vertex_id']


def test_real_summary_and_figures(real_run):
    folder, cfg, source_frame, records, rows = real_run
    summary = common.read_json(folder/'metrics/summary.json')
    assert summary['input_count'] == len(records)
    assert summary['retained_count'] == sum(r['retained'] == 'True' for r in rows)
    assert summary['input_count'] == summary['retained_count']+summary['removed_count']
    assert summary['tau_s_px'] == cfg['tau_s_px']
    assert summary['tau_s_m'] == cfg['tau_s_px']*source_frame['gsd_m']
    assert summary['inputs_unchanged'] and summary['selection_verified'] and summary['csv_roundtrip_verified']
    assert not any(summary[k] for k in ('gvd_recomputed', 'descriptors_computed', 'queries_processed', 'ground_truth_read'))
    for name in ('before_after.png', 'largest_component.png'):
        with Image.open(folder/'figures'/name) as image:
            image.verify()
