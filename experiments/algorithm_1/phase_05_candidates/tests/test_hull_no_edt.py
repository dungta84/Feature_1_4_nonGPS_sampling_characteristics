import numpy as np
import pytest
from shapely.geometry import box

from experiments.algorithm_1.phase_05_candidates.code.hull_distance_candidates import (
    nearest_hull_labels, refine_seeds, search_candidates,
)
from experiments.algorithm_1.phase_05_candidates.code.run_lab_hull_no_edt import attempt_candidates
from experiments.algorithm_1.phase_05_candidates.code.run_lab_hull_edt import to_regions
from gvd_uav.voronoi_wrapper import region_voronoi_vertices


def test_existing_cgal_rejects_overlap_without_fabricating_empty_candidates():
    hulls = {1:box(0,0,2,2), 8:box(1,1,3,3), 99:box(5,5,6,6)}
    before = {k:g.wkb for k,g in hulls.items()}
    result = attempt_candidates(hulls,(0,8,0,8),.001)
    assert result['status'] == 'rejected_intersecting_hull_boundaries'
    assert result['candidates'] is None and result['validated_candidate_count'] is None
    assert {k:g.wkb for k,g in hulls.items()} == before


def test_disjoint_control_matches_cgal():
    hulls = {1:box(0,0,1,1), 8:box(3,0,4,1), 99:box(0,3,1,4)}
    extent = (0,5,0,5)
    native = region_voronoi_vertices(to_regions(hulls),bbox=extent)
    numeric, _, _, _, _ = search_candidates(hulls,extent,1,.5)
    assert len(native) == len(numeric) == 1
    np.testing.assert_allclose([numeric[0]['x_m'],numeric[0]['y_m']], native.vertices[0], atol=1e-6)
    assert numeric[0]['active_region_ids'] == [1,8,99]
    assert numeric[0]['valid'] and numeric[0]['outside_union']


def test_overlapping_hulls_preserved_and_known_exterior_triple_found():
    hulls = {10:box(0,0,2,2), 20:box(3,0,5,2), 30:box(2,4,3,6), 40:box(1,0,2.5,1)}
    assert hulls[10].intersection(hulls[40]).area > 0
    before = {k:g.wkb for k,g in hulls.items()}
    found, _, _, _, _ = search_candidates(hulls,(0,6,0,7),1,.5)
    known = [r for r in found if r['active_region_ids'] == [10,20,30]]
    assert len(known) == 1
    np.testing.assert_allclose([known[0]['x_m'],known[0]['y_m']], [2.5,2.9375], atol=1e-6)
    assert {k:g.wkb for k,g in hulls.items()} == before
    assert all(r['valid'] and r['outside_union'] for r in found)


def test_nonisolated_three_way_tie_is_not_reported_as_vertex():
    hulls = {1:box(0,0,3,1), 2:box(2,0,5,1), 3:box(2,4,3,5)}
    seeds = [dict(active_region_ids=[1,2,3],seed_px=[2.5,2.5])]
    found, attempts = refine_seeds(hulls,seeds,(0,6,0,6),1,1)
    assert found == []
    assert attempts[0]['rejection_reason'] == 'nonisolated_or_numerically_singular_tie'


def test_four_way_tie_rejected_and_scale_determinism():
    hulls = {1:box(0,0,1,1), 2:box(3,0,4,1), 3:box(0,3,1,4), 4:box(3,3,4,4)}
    seeds = [dict(active_region_ids=[1,2,3],seed_px=[2.,2.])]
    found, attempts = refine_seeds(hulls,seeds,(0,5,0,5),1,1)
    assert found == [] and attempts[0]['rejection_reason'] == 'failed_exact_hull_distance_validation'
    hulls.pop(4)
    a, _, _, _, _ = search_candidates(hulls,(0,5,0,5),.1,5)
    b, _, _, _, _ = search_candidates(dict(reversed(list(hulls.items()))),(0,5,0,5),.1,5)
    assert a == b and len(a) == 1
    np.testing.assert_allclose([a[0]['x_m'],a[0]['y_m']],[2,2],atol=1e-6)


def test_deterministic_nearest_owner_in_overlap():
    hulls = {9:box(0,0,2,2), 1:box(0,0,2,2), 4:box(4,4,5,5)}
    labels, xs, ys = nearest_hull_labels(hulls,(0,5,0,5),1,1)
    assert labels[1,1] == 1
    with pytest.raises(ValueError):
        nearest_hull_labels(hulls,(0,5,0,5),1,0)


def test_raw_only_cli(tmp_path, monkeypatch):
    import hashlib
    import json
    import sys
    from types import SimpleNamespace
    from PIL import Image
    from experiments.overlap_resolution.common import geojson
    from experiments.algorithm_1.phase_05_candidates.code import run_hull_distance_candidates as runner
    from experiments.algorithm_1.phase_05_candidates.code import spatial_nms as nms_module

    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    monkeypatch.setattr(runner, 'OUTPUT_ROOT', tmp_path/'out')
    # Short test-only ID avoids Windows path-length limits in nested pytest temp paths.
    monkeypatch.setattr(runner, 'datetime', SimpleNamespace(now=lambda *args: SimpleNamespace(strftime=lambda fmt:'r')))
    def forbidden(*args, **kwargs):
        raise AssertionError('Raw generation must not call spatial NMS')
    monkeypatch.setattr(nms_module, 'spatial_nms', forbidden)
    source = tmp_path/'source'
    (source/'geometry').mkdir(parents=True)
    (source/'metrics').mkdir()
    image = tmp_path/'input.png'
    Image.new('RGB',(8,8),'white').save(image)
    hulls = {10:box(0,0,2,2),20:box(3,0,5,2),30:box(2,4,3,6),40:box(1,0,2.5,1)}
    for name in ('original','hulls'):
        (source/f'geometry/{name}.geojson').write_text(json.dumps(geojson(hulls,algorithm='fixture')))
    (source/'metrics/summary.json').write_text(json.dumps(dict(
        config=dict(image='input.png',gsd_m_per_px=1),image_sha256=hashlib.sha256(image.read_bytes()).hexdigest())))
    monkeypatch.setattr(sys,'argv',['run_hull_distance_candidates','--source-run',str(source),'--steps-px','1'])
    runner.main()
    runs = list((tmp_path/'out').iterdir())
    assert len(runs) == 1
    run = runs[0]
    summary = json.loads((run/'metrics/summary.json').read_text())
    records = json.loads((run/'metrics/candidates.json').read_text())
    exported = json.loads((run/'geometry/candidates.geojson').read_text())
    assert not summary['spatial_filter_applied'] and summary['raw_candidate_count'] == len(records) > 0
    assert len(exported['features']) == len(records)
    assert not any('nms' in p.name.lower() or 'tau_' in p.name for p in run.rglob('*'))
    assert all('suppressed_by_index' not in r and 'retained' not in r for r in records)
    assert summary['inputs_unchanged'] and summary['hull_file_byte_identical']
