"""M3 failure denominators, freeze gate, path identity and real metric replay."""
from importlib import import_module
import math
import os
from pathlib import Path

import numpy as np
import pytest

base='hcmut_feature 4.src.'
metrics=import_module(base+'m3_metrics')
io=import_module(base+'m3_io')


def test_m3_runtime_preserves_temp_and_import_environment(monkeypatch):
    runtime=import_module(base+'m3_runtime')
    preserved={k:os.environ.get(k) for k in ('TEMP','TMP','TMPDIR','PYTHONPATH')}
    # Use monkeypatch's restoration without altering the inherited values.
    for key in ('MPLCONFIGDIR','XDG_CACHE_HOME','NUMBA_CACHE_DIR','JOBLIB_TEMP_FOLDER',
                'CPL_TMPDIR','PYTHONDONTWRITEBYTECODE','GDAL_PAM_ENABLED','PROJ_NETWORK'):
        monkeypatch.setenv(key,os.environ.get(key,''))
    scratch=runtime.configure()
    assert preserved=={k:os.environ.get(k) for k in preserved}
    assert Path(os.environ['MPLCONFIGDIR']).is_relative_to(scratch)
    assert os.environ['PROJ_NETWORK']=='OFF'


def test_nearest_reference_availability_uses_projected_set_not_prediction():
    diagnostics=import_module(base+'m3_diagnostics')
    distances,indices=diagnostics.nearest_distances([[0,0],[8,4]],[[3,4],[8,5]])
    np.testing.assert_array_equal(indices,[0,1])
    np.testing.assert_allclose(distances,[5,1],rtol=0,atol=1e-12)
    with pytest.raises(ValueError):
        diagnostics.nearest_distances([[0,0]],[])


def test_all_m1_native_coordinates_independently_project_to_saved_utm():
    coordinates=import_module(base+'m3_coordinates')
    result=coordinates.verify()
    assert result['status']=='passed' and result['vertex_count']==4408


def test_query_checkpoint_hash_rejects_changed_artifact(tmp_path):
    predictor=import_module(base+'m3_predict')
    common=import_module(base+'common')
    artifact=tmp_path/'prediction.json'
    artifact.write_text('{}',encoding='utf-8')
    common.write_json(tmp_path/'completion.json',dict(complete=True,image_sha256='query',
        artifacts={'prediction.json':common.sha(artifact)}))
    assert predictor.check_completed(tmp_path,dict(image_sha256='query'))
    artifact.write_text('{"changed":true}',encoding='utf-8')
    with pytest.raises(ValueError,match='Changed query checkpoint'):
        predictor.check_completed(tmp_path,dict(image_sha256='query'))


def test_infinity_failure_percentiles_and_inclusive_success():
    result=metrics.statistics([0,10,20,50,math.inf])
    assert result['prediction_count']==4 and result['failure_count']==1
    assert result['success_at_m']['10']['count']==2
    assert result['success_at_m']['20']['fraction']==3/5
    assert result['success_at_m']['50']['fraction']==4/5
    assert result['all_queries']['mean_m']=='inf'
    assert result['all_queries']['median_m']==20
    assert result['all_queries']['p90_m']=='inf'
    assert result['finite_only']['mean_m']==20


def test_all_failures_remain_explicit():
    result=metrics.statistics([math.inf]*3)
    assert result['finite_only']['mean_m'] is None
    assert result['all_queries']['median_m']=='inf'
    assert result['success_at_m']['50']['fraction']==0


@pytest.mark.parametrize('status',['ambiguous','processing_exception','no_query_candidates'])
def test_candidate_diagnostic_coordinate_does_not_override_failure(status):
    assert math.isinf(metrics.prediction_error(dict(matching_status=status,predicted_candidate_position=[1,2]),[1,2]))


def test_large_finite_error_is_valid_prediction_not_missing_output():
    assert metrics.prediction_error(dict(matching_status='matched',predicted_candidate_position=[300,400]),[0,0])==500


def test_join_uses_image_path_not_row_order_or_invented_id():
    p=[dict(query_id='Map_1__b',relative_image_path='queries/Map_1/b.JPG'),
       dict(query_id='Map_1__a',relative_image_path='queries/Map_1/a.JPG')]
    q=[dict(query_id='official_a',image_path='queries\\Map_1\\a.JPG'),
       dict(query_id='official_b',image_path='queries/Map_1/b.JPG')]
    joined=metrics.join_by_image(p,q)
    assert [r[1]['query_id'] for r in joined]==['official_b','official_a']
    with pytest.raises(ValueError):metrics.join_by_image(p,q[:1])


def test_evaluator_rejects_unfrozen_run_before_gt_access(tmp_path,monkeypatch):
    evaluate=import_module(base+'m3_evaluate')
    def forbidden(*args,**kwargs):
        raise AssertionError('Ground truth opened before freeze')
    monkeypatch.setattr(evaluate,'load_ground_truth',forbidden)
    with pytest.raises(FileNotFoundError):evaluate.evaluate(tmp_path)


def test_saved_full_benchmark_and_independent_metrics():
    run_path=os.environ.get('HCMUT_M3_RUN')
    eval_path=os.environ.get('HCMUT_M3_EVALUATION')
    if not run_path or not eval_path:
        pytest.skip('Full prediction/evaluation artifacts not available yet')
    common=import_module(base+'common')
    _,predictions=io.require_prediction_freeze(Path(run_path))
    io.verify_artifacts(Path(eval_path))
    saved=common.read_json(Path(eval_path)/'metrics.json')
    m2io=import_module(base+'m2_io')
    plan=common.read_json(Path(run_path)/'inference_plan.json')
    for name,digest in plan['source_sha256'].items():
        assert common.sha(m2io.source_file(name))==digest
    by_key={p['query_id']:p for p in predictions}
    for task in plan['tasks']:
        if task['cached']:
            previous=common.read_json(Path(task['cached'])/'prediction.json')
            current=by_key[task['query_id']]
            for name in ('matching_status','reference_vertex_id','best_distance',
                         'predicted_candidate_position','estimated_query_center','query_candidate_count'):
                assert current[name]==previous[name]
    rows=m2io.rows(Path(eval_path)/'per_query.csv')
    assert len(rows)==112 and len({r['query_id'] for r in rows})==112
    errors=[]
    for row in rows:
        error=float(row['proxy_error_m'])
        if math.isfinite(error):
            recomputed=math.hypot(float(row['predicted_candidate_easting_m'])-float(row['gt_easting_m']),
                float(row['predicted_candidate_northing_m'])-float(row['gt_northing_m']))
            assert error==pytest.approx(recomputed,rel=1e-12,abs=1e-9)
        errors.append(error)
    assert metrics.statistics(errors)==saved['proxy_error']
    assert saved['corrected_query_center_count']==0
    assert saved['DenseUAV_comparison_executed'] is False
    coverage=m2io.rows(Path(eval_path)/'diagnostics/candidate_coverage.csv')
    with np.load(Path(plan['database'])/'reference_descriptors.npz',allow_pickle=False) as data:
        reference=data['utm']
    by_id={r['query_id']:r for r in rows}
    for record in coverage:
        row=by_id[record['query_id']]
        target=[float(row['gt_easting_m']),float(row['gt_northing_m'])]
        # Scalar oracle independent of the vectorized diagnostic implementation.
        distance=min(math.hypot(float(p[0]-target[0]),float(p[1]-target[1])) for p in reference)
        assert float(record['nearest_eligible_vertex_distance_m'])==pytest.approx(distance,abs=1e-9)
