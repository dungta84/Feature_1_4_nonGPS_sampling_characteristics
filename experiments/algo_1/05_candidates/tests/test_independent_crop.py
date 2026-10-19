import numpy as np
import pytest
from gvd_uav.image_io import load_rgb, segment_rgb, SegmentationParams
from gvd_uav.canopy_regions import find_canopy_regions
from experiments.algorithm_1.common import ROOT, long_path, read_json
from experiments.algorithm_1.phase_05_candidates.code.hull_distance_candidates import union_candidates
SOURCE = "experiments/algorithm_1/testing/phase_07_matching/runs/trials/run_20261018_100519_969464/tau_60_R60/query_crop_001"
from experiments.algorithm_1.phase_05_candidates.code.filter_candidates import cluster_candidates, revalidate


@pytest.fixture(scope='module')
def detection():
    # Only RGB enters inference: reference candidate positions are not loaded.
    rgb=load_rgb(str(long_path(ROOT/SOURCE/'crop.png')))
    cfg=read_json(ROOT/'experiments/algorithm_1/phase_05_candidates/configs/lab_hull_edt.json')
    seg=segment_rgb(rgb,cfg['gsd_m_per_px'],SegmentationParams(**cfg['segmentation']))
    original=find_canopy_regions(seg.raster)
    hulls={k:g.convex_hull for k,g in original.geoms.items()}
    before={k:g.wkb for k,g in hulls.items()}
    raw,passes,_=union_candidates(hulls,seg.raster.extent(),.1)
    assert before=={k:g.wkb for k,g in hulls.items()}
    return rgb,seg,hulls,raw,passes


def test_crop_generated_valid_vertices(detection):
    rgb,seg,hulls,raw,passes=detection
    assert rgb.shape[:2]==(299,233)
    assert len(hulls)==7 and len(raw)==4
    checked=revalidate(raw,hulls,seg.raster.extent(),.001*.1)
    assert all(r['valid'] and r['outside_union'] and len(set(r['active_region_ids']))==3 for r in checked)
    assert all(r['tie_residual_m']/.1 <= .001 for r in raw)
    assert [p['union_count'] for p in passes]==[4,4,4]


def test_crop_clustering_explains_changed_medoid(detection):
    _,_,_,raw,_=detection
    clusters,assignments=cluster_candidates(raw,60,.1)
    assert [r['index'] for r in assignments if r['retained']]==[1,2,3]
    assert clusters[0]['member_indices']==[0,1]
    assert clusters[0]['representative_index']==1
    assert clusters[0]['diameter_px'] < 60
    assert all(r['x_m']==raw[r['index']]['x_m'] and r['y_m']==raw[r['index']]['y_m'] for r in assignments)


def test_crop_detection_repeatable(detection):
    _,seg,hulls,raw,_=detection
    repeated,_,_=union_candidates(hulls,seg.raster.extent(),.1)
    assert raw==repeated
    _,first=cluster_candidates(raw,60,.1)
    _,second=cluster_candidates(repeated,60,.1)
    assert first==second
