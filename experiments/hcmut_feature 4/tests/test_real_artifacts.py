"""Post-run checks on real artifacts; no full reference recomputation."""
from importlib import import_module
import csv

import numpy as np
import pytest
from shapely.geometry import shape

common = import_module('experiments.hcmut_feature 4.src.common')
geometry = import_module('experiments.hcmut_feature 4.src.geometry')
pipeline = import_module('experiments.hcmut_feature 4.src.pipeline')
geo = import_module('experiments.hcmut_feature 4.src.geo')


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


@pytest.fixture(scope='module')
def full():
    reports = sorted((common.OUTPUT/'diagnostics').glob('full_*/verification.json'))
    if not reports:
        pytest.skip('Full-reference run has not completed yet; run artifact checks afterwards')
    report = common.read_json(reports[-1])
    ident = report['run_id']
    paths = {c: common.OUTPUT/c/ident for c in common.CATEGORIES}
    return report, paths


def test_completed_run_manifest_source_integrity_and_no_forbidden_stages(full):
    report, paths = full
    manifest = common.read_json(paths['metadata']/'manifest.json')
    assert manifest['complete'] and report['status'] == 'passed'
    assert report['full_reference_spatial_coverage'] and not report['geometry_tiles_used']
    assert not report['native_resolution_segmentation'] and not report['mathematical_completeness_certified']
    assert not report['descriptors_computed'] and not report['queries_processed'] and not report['gallery_images_created']
    for name, digest in manifest['artifacts'].items():
        path = common.contained(common.PROJECT/name)
        assert common.sha(path) == digest
    for name, digest in manifest['source_hashes'].items():
        assert import_module('experiments.hcmut_feature 4.src.m2_io').frozen_source_ok(name, digest)
    original = common.DATASET/'BK_Dien_Hong_Merged/BKHCM_Dien_Hong.png'
    assert common.sha(original) == report['source_sha256']


def test_real_global_sites_raw_accounting_and_independent_all_site_geometry(full):
    report, paths = full
    raw = read_csv(paths['vertices']/'raw_detections.csv')
    kept = read_csv(paths['vertices']/'retained_vertices.csv')
    rejected = read_csv(paths['vertices']/'rejected_candidates.csv')
    assert len(raw) == report['raw_seed_attempt_count'] == len(kept)+len(rejected)
    assert len({r['raw_id'] for r in raw}) == len(raw)
    assert len({r['vertex_id'] for r in kept}) == len(kept) == report['retained_vertex_count']
    sites = {f['properties']['site_id']: shape(f['geometry']) for f in
             common.read_json(paths['compact_sets']/'hull_sites_analysis_m.geojson')['features']}
    assert len(sites) == report['compact_set_count']
    frame = common.read_json(paths['metadata']/'config_snapshot.json')['frame']
    gsd = frame['gsd_m']
    extent = (0, frame['size_wh'][0]*gsd, 0, frame['size_wh'][1]*gsd)
    for row in kept:
        point = [float(row['analysis_global_u_px'])*gsd,
                 (frame['size_wh'][1]-float(row['analysis_global_v_px']))*gsd]
        audit = geometry.audit_point(point, [int(row[k]) for k in ('site_i', 'site_j', 'site_k')], sites, extent, .001*gsd)
        assert audit['exact_geometry_valid']
        np.testing.assert_allclose(audit['tie_distance'], float(row['tie_distance']), rtol=0, atol=1e-9)
        assert row['vertex_type'] == 'interior_order_three' and row['status'] == 'retained'
    seams = read_csv(paths['diagnostics']/'batch_seam_audit.csv')
    assert len(seams) == report['batch_seam_samples'] and all(r['passed'] == 'True' for r in seams)


def test_all_real_retained_native_pixels_project_to_exported_utm(full):
    report, paths = full
    kept = read_csv(paths['geo']/'retained_vertices_utm.csv')
    frame = common.read_json(paths['metadata']/'config_snapshot.json')['frame']
    points = [[float(r['x_px']), float(r['y_px'])] for r in kept]
    expected = [[float(r['easting_m']), float(r['northing_m'])] for r in kept]
    mapped = np.asarray(geo.request_geo('map', points=points, native_affine=frame['native_affine'])['result'])
    np.testing.assert_allclose(mapped[:, 2:], expected, rtol=0, atol=1e-6)
    assert all(0 <= u <= 24708 and 0 <= v <= 29878 for u, v in points)


def test_real_pilot_candidate_ids_and_positions_reproduce_from_cached_sites():
    reports = sorted((common.OUTPUT/'diagnostics').glob('pilot_*/verification.json'))
    if not reports:
        pytest.skip('Pilot artifact unavailable')
    report = common.read_json(reports[-1])
    ident = report['run_id']
    snapshot = common.read_json(common.OUTPUT/'metadata'/ident/'config_snapshot.json')
    frame, roi, config = snapshot['frame'], snapshot['roi_analysis_ul'], snapshot['config']
    sites = {f['properties']['site_id']: shape(f['geometry']) for f in
             common.read_json(common.OUTPUT/'compact_sets'/ident/'hull_sites_analysis_m.geojson')['features']}
    valid = np.load(common.OUTPUT/'segmentation'/ident/'valid_mask.npy', allow_pickle=False)
    identity = dict(source=frame['source_sha256'], analysis_affine=frame['analysis_affine'], roi=roi)
    raw, retained, _ = geometry.detect(sites, roi[2:], valid, config, identity, progress=lambda s: None)
    expected = read_csv(common.OUTPUT/'vertices'/ident/'retained_vertices.csv')
    assert [r['vertex_id'] for r in retained] == [r['vertex_id'] for r in expected]
    assert len(raw) == report['raw_seed_attempt_count']
    for actual, saved in zip(retained, expected):
        np.testing.assert_allclose(actual['analysis_x_px']+roi[0], float(saved['analysis_global_u_px']), rtol=0, atol=1e-9)
        np.testing.assert_allclose(roi[3]-actual['analysis_y_px_lower_left']+roi[1], float(saved['analysis_global_v_px']), rtol=0, atol=1e-9)
