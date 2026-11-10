import json

import numpy as np
import pytest
import shapely
from shapely.geometry import Polygon, MultiPolygon, box

from experiments.trials.overlap_resolution.common import (Grid, prepare, export_geometries, load_geometries,
    labels_for_policy, pixel_cells, safe_output, HERE)
from experiments.trials.overlap_resolution.metrics import evaluate, family_report
from experiments.trials.overlap_resolution.multi_source_bfs import resolve as bfs
from experiments.trials.overlap_resolution.exact_edt import resolve as edt
from experiments.trials.overlap_resolution.synthetic import scene, benchmark_cases


@pytest.fixture(params=[bfs, edt], ids=["bfs", "edt"])
def resolver(request):
    return request.param


def check(prepared, resolver, band=2.):
    result = resolver(prepared, ambiguity_px=band)
    output = export_geometries(prepared, result.labels)
    metrics, rows, _ = evaluate(prepared, result.labels, result.ambiguous, output)
    assert metrics["passed"], metrics
    assert metrics["original_pixels_changed"] == 0
    assert metrics["original_canopy_loss_m2"] <= metrics["area_tolerance_m2"]
    assert metrics["remaining_vector_overlap_pairs"] == 0
    assert metrics["unauthorized_expansion_m2"] <= metrics["area_tolerance_m2"]
    assert output.keys() == prepared.originals.keys()
    for k,g in prepared.originals.items():
        assert g.difference(output[k]).area < 1e-9
    assert all(r["output_valid"] for r in rows)
    return result, output, metrics


def line_scene():
    originals = {9:box(0,0,1,1), 2:box(6,0,7,1)}
    return prepare(originals, {k:box(0,0,7,1) for k in originals}, gsd=1,
                   origin=(0,0), shape=(1,7))


@pytest.mark.parametrize("band,ambiguous", [(0,[3]),(1,[3]),(2,[2,3,4]),(None,[])])
def test_overlap_thresholds_and_sparse_id_tie(resolver, band, ambiguous):
    result, _, metrics = check(line_scene(), resolver, band)
    assert np.flatnonzero(result.ambiguous).tolist() == ambiguous
    assert result.labels[0,0] == 9 and result.labels[0,6] == 2
    if band is None:
        assert result.labels[0,3] == 2
        assert metrics["unassigned_vector_area_m2"] == pytest.approx(0)


def test_empty_family(resolver):
    result, outputs, metrics = check(prepare({}, {}, gsd=1), resolver)
    assert result.labels.shape == (0,0)
    assert outputs == {} and metrics["hull_union_retention"] == 1


def test_one_region(resolver):
    source = {91:box(1,1,2,2)}
    result, _, _ = check(prepare(source,{91:box(0,0,3,3)},gsd=1), resolver)
    assert np.all(result.labels == 91)


def test_disjoint_hulls(resolver):
    source = {1:box(0,0,2,2), 1000:box(4,0,6,2)}
    _, output, _ = check(prepare(source,source,gsd=1), resolver)
    assert all(output[k].equals(g) for k,g in source.items())


def test_original_inside_foreign_hull_is_locked(resolver):
    source = {1:box(0,0,1,1), 77:box(2,0,3,1)}
    prepared = prepare(source,{1:box(0,0,4,2),77:box(2,0,3,1)},gsd=1)
    result, output, _ = check(prepared,resolver)
    assert result.labels[1,2] == 77
    assert output[1].intersection(output[77]).area == pytest.approx(0)


def test_noncovering_nearest_label_cannot_win(resolver):
    source = {1:box(3,0,4,1), 8:box(0,0,1,1), 31:box(6,0,7,1)}
    hulls = {1:source[1], 8:box(0,0,7,2),31:box(0,0,7,2)}
    prepared = prepare(source,hulls,gsd=1)
    result,_,_=check(prepared,resolver,None)
    # Point above region 1 is closer to it, but its hull does not cover this pixel.
    assert result.labels[0,3] == 8
    assert result.best_distance_px[0,3] == pytest.approx(4 if resolver is bfs else np.sqrt(10))


@pytest.mark.parametrize("density",["none","moderate","dense"])
def test_synthetic_overlap_and_multipart(resolver,density):
    check(scene(size=48,regions=3,overlap=density),resolver)


def test_hole_is_preserved_in_original_geometry(resolver):
    donut=Polygon([(0,0),(6,0),(6,6),(0,6)],holes=[[(2,2),(4,2),(4,4),(2,4)]])
    prepared=prepare({1:donut,99:box(2.5,2.5,3.5,3.5)},
                     {1:donut.convex_hull,99:box(2.5,2.5,3.5,3.5)},gsd=.5)
    result,output,_=check(prepared,resolver)
    assert output[1].intersection(output[99]).area < 1e-9
    assert np.array_equal(result.labels[prepared.original_labels>0],prepared.original_labels[prepared.original_labels>0])


def test_subpixel_original_component_is_restored(resolver):
    source=MultiPolygon([box(0,0,1,1),box(2.1,.1,2.2,.2)])
    prepared=prepare({5:source},{5:source.convex_hull},gsd=1)
    _,output,_=check(prepared,resolver)
    assert source.difference(output[5]).area == pytest.approx(0)


def test_shared_original_boundary_accepted(resolver):
    source={1:box(0,0,1,2),2:box(1,0,2,2)}
    _,output,_=check(prepare(source,source,gsd=1),resolver)
    report=family_report(output)
    assert report["touching_pairs"]==1 and report["overlapping_pairs"]==0


def test_seedless_region_rejected():
    with pytest.raises(ValueError,match="decrease gsd"):
        prepare({1:box(.1,.1,.2,.2)},{1:box(0,0,2,2)},gsd=1)


@pytest.mark.parametrize("source,hulls,match",[
    ({1:box(0,0,1,1)},{2:box(0,0,1,1)},"IDs"),
    ({0:box(0,0,1,1)},{0:box(0,0,1,1)},"IDs"),
    ({True:box(0,0,1,1)},{True:box(0,0,1,1)},"IDs"),
    ({1:box(0,0,2,2),2:box(1,1,3,3)},{1:box(0,0,2,2),2:box(1,1,3,3)},"overlap"),
    ({1:box(0,0,2,2)},{1:box(0,0,1,1)},"outside"),
    ({1:Polygon([(0,0),(2,2),(0,2),(2,0)])},{1:box(0,0,2,2)},"invalid"),
    ({1:box(0,0,1,1)},{1:Polygon([(0,0),(3,0),(1,1),(3,3),(0,3)])},"convex"),
])
def test_invalid_family(source,hulls,match):
    with pytest.raises(ValueError,match=match): prepare(source,hulls,gsd=1)


@pytest.mark.parametrize("gsd",[0,-1,np.nan,np.inf,True])
def test_invalid_gsd(gsd):
    with pytest.raises(ValueError): prepare({}, {}, gsd=gsd)


def test_grid_origin_and_pixel_box_arithmetic():
    grid=Grid((2,3),(-2.,7.),.1)
    x,y=grid.centers([0,1],[0,2])
    assert x==pytest.approx([-1.95,-1.75])
    assert y==pytest.approx([7.15,7.05])
    mask=np.array([[1,1,0],[0,1,1]],bool)
    geometry=pixel_cells(mask,grid)
    assert geometry.area==pytest.approx(.04)
    assert geometry.is_valid


def test_explicit_domain_and_size_validation():
    source={1:box(0,0,2,2)}
    with pytest.raises(ValueError,match="cover"):
        prepare(source,source,gsd=1,origin=(0,0),shape=(1,1))
    with pytest.raises(ValueError,match="max_pixels"):
        prepare(source,source,gsd=.01,max_pixels=100)
    with pytest.raises(ValueError,match="together"):
        prepare(source,source,origin=(0,0))


def test_geojson_ids_and_duplicate_validation(tmp_path):
    features=[dict(type="Feature",properties=dict(region_id=5),geometry=shapely.geometry.mapping(box(0,0,1,1)))]
    path=tmp_path/"inputs.geojson"
    path.write_text(json.dumps(dict(type="FeatureCollection",features=features)))
    assert list(load_geometries(path))==[5]
    path.write_text(json.dumps(dict(type="FeatureCollection",features=features*2)))
    with pytest.raises(ValueError,match="duplicate"): load_geometries(path)


def test_output_path_guard_and_overwrite(tmp_path):
    with pytest.raises(ValueError,match="below"): safe_output(HERE.parent/"forbidden",create=True)
    path=tmp_path/"fresh"
    safe_output(path,create=True)
    with pytest.raises(FileExistsError): safe_output(path,create=True)


def test_all_benchmark_fixtures_valid():
    for _,config in benchmark_cases():
        prepared=scene(**config)
        assert len(prepared.windows)==config["regions"]


@pytest.mark.parametrize("band",[-1,np.nan,np.inf,True])
def test_invalid_policy(resolver,band):
    with pytest.raises(ValueError): resolver(line_scene(),ambiguity_px=band)


def test_vector_loss_budget_is_separate_from_original_loss(resolver):
    _,_,metrics=check(line_scene(),resolver,2)
    assert metrics["original_canopy_loss_m2"]==pytest.approx(0)
    assert metrics["ambiguous_expansion_loss_m2"]==pytest.approx(3)
    assert metrics["unassigned_vector_area_m2"]==pytest.approx(
        metrics["ambiguous_expansion_loss_m2"]+metrics["rasterization_loss_m2"]+metrics["assignment_boundary_loss_m2"])


def test_rasterization_and_boundary_clipping_losses(resolver):
    source={1:box(.1,.1,.9,.9)}
    hull={1:Polygon([(0,0),(4,0),(0,4)])}
    _,_,metrics=check(prepare(source,hull,gsd=1),resolver,None)
    assert metrics["original_canopy_loss_m2"] < 1e-9
    assert metrics["rasterization_loss_m2"] >= 0


def test_metrics_reject_corrupt_ownership(resolver):
    prepared=line_scene(); result=resolver(prepared)
    outputs=export_geometries(prepared,result.labels)
    bad=result.labels.copy(); bad[0,0]=123456
    report,_,_=evaluate(prepared,bad,result.ambiguous,outputs)
    assert not report["passed"] and report["invalid_owner_pixels"]==1


@pytest.mark.parametrize("seed",range(5))
def test_candidate_ranking_and_policy_against_brute_force(resolver,seed):
    rng=np.random.default_rng(seed)
    positions=rng.choice(63,size=4,replace=False)
    originals,hulls={},{}
    for ident,index in zip((3,19,101,9001),positions):
        row,col=divmod(int(index),9)
        originals[ident]=box(col,6-row,col+1,7-row)
        left=int(rng.integers(0,col+1)); right=int(rng.integers(col+1,10))
        bottom=int(rng.integers(0,7-row)); top=int(rng.integers(7-row,8))
        hulls[ident]=box(left,bottom,right,top)
    prepared=prepare(originals,hulls,gsd=1,origin=(0,0),shape=(7,9))
    result,_,_=check(prepared,resolver)
    for row,col in np.ndindex(prepared.grid.shape):
        x,y=prepared.grid.centers(row,col)
        point=shapely.Point(x,y)
        candidates=[]
        for ident,source in originals.items():
            if hulls[ident].covers(point):
                seeds=np.argwhere(prepared.original_labels==ident)
                offsets=seeds-np.array([row,col])
                distance=(np.min(np.abs(offsets).sum(axis=1)) if resolver is bfs
                          else np.sqrt(np.min((offsets**2).sum(axis=1))))
                candidates.append((distance,ident))
        candidates.sort()
        if candidates:
            assert result.best_ids[row,col]==candidates[0][1]
            assert result.best_distance_px[row,col]==pytest.approx(candidates[0][0])
            if len(candidates)>1:
                assert result.second_distance_px[row,col]==pytest.approx(candidates[1][0])
        expected=int(prepared.original_labels[row,col])
        if expected==0 and candidates:
            expected=0 if len(candidates)>1 and candidates[1][0]-candidates[0][0]<=2+1e-10 else candidates[0][1]
        assert result.labels[row,col]==expected


def test_metrics_detect_vector_overlap(resolver):
    prepared=line_scene(); result=resolver(prepared)
    corrupt={9:prepared.hulls[9],2:prepared.originals[2]}
    report,_,_=evaluate(prepared,result.labels,result.ambiguous,corrupt)
    assert not report["passed"] and report["remaining_vector_overlap_pairs"]==1
