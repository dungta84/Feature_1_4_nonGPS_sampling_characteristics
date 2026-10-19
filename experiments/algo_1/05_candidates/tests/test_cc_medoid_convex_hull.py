from copy import deepcopy
from importlib import import_module
import json

import pytest

cluster_candidates = import_module('experiments.algo_1.05_candidates.code.filter_candidates').cluster_candidates
DEFAULT_CONFIG = import_module('experiments.algo_1.05_candidates.code.run_cc_medoid_convex_hull').DEFAULT_CONFIG
ROOT = import_module('experiments.algo_1.05_candidates.code.run_cc_medoid_convex_hull').ROOT
load_inputs = import_module('experiments.algo_1.05_candidates.code.run_cc_medoid_convex_hull').load_inputs
validate_selection = import_module('experiments.algo_1.05_candidates.code.run_cc_medoid_convex_hull').validate_selection
snapshot = import_module('experiments.algo_1.05_candidates.code.run_hull_distance_candidates').snapshot


def point(i,x,residual=0,margin=1):
    return dict(index=i,x_m=x,y_m=0,active_region_ids=[1,2,3],
                tie_residual_m=residual,fourth_site_margin_m=margin)


def test_strict_threshold_chain_and_original_medoid():
    rows = [point(1,0),point(2,50),point(3,100)]
    clusters,assignments = cluster_candidates(rows,60,1)
    kept = validate_selection(rows,clusters,assignments,60,1)
    assert [r['index'] for r in kept] == [2]
    assert clusters[0]['diameter_px'] == 100
    rows = [point(1,0),point(2,6)]
    clusters,assignments = cluster_candidates(rows,60,.1)
    assert len(validate_selection(rows,clusters,assignments,60,.1)) == 2


def test_score_ties_use_existing_residual_margin_index_rules():
    for a,b,winner in [(point(1,0,.2),point(2,1,.1),2),
                       (point(1,0,margin=1),point(2,1,margin=2),2),
                       (point(9,0),point(3,1),3)]:
        clusters,assignments = cluster_candidates([a,b],20,1)
        assert validate_selection([a,b],clusters,assignments,20,1)[0]['index'] == winner


def test_export_validator_rejects_coordinate_changes_and_missing_ids():
    records = [point(1,0),point(2,10)]
    clusters,assignments = cluster_candidates(records,20,1)
    changed = deepcopy(assignments)
    changed[0]['x_m'] += .1
    with pytest.raises(AssertionError,match='coordinates'):
        validate_selection(records,clusters,changed,20,1)
    with pytest.raises(AssertionError,match='missing'):
        validate_selection(records,clusters,assignments[:-1],20,1)


def test_empty_singleton_and_nonmedoid_rejection():
    assert validate_selection([],[],[],60,.1) == []
    records = [point(7,5)]
    clusters,assignments = cluster_candidates(records,60,.1)
    assert validate_selection(records,clusters,assignments,60,.1)[0]['index'] == 7
    records = [point(1,0),point(2,50),point(3,100)]
    clusters,assignments = cluster_candidates(records,60,1)
    clusters[0]['representative_index'] = 1
    for row in assignments:
        row['retained'] = row['index'] == 1
        row['representative_index'] = 1
    with pytest.raises(AssertionError,match='minimize'):
        validate_selection(records,clusters,assignments,60,1)


def test_real_no_edt_source_all_thresholds_unchanged_and_deterministic():
    cfg = json.loads(DEFAULT_CONFIG.read_text())
    if not (ROOT/cfg['source_run']).is_dir():
        pytest.skip('Ignored raw-only no-EDT run unavailable locally')
    _,_,raw,checked,gsd,_,protected,hashes = load_inputs(cfg,DEFAULT_CONFIG)
    before = deepcopy(raw)
    assert len(raw) == len(checked) == 171
    for threshold in cfg['thresholds_px']:
        clusters,assignments = cluster_candidates(checked,threshold,gsd)
        validate_selection(raw,clusters,assignments,threshold,gsd)
        assert cluster_candidates(list(reversed(checked)),threshold,gsd) == (clusters,assignments)
    assert raw == before and snapshot(protected) == hashes
