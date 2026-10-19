from copy import deepcopy
from importlib import import_module
import json
from pathlib import Path

import numpy as np
import pytest

priority_order = import_module('experiments.algo_1.05_candidates.code.spatial_nms').priority_order
spatial_nms = import_module('experiments.algo_1.05_candidates.code.spatial_nms').spatial_nms
DEFAULT_CONFIG = import_module('experiments.algo_1.05_candidates.code.run_spatial_nms').DEFAULT_CONFIG
ROOT = import_module('experiments.algo_1.05_candidates.code.run_spatial_nms').ROOT
load_inputs = import_module('experiments.algo_1.05_candidates.code.run_spatial_nms').load_inputs
snapshot = import_module('experiments.algo_1.05_candidates.code.run_spatial_nms').snapshot
spatial_metrics = import_module('experiments.algo_1.05_candidates.code.run_spatial_nms').spatial_metrics
validate_nms = import_module('experiments.algo_1.05_candidates.code.run_spatial_nms').validate_nms
cluster_candidates = import_module('experiments.algo_1.05_candidates.code.filter_candidates').cluster_candidates


def point(index, x, y=0, residual=0, margin=1):
    return dict(index=index, x_m=x, y_m=y, tie_residual_m=residual,
                fourth_site_margin_m=margin, active_region_ids=[1, 2, 3], valid=True)


def test_exact_threshold_retained_and_units():
    records = [point(1, 0), point(2, 6)]
    kept, assignments = spatial_nms(records, 60, .1)
    assert [r['index'] for r in kept] == [1, 2]
    assert all(r['suppressed_by_index'] is None for r in assignments)
    kept, assignments = spatial_nms([point(1, 0), point(2, 5.9)], 60, .1)
    assert len(kept) == 1
    assert assignments[1]['suppression_distance_px'] == pytest.approx(59)


def test_chain_keeps_endpoints_unlike_connected_component():
    records = [point(1, 0, margin=3), point(2, 50, margin=1), point(3, 100, margin=2)]
    kept, assignments = spatial_nms(records, 60, 1)
    assert [r['index'] for r in kept] == [1, 3]
    assert assignments[1]['suppressed_by_index'] == 1
    assert assignments[1]['suppression_distance_px'] == 50
    clusters, cc_rows = cluster_candidates(records, 60, 1)
    assert len(clusters) == 1
    assert [r['index'] for r in cc_rows if r['retained']] == [2]


def test_priority_residual_then_margin_then_index():
    records = [point(8, 0, residual=.5, margin=100), point(9, 0, residual=.1, margin=1),
               point(7, 0, residual=.1, margin=2), point(3, 0, residual=.1, margin=2)]
    assert [r['index'] for r in priority_order(records)] == [3, 7, 9, 8]


def test_anchored_effective_ties_do_not_chain():
    # .125 is exactly representable. A~B and B~C must not merge all three.
    records = [point(1, 0, residual=0, margin=1), point(2, 0, residual=.125, margin=2),
               point(3, 0, residual=.25, margin=100)]
    assert [r['index'] for r in priority_order(records, .125)] == [2, 1, 3]
    # Pixel tie tolerance must also be converted into metres.
    records = [point(1, 0, residual=0, margin=1), point(2, 0, residual=.01, margin=2)]
    assert spatial_nms(records, 60, .1, .2)[0][0]['index'] == 2
    assert spatial_nms(records, 60, .1, .01)[0][0]['index'] == 1


def test_empty_singleton_and_coincident_points():
    assert spatial_nms([], 60, .1) == ([], [])
    record = point(99, 1, 2)
    kept, assignments = spatial_nms([record], 60, .1)
    assert kept == [record] and kept[0] is record and assignments[0]['retained']
    kept, assignments = spatial_nms([point(8, 2, 3), point(1, 2, 3)], 60, .1)
    assert [r['index'] for r in kept] == [1]
    assert assignments[1]['suppressed_by_index'] == 1
    assert assignments[1]['suppression_distance_px'] == 0


def test_deterministic_input_order_and_coordinate_preservation():
    rng = np.random.default_rng(816)
    records = [point(i, *xy, residual=(i%3)*1e-8, margin=i%5+1)
               for i, xy in enumerate(rng.uniform(0, 30, (55, 2)))]
    before = deepcopy(records)
    expected = spatial_nms(records, 60, .1, 1e-6)
    for _ in range(5):
        shuffled = [records[i] for i in rng.permutation(len(records))]
        assert spatial_nms(shuffled, 60, .1, 1e-6) == expected
    assert records == before
    validate_nms(records, *expected, 60, .1)
    for r in expected[0]:
        assert r is records[r['index']]
    assert {r['index'] for r in expected[1]} == {r['index'] for r in records}


def test_first_retained_suppressor_owns_candidate():
    records = [point(1, 0, margin=3), point(2, 100, margin=2), point(3, 50, margin=1)]
    kept, assignments = spatial_nms(records, 60, 1)
    assert [r['index'] for r in kept] == [1, 2]
    assert assignments[2]['suppressed_by_index'] == 1
    validate_nms(records, kept, assignments, 60, 1)


@pytest.mark.parametrize('threshold,gsd,tol', [(0, 1, 0), (-1, 1, 0), (np.inf, 1, 0),
    (60, 0, 0), (60, np.nan, 0), (60, 1, -1), (60, 1, np.nan)])
def test_invalid_parameters(threshold, gsd, tol):
    with pytest.raises(ValueError):
        spatial_nms([], threshold, gsd, tol)


@pytest.mark.parametrize('changes', [dict(x_m=np.nan), dict(y_m=np.inf), dict(index=1.5),
    dict(index=True), dict(tie_residual_m=-1), dict(tie_residual_m=np.inf),
    dict(fourth_site_margin_m=np.nan), dict(fourth_site_margin_m=-1), dict(valid=False)])
def test_invalid_records(changes):
    record = dict(point(1, 0), **changes)
    with pytest.raises(ValueError):
        spatial_nms([record], 60, .1)


def test_duplicate_indices_and_nonfinite_tie_tolerance():
    with pytest.raises(ValueError, match='unique'):
        spatial_nms([point(1, 0), point(1, 10)], 60, .1)
    with pytest.raises(ValueError):
        priority_order([], np.inf)


def test_positive_infinite_margin_supported_for_three_site_geometry():
    assert priority_order([point(1, 0, margin=1), point(2, 0, margin=np.inf)])[0]['index'] == 2


def test_distance_work_vectors_are_one_dimensional(monkeypatch):
    original_hypot = np.hypot
    calls = []
    def checked_hypot(x, y):
        assert np.ndim(x) == np.ndim(y) == 1
        calls.append(len(x))
        return original_hypot(x, y)
    monkeypatch.setattr(np, 'hypot', checked_hypot)
    spatial_nms([point(i, i*70) for i in range(20)], 60, 1)
    assert calls and max(calls) < 20


def test_spatial_metrics_have_defined_empty_singleton_behavior():
    metrics, cells = spatial_metrics([], [], .1, (100, 100), [4, 4])
    assert metrics['min_pairwise_distance_px'] is None and cells == []
    metrics, cells = spatial_metrics([point(1, 1)], [point(1, 1)], .1, (100, 100), [4, 4])
    assert metrics['mean_nearest_neighbor_distance_px'] is None
    assert metrics['raw_to_retained_max_px'] == 0 and cells == [(0, 0)]


def test_real_source_and_historical_cc_outputs_unchanged():
    cfg = json.loads(DEFAULT_CONFIG.read_text())
    if not (ROOT / cfg['source_run']).is_dir() or not (ROOT / cfg['baseline_run']).is_dir():
        pytest.skip('Local ignored historical inputs are unavailable')
    rgb, raw, checked, valid, gsd, geoms, extent, hashes, protected = load_inputs(cfg, DEFAULT_CONFIG)
    original = deepcopy(valid)
    assert len(raw) == len(valid) == 173
    for threshold in cfg['thresholds_px']:
        kept, assignments = spatial_nms(valid, threshold, gsd, cfg['residual_tie_tolerance_px'])
        validate_nms(valid, kept, assignments, threshold, gsd)
        _, cc = cluster_candidates(valid, threshold, gsd)
        historical = json.loads((ROOT / cfg['baseline_run'] / f'metrics/tau_{threshold}px.json').read_text())
        assert cc == historical['candidates']
    assert valid == original
    assert snapshot(protected) == hashes
