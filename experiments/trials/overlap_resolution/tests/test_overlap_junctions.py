import numpy as np
import pytest
from shapely.geometry import box

from experiments.trials.overlap_resolution.common import Grid, prepare
from experiments.trials.overlap_resolution.junctions import local_junctions, match_junctions, exterior_ties


def test_three_region_junction_cluster_and_sparse_identity():
    labels=np.ones((7,7),np.int64)*11
    labels[:,4:]=97; labels[4:,4:]=3001
    grid=Grid(labels.shape,(0,0),1)
    result=local_junctions(labels,grid)
    assert len(result["triple"])==1
    assert result["triple"][0]["region_ids"]==[11,97,3001]
    assert result["higher_order"]==[]


def test_four_region_contact_is_separate():
    labels=np.array([[1,1,2,2],[1,1,2,2],[3,3,4,4],[3,3,4,4]])
    result=local_junctions(labels,Grid(labels.shape,(0,0),1))
    assert result["higher_order"]
    assert all(r["region_ids"]==[1,2,3,4] for r in result["higher_order"])


def test_background_is_not_a_region():
    labels=np.array([[1,1,0],[1,0,2],[0,2,2]])
    assert local_junctions(labels,Grid(labels.shape,(0,0),1))["triple"]==[]


def test_matching_uses_identity_radius_and_one_to_one():
    def rec(x,ids=[1,2,3]): return dict(region_ids=ids,x_m=x,y_m=0)
    before=[rec(0),rec(10)]
    after=[rec(1),rec(1.5),rec(10,[1,2,4])]
    report=match_junctions(before,after,radius_m=2)
    assert report["matched_count"]==1
    assert report["lost_count"]==1 and report["new_count"]==2
    assert report["matches"][0]["displacement_m"]==pytest.approx(1)


def test_no_match_is_not_reported_as_perfect_retention():
    assert match_junctions([],[],radius_m=1)["retention"] is None


def test_exterior_ties_are_checked_against_continuous_regions():
    originals={1:box(0,0,1,1),7:box(8,0,9,1),22:box(4,8,5,9)}
    prepared=prepare(originals,originals,gsd=1,origin=(0,0),shape=(9,9))
    result=exterior_ties(prepared.original_labels,prepared.grid,originals,tie_px=2)
    assert result["triple"]
    assert result["continuous_verified_count"]>=1
    assert all(r["region_ids"]==[1,7,22] for r in result["triple"])


def test_exterior_ties_need_three_distinct_regions():
    originals={1:box(0,0,1,1)}
    prepared=prepare(originals,originals,gsd=1)
    assert exterior_ties(prepared.original_labels,prepared.grid,originals)["triple"]==[]
