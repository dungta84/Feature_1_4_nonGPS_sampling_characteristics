"""M2 scientific contracts, independent integration oracle and saved-run replay."""
from importlib import import_module
import json
import os

import numpy as np
import pytest

base = 'experiments.hcmut_feature 4.src.'
io = import_module(base+'m2_io')
query = import_module(base+'m2_query')
reference = import_module(base+'m2_reference')


def calibration(heading=0):
    return dict(source_gsd_m_per_px=.1, heading_clockwise_grid_north_deg=heading,
        source='synthetic independent camera calibration for analytic test only',
        uses_gnss=False, independently_verified=True, nadir_planar_verified=True)


@pytest.mark.parametrize('heading', [0, 30, 90, 180, 270])
def test_center_from_independent_scale_heading(heading):
    # Compute map displacement directly from original source coordinates.
    rgb = np.zeros((300, 400, 3), dtype=np.uint8)
    _, frame = query.prepare_query(rgb, io.config(), .2, calibration(heading))
    a = np.asarray(frame['source_ul_to_work_ul_linear'])
    b = np.asarray(frame['source_ul_to_work_ul_offset'])
    point_source = np.array([215., 145.])
    prepared_ul = a@point_source+b
    prepared_ll = prepared_ul*np.array([1,-1])+[0,frame['work_size_wh'][1]]
    en = np.array([681300., 1191500.])
    center, _ = query.recover_center(en, prepared_ll, frame)
    angle = np.deg2rad(heading)
    q = np.array([[np.cos(angle),-np.sin(angle)],[np.sin(angle),np.cos(angle)]])
    source_delta_ul = np.array([200.,150.])-point_source
    expected = en+.1*(q@source_delta_ul)*[1,-1]
    np.testing.assert_allclose(center, expected, rtol=0, atol=1e-9)


def test_unknown_geometry_never_invents_metric_center():
    rgb = np.zeros((900, 1200, 3), dtype=np.uint8)
    work, frame = query.prepare_query(rgb, io.config(), .2)
    assert work.shape == (768,1024,3)
    assert frame['physical_work_gsd_m'] is None
    assert frame['center_model_identifiable'] is False
    center, reason = query.recover_center([100,200], [20,30], frame)
    assert center is None and 'unknown' in reason


def test_cached_windows_extended_path_normalizes_before_containment():
    from pathlib import Path
    if os.name != 'nt':
        pytest.skip('Windows extended path contract')
    path = io.PROJECT/'outputs/synthetic_path'
    extended = chr(92)*2+'?'+chr(92)+str(path)
    assert query.contained(query.canonical_path(extended)) == path.resolve()


@pytest.mark.parametrize('key,value', [('uses_gnss',True), ('independently_verified',False),
    ('nadir_planar_verified',False), ('source_gsd_m_per_px',0), ('heading_clockwise_grid_north_deg',float('nan'))])
def test_reject_unsupported_geometry(key, value):
    record = calibration()
    record[key] = value
    with pytest.raises(ValueError):
        query.calibration_record(record)


def test_reject_gps_fields_in_calibration():
    record = calibration()
    record['latitude'] = 10.7
    with pytest.raises(ValueError):
        query.calibration_record(record)


def test_support_policy_disk_not_square():
    valid = np.ones((30,30), dtype=bool)
    valid[5,5] = False  # In bounding square, outside radius disk.
    assert reference.support((15,15),valid,10)[0] is None
    valid[15,15] = False
    assert reference.support((15,15),valid,10)[0] == 'invalid_reference_support'
    assert reference.support((3,15),valid,10)[0] == 'insufficient_image_support'


def test_reference_oracle_agrees_with_existing_kernel():
    rng = np.random.default_rng(34)
    phi, g = rng.random((80,90)), rng.random((80,90))
    center, radius = (43.27,40.16), 20
    blocks = reference.kernel.compute_integral_descriptor(center,phi,g,np.linspace(0,radius,5))
    assert reference.independent_spot_check(center,phi,g,radius,np.array(blocks[:2])) < 1e-9


def test_exact_zero_descriptor_ties_are_ambiguous():
    cfg = io.config()
    schema = dict(config=reference.descriptor_config(cfg['query_tau_s_px'],cfg['radius_px']))
    q = dict(candidate_ids=np.array([4]),W_geom=np.zeros((1,64)),W_app=np.zeros((1,64)))
    r = dict(candidate_ids=np.array([8,9]),W_geom=np.zeros((2,64)),W_app=np.zeros((2,64)))
    result = query.rank(q,r,schema,cfg)
    assert result['status'] == 'ambiguous' and result['minimum_tie_count'] == 2
    assert result['winner']['reference_id'] == 8


def test_empty_query_preserves_failure():
    cfg = io.config()
    schema = dict(config=reference.descriptor_config(cfg['query_tau_s_px'],cfg['radius_px']))
    q = dict(candidate_ids=np.empty(0,dtype=np.int64),W_geom=np.empty((0,64)),W_app=np.empty((0,64)))
    r = dict(candidate_ids=np.array([8]),W_geom=np.zeros((1,64)),W_app=np.zeros((1,64)))
    assert query.rank(q,r,schema,cfg)['status'] == 'no_query_candidates'


@pytest.mark.parametrize('status,point', [('matched',[681300.,1191400.]),
    ('ambiguous',[681300.,1191400.]), ('no_query_candidates',None)])
def test_proxy_position_contract_never_substitutes_candidate_for_center(status, point):
    record = query.position_contract(dict(matched_reference_vertex_utm=point,
        estimated_query_center_utm=None,matching_status=status))
    assert record['predicted_candidate_position'] == point
    assert record['estimated_query_center'] is None
    assert record['proxy_localization_error_m'] is None
    assert record['evaluation_performed'] is False
    assert 'proxy_localization_error' in record['evaluation_error_semantics']
    if status == 'ambiguous':
        assert record['candidate_position_status'] == 'ambiguous_exact_tie'


@pytest.mark.parametrize('point', [[float('nan'),1], [1], [1,2,3]])
def test_proxy_export_rejects_invalid_utm(point):
    with pytest.raises(ValueError,match='Position must be finite UTM'):
        query.position_contract(dict(matched_reference_vertex_utm=point,
            estimated_query_center_utm=None,matching_status='matched'))


def test_top_five_are_pair_hypotheses_not_independent_positions():
    cfg = io.config()
    schema = dict(config=reference.descriptor_config(cfg['query_tau_s_px'],cfg['radius_px']))
    q = dict(candidate_ids=np.array([0,1]),centers_px=np.array([[1.,2.],[3.,4.]]),
             W_geom=np.zeros((2,64)),W_app=np.zeros((2,64)))
    r = dict(candidate_ids=np.array([5,6,7]),vertex_ids=np.array(['a','b','c']),utm=np.ones((3,2)),
             W_geom=np.zeros((3,64)),W_app=np.zeros((3,64)))
    answer = query.present_matches(query.rank(q,r,schema,cfg),q,r,{'center_model_identifiable':False})
    assert len(answer) == 5
    assert len({r['reference_vertex_id'] for r in answer}) < 5
    assert all(r['estimated_query_center_utm'] is None for r in answer)


def test_saved_real_m2_artifacts():
    database, pilot = os.environ.get('HCMUT_M2_DATABASE'), os.environ.get('HCMUT_M2_PILOT')
    if not database or not pilot:
        pytest.skip('Provide --database and --pilot for saved-run integration validation')
    verifier = import_module(base+'m2_verification')
    check = verifier.verify(database,pilot,io.config())
    assert check['status'] == 'passed'
    assert check['accounted_vertex_count'] == 4408
    assert check['query_count'] >= 1
    assert check['scientific_localization_success_established'] is False


def test_development_selection_uses_only_names(tmp_path):
    root = tmp_path
    (root/'queries/Map_1').mkdir(parents=True)
    for name in ('b.JPG','a.JPG','c.JPG','d.JPG'):
        (root/'queries/Map_1'/name).write_bytes(b'not an image; selection must not decode')
    images, selected = query.select_development(root,io.config())
    assert [p.name for p in selected] == ['a.JPG','b.JPG','c.JPG']
    assert len(images) == 4


def test_cached_bundle_never_allows_changed_geometry_kernel(tmp_path):
    source = tmp_path/'geometry_kernel.py'
    source.write_text('unchanged geometry',encoding='utf-8')
    old_hash = io.sha(source)
    source.write_text('changed geometry',encoding='utf-8')
    io.write_json(tmp_path/'manifest.json',dict(complete=True,artifacts={},
        source_sha256={source.relative_to(io.REPOSITORY).as_posix():old_hash}))
    with pytest.raises(ValueError,match='Changed source'):
        io.verify_manifest(tmp_path,allow_adapter_drift=True)


def test_adapter_drift_requires_explicit_reuse_and_is_recorded(tmp_path):
    name = (io.PROJECT/'src/m2_query.py').relative_to(io.REPOSITORY).as_posix()
    io.write_json(tmp_path/'manifest.json',dict(complete=True,artifacts={},source_sha256={name:'0'*64}))
    with pytest.raises(ValueError,match='Changed source'):
        io.verify_manifest(tmp_path)
    result = io.verify_manifest(tmp_path,allow_adapter_drift=True)
    assert result['adapter_source_changes'][name]['creation_sha256'] == '0'*64
    assert result['adapter_source_changes'][name]['current_sha256'] == io.sha(io.REPOSITORY/name)
