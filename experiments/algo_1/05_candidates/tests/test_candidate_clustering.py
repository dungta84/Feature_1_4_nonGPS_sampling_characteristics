import pytest
from importlib import import_module
from shapely.geometry import box

cluster_candidates = import_module('experiments.algo_1.05_candidates.code.filter_candidates').cluster_candidates
revalidate = import_module('experiments.algo_1.05_candidates.code.filter_candidates').revalidate


def point(index,x,y=0,residual=0,margin=1):
    return dict(index=index,x_m=x,y_m=y,tie_residual_m=residual,fourth_site_margin_m=margin,
                active_region_ids=[1,2,3],valid=True)


def test_strict_threshold_boundary_and_singletons():
    clusters, rows = cluster_candidates([point(1,0),point(2,20)],20,1)
    assert len(clusters) == 2 and all(r['retained'] for r in rows)
    assert all(c['diameter_px'] == 0 for c in clusters)


def test_chain_medoid_is_original_and_reports_long_diameter():
    clusters, rows = cluster_candidates([point(7,0),point(9,15),point(20,30)],20,1)
    assert len(clusters) == 1
    assert clusters[0]['representative_index'] == 9
    assert clusters[0]['chained_beyond_threshold']
    assert clusters[0]['diameter_px'] == 30
    assert [r['index'] for r in rows if r['retained']] == [9]
    assert [r['distance_to_representative_px'] for r in rows] == [15,0,15]


@pytest.mark.parametrize('a,b,winner',[
    (point(1,0,residual=.1),point(2,1,residual=.01),2),
    (point(1,0,margin=1),point(2,1,margin=2),2),
    (point(10,0),point(2,1),2),
])
def test_medoid_ties_and_input_order(a,b,winner):
    expected = cluster_candidates([a,b],20,1)
    assert expected == cluster_candidates([b,a],20,1)
    assert expected[0][0]['representative_index'] == winner


def test_empty_input_and_scale():
    assert cluster_candidates([],20,.1) == ([],[])
    assert len(cluster_candidates([point(1,0),point(2,2)],20,.1)[0]) == 2
    assert len(cluster_candidates([point(1,0),point(2,1.99)],20,.1)[0]) == 1


def test_revalidation_rejects_fourth_tie_unequal_and_outside():
    geoms = {1:box(0,0,1,1),2:box(3,0,4,1),3:box(0,3,1,4),4:box(3,3,4,4)}
    records = [point(1,2,2),point(2,2,1.5),point(3,-1,2)]
    checked = revalidate(records,geoms,(0,4,0,4),.0001)
    assert not any(r['valid'] for r in checked)
    assert checked[-1]['rejection_reason'] == 'outside_interior_domain'


def test_revalidation_preserves_original_candidate_coordinates_and_index():
    geoms = {1:box(0,0,1,1),2:box(3,0,4,1),3:box(0,3,1,4)}
    candidate = point(73,2,2)
    result = revalidate([candidate],geoms,(0,4,0,4),.0001)[0]
    assert result['valid'] and result['index'] == 73
    assert (result['x_m'],result['y_m']) == (2,2)


def test_duplicate_indices_fail():
    with pytest.raises(ValueError,match='Duplicate'):
        cluster_candidates([point(1,0),point(1,1)],20,1)
