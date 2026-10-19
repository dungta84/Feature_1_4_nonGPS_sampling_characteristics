"""Cross-phase regression: reusable sweeps, crop inference, cache and database contracts."""
import numpy as np
import pytest

from experiments.algorithm_1.common import (
    ROOT, long_path, read_json, descriptor_config, positive_values, compatible_configs,
)
from experiments.algorithm_1.run_pipeline import run_pipeline
from experiments.algorithm_1.phase_01_input.code.generate_query import generate_query
from experiments.algorithm_1.phase_05_candidates.code import run_hull_distance_candidates as candidates
from experiments.algorithm_1.phase_06_descriptor.code import run_integral_descriptor as descriptors
from experiments.algorithm_1.phase_07_matching.code.reference_database import load_cached, load_database
from experiments.algorithm_1.phase_07_matching.code.weighted_matching import weighted_distances

RAW = 'experiments/algorithm_1/testing/phase_05_candidates/runs/trials/run_20261015_094735_784843_hull_distance_no_edt'
VALUES = [20, 40, 60, 80, 100, 120]


@pytest.fixture(scope='module')
def sweep(tmp_path_factory):
    path = tmp_path_factory.mktemp('sweep')/'run'
    return run_pipeline(dict(raw_cache=RAW, tau_values_px=VALUES, radii_px=VALUES, figures=False), path)


def test_all_36_combinations_and_cached_geometry(sweep):
    meta = read_json(sweep/'phase_05_candidates/metrics/summary.json')
    summary = read_json(sweep/'phase_06_descriptor/metrics/summary.json')
    assert meta['raw_cache_reused'] and meta['raw_candidate_count'] == 171
    assert meta['passes'] == []
    history = read_json(ROOT/'experiments/algorithm_1/testing/phase_05_candidates/runs/trials/run_20261015_100607_826001_cc_medoid_convex_hull_no_edt/metrics/summary.json')
    assert [r['retained_count'] for r in meta['results']] == [r['retained_count'] for r in history['results']]
    assert len(summary['results']) == 36
    assert summary['descriptor_evaluations'] == summary['unique_candidate_count']*6
    assert summary['descriptor_evaluations'] < summary['naive_evaluations']
    for tau in VALUES:
        for radius in VALUES:
            folder = sweep/f'phase_06_descriptor/tau_{tau}/R_{radius}'
            arrays, metadata = load_database(folder/'database', descriptor_config(tau, radius))
            assert np.isfinite(arrays['S']).all()
            np.testing.assert_array_equal(arrays['S'], np.c_[arrays['W_geom'], arrays['W_app']])
            assert arrays['S'].shape == (metadata['count'], 128)
            # The generic descriptor output itself can be reused by Phase07.
            _, _, cache, _, _ = load_cached(folder)
            np.testing.assert_array_equal(cache['S'], arrays['S'])


@pytest.mark.parametrize('tau,radius,path', [
    (60, 60, 'experiments/algorithm_1/testing/phase_06_descriptor/runs/trials/run_20261018_100213_853199/tau_60_R60/descriptors.npz'),
    (80, 80, 'experiments/algorithm_1/testing/phase_06_descriptor/runs/run_20261016_105021_979654_approved_flow/descriptors/R80/blocks.npz'),
])
def test_golden_ids_coordinates_and_integrals(sweep, tau, radius, path):
    with np.load(sweep/f'phase_06_descriptor/tau_{tau}/R_{radius}/descriptors.npz') as new, np.load(long_path(ROOT/path)) as old:
        for key in ('candidate_ids', 'W_geom', 'W_app', 'S'):
            np.testing.assert_array_equal(new[key], old[key])


def test_changed_tau_does_not_recompute_same_candidate_descriptor(sweep, monkeypatch, tmp_path):
    calls = []
    original = descriptors.compute_integral_descriptor

    def counted(center, *args, **kwargs):
        calls.append(tuple(center))
        return original(center, *args, **kwargs)

    monkeypatch.setattr(descriptors, 'compute_integral_descriptor', counted)
    descriptors.run_sweep(str(sweep/'phase_05_candidates'), [60, 80], [60],
                          output=tmp_path/'descriptor', figures=False)
    assert len(calls) == len(set(calls)) == 46


def test_cache_never_calls_candidate_search(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        raise AssertionError('Raw cache must avoid regeneration')
    monkeypatch.setattr(candidates, 'union_candidates', forbidden)
    result = candidates.run_candidates(raw_cache=RAW, taus=[60], output=tmp_path/'candidate')
    assert read_json(result/'metrics/tau_60.json')['retained_count'] == 41


def test_custom_non_square_crop_runs_independent_detection(tmp_path):
    run = run_pipeline(dict(image='examples/rung-ngap-man-can-gio-viviu-14.jpg',
                           crop=dict(left=458, top=421, width=233, height=299),
                           tau_values_px=[60, 120], radii_px=[20, 60, 120], figures=False), tmp_path/'run')
    crop = read_json(run/'phase_01_input/crop.json')
    assert (crop['width'], crop['height']) == (233, 299)
    meta = read_json(run/'phase_05_candidates/metrics/summary.json')
    assert meta['hull_count'] == 7 and meta['raw_candidate_count'] == 4
    assert not meta['raw_cache_reused']
    kept = read_json(run/'phase_05_candidates/metrics/tau_60.json')['records']
    assert [r['candidate_id'] for r in kept] == [1, 2, 3]
    historical = read_json(ROOT/'experiments/algorithm_1/testing/phase_07_matching/runs/trials/run_20261018_114152_279101_independent_crop_tau60/metrics/assignments.json')
    np.testing.assert_array_equal([r['center_px'] for r in kept],
                                  [[r['x_m']/.1, r['y_m']/.1] for r in historical if r['retained']])
    arrays, _ = load_database(run/'phase_06_descriptor/tau_60/R_120/database')
    assert arrays['S'].shape == (3, 128)  # boundary-limited disks are retained


def test_empty_scene_is_explicit_not_a_geometry_failure(tmp_path):
    from PIL import Image
    image = tmp_path/'empty.png'
    Image.new('RGB', (130, 160), 'white').save(image)
    run = run_pipeline(dict(image=str(image), tau_values_px=[20], radii_px=[20, 120], figures=False), tmp_path/'run')
    meta = read_json(run/'phase_05_candidates/metrics/summary.json')
    assert meta['status'] == 'insufficient_regions' and meta['raw_candidate_count'] == 0
    with np.load(run/'phase_06_descriptor/tau_20/R_20/descriptors.npz') as arrays:
        assert arrays['S'].shape == (0, 128)
    assert not (run/'phase_06_descriptor/tau_20/R_20/database').exists()


@pytest.mark.parametrize('values', [[], [0], [-1], [np.nan], [np.inf], [True], [20, 20]])
def test_invalid_sweep_values(values):
    with pytest.raises(ValueError): positive_values(values, 'values')


def test_matching_compatibility_separates_tau_from_radius():
    q = dict(W_geom=np.zeros((1, 64)), W_app=np.zeros((1, 64)))
    assert compatible_configs(descriptor_config(20, 60), descriptor_config(120, 60))
    np.testing.assert_array_equal(weighted_distances(q, q, lambda_g=1, lambda_a=2,
        query_config=descriptor_config(20, 60), reference_config=descriptor_config(120, 60)), [[0]])
    with pytest.raises(ValueError):
        weighted_distances(q, q, lambda_g=1, lambda_a=2,
            query_config=descriptor_config(20, 20), reference_config=descriptor_config(20, 120))


def test_invalid_crop_and_conflicting_cache(tmp_path):
    with pytest.raises(ValueError, match='Crop requires'):
        run_pipeline(dict(raw_cache=RAW, crop=dict(left=0, top=0, width=233, height=299)), tmp_path/'not_created')
    assert not (tmp_path/'not_created').exists()
    image = ROOT/'examples/rung-ngap-man-can-gio-viviu-14.jpg'
    with pytest.raises(ValueError): generate_query(image, 850, 1000, 100, 200, tmp_path/'outside.png')
    assert not (tmp_path/'outside.png').exists()


def test_phase_registry_tasks_resolve_to_existing_modules():
    registry = read_json(ROOT/'experiments/algorithm_1/phases.json')
    for phase in registry['phases']:
        for relative in phase['tasks'].values():
            script = (ROOT/'experiments/algorithm_1'/relative).resolve(strict=True)
            assert script.is_relative_to(ROOT/'experiments/algorithm_1')


def test_candidate_selection_corruption_is_rejected(sweep, tmp_path):
    import shutil
    from experiments.algorithm_1.common import load_source
    source = sweep/'phase_05_candidates'
    copy = long_path(tmp_path/'candidate')
    copy.mkdir()
    shutil.copytree(source/'metrics', copy/'metrics')
    shutil.copyfile(source/'manifest.json', copy/'manifest.json')
    with (copy/'metrics/tau_60.json').open('ab') as f:
        f.write(b' ')
    with pytest.raises(ValueError, match='corrupted'):
        load_source(dict(source_run=str(copy), tau_s_px=60))
