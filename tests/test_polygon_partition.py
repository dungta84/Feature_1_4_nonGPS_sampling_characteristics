"""Step B correctness: known sets, failures, independent coverage and artifacts."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from gvd_uav.polygon_partition import (ALGORITHMS, DEFAULT_GEOJSON, benchmark_polygon,
                                      partition_geojson, partition_polygon, run_partition,
                                      verify_partition)

ROOT=Path(__file__).resolve().parents[1]
TRIANGLE=[[0,0],[3,0],[0,2]]
RECTANGLE=[[0,0],[3,0],[3,2],[0,2]]
L=[[0,0],[3,0],[3,1],[1,1],[1,3],[0,3]]
U=[[0,0],[3,0],[3,3],[2,3],[2,1],[1,1],[1,3],[0,3]]
NECK=[[0,0],[2,0],[2,.9],[4,.9],[4,0],[6,0],[6,2],[4,2],[4,1.1],[2,1.1],[2,2],[0,2]]


def collection(vertices=L,ident=42):
    return dict(type="FeatureCollection",features=[dict(type="Feature",properties=dict(region_id=ident),
            geometry=dict(type="Polygon",coordinates=[vertices+[vertices[0]]]))])


@pytest.mark.parametrize("algorithm",ALGORITHMS)
@pytest.mark.parametrize("vertices,convex,area",[(TRIANGLE,True,3),(RECTANGLE,True,6),
    (L,False,5),(U,False,7),(NECK,False,8.4),
    ([[0,0],[1,0],[3,0],[3,2],[0,2]],True,6),
    ([[0,0],[1e-8,0],[0,1e-8]],True,5e-17)],ids=["triangle","rectangle","L","U","neck","collinear","tiny"])
@pytest.mark.parametrize("closed,reverse",[(False,False),(True,False),(False,True),(True,True)])
def test_known_geometry(vertices,convex,area,closed,reverse,algorithm):
    ring=copy.deepcopy(vertices[::-1] if reverse else vertices)
    if closed: ring.append(copy.deepcopy(ring[0]))
    original=copy.deepcopy(ring)
    result=partition_polygon(ring,region_id=42,algorithm=algorithm)
    assert result["is_partition_valid"],result
    assert result["cgal_partition_valid"] and result["exact_area_preserved"] and result["no_new_vertices"]
    assert result["is_convex"] is convex
    assert result["area"] == pytest.approx(area,rel=1e-12,abs=0.)
    assert len(result["pieces"]) == 1 if convex else len(result["pieces"]) > 1
    assert ring == original
    if convex:
        normalized=ring[:-1] if closed else ring
        if reverse: normalized=normalized[::-1]
        assert result["pieces"][0]["vertices"] == normalized
    for i,piece in enumerate(result["pieces"],1):
        assert piece["parent_region_id"] == 42 and piece["piece_id"] == i
        assert piece["area"] > 0
    again=partition_polygon(ring,region_id=42,algorithm=algorithm)
    assert result["pieces"] == again["pieces"]


@pytest.mark.parametrize("algorithm",ALGORITHMS)
@pytest.mark.parametrize("vertices,status",[([],"invalid_insufficient_vertices"),
    ([[0,0],[1,0]],"invalid_insufficient_vertices"),
    ([[0,0],[1,0],[2,0]],"invalid_degenerate"),
    ([[0,0],[3,3],[0,2],[2,0]],"invalid_not_simple"),
    ([[0,0],[2,0],[2,0],[0,2]],"invalid_repeated_vertices"),
    ([[0,0],[float("nan"),0],[0,1]],"invalid_nonfinite_coordinates"),
    ([[0,0],[float("inf"),0],[0,1]],"invalid_nonfinite_coordinates"),
    ([[0,0,1],[1,0,1],[0,1,1]],"invalid_coordinates")])
def test_invalid_input_not_repaired(vertices,status,algorithm):
    r=partition_polygon(vertices,algorithm=algorithm)
    assert not r["is_partition_valid"] and not r["pieces"]
    assert r["validation_status"] == status


@pytest.mark.parametrize("algorithm",ALGORITHMS)
@pytest.mark.parametrize("kind",["hole","multi","unclosed","duplicate_id","bad_id"])
def test_geojson_contract(kind,algorithm):
    doc=collection()
    feature=doc["features"][0]
    statuses={"hole":"unsupported_holes","multi":"unsupported_multi_components",
              "unclosed":"invalid_ring_not_closed","duplicate_id":"invalid_region_id","bad_id":"invalid_region_id"}
    if kind=="hole": feature["geometry"]["coordinates"].append(TRIANGLE+[TRIANGLE[0]])
    elif kind=="multi": feature["geometry"]=dict(type="MultiPolygon",coordinates=[feature["geometry"]["coordinates"]])
    elif kind=="unclosed": feature["geometry"]["coordinates"][0].pop()
    elif kind=="duplicate_id": doc["features"].append(copy.deepcopy(feature))
    else: feature["properties"]["region_id"]="42"
    original=copy.deepcopy(doc)
    rows=partition_geojson(doc,algorithm=algorithm)
    assert all(not r["is_partition_valid"] and not r["pieces"] and r["validation_status"]==statuses[kind] for r in rows)
    assert doc == original


def test_independent_validator_detects_same_area_wrong_partition():
    # Same total area, but a gap and overlap: area equality alone cannot pass.
    pieces=[dict(vertices=RECTANGLE),dict(vertices=RECTANGLE)]
    r=verify_partition([[0,0],[6,0],[6,2],[0,2]],pieces)
    assert not r["independent_valid"]
    assert r["area_sum_error"] == 0
    assert r["overlap_area"] > 0 and r["symmetric_difference_area"] > 0


@pytest.mark.parametrize("algorithm",ALGORITHMS)
def test_all_real_crowns(algorithm):
    before=DEFAULT_GEOJSON.read_bytes()
    document=json.loads(before)
    rows=partition_geojson(document,algorithm=algorithm)
    assert len(rows)==106 and [r["region_id"] for r in rows]==list(range(1,107))
    assert all(r["is_partition_valid"] for r in rows),[(r["region_id"],r["partition_status"],r["reason"]) for r in rows if not r["is_partition_valid"]]
    assert sum(r["n_vertices"] for r in rows)==8205
    assert DEFAULT_GEOJSON.read_bytes()==before


def test_exact_output_subdivision_for_greene_t_junction():
    doc=json.loads(DEFAULT_GEOJSON.read_bytes())
    result=partition_geojson(doc,region_ids=[47])[0]
    assert result["is_partition_valid"] and result["cgal_partition_valid"]
    assert not result["raw_cgal_partition_valid"]
    assert result["output_boundary_vertices_inserted"]==1
    assert result["no_new_vertices"] and result["exact_area_preserved"]
    assert result["boundary_discrepancy"]==0


@pytest.mark.parametrize("algorithm",ALGORITHMS)
@pytest.mark.parametrize("feature_index",range(26))
def test_constructed_scaling_geometry(feature_index,algorithm):
    path=ROOT/"tests/fixtures/partition/partition_cases.geojson"
    feature=json.loads(path.read_bytes())["features"][feature_index]
    props=feature["properties"]
    result=partition_polygon(feature["geometry"]["coordinates"][0],region_id=props["region_id"],algorithm=algorithm)
    assert result["is_partition_valid"],(props,result["reason"])
    assert result["n_vertices"]==props["n_vertices"]
    assert result["is_convex"] is False and props["expected_is_convex"] is False
    expected_reflex=(props["n_vertices"]//2 if props["family"]=="alternating_star"
                     else (props["n_vertices"]-4)//2 if "sawtooth" in props["family"]
                     else 1 if props["family"]=="L_demo" else 2)
    assert result["n_reflex_vertices"]==expected_reflex


def test_fixture_generator_reproducible(tmp_path):
    source=ROOT/"tests/fixtures/partition/partition_cases.geojson"
    target=tmp_path/"generated.geojson"
    subprocess.run([sys.executable,"-B",str(ROOT/"experiments/trials/convex_partition/code/generate_partition_fixtures.py"),
                    "--out",str(target)],check=True,capture_output=True)
    assert source.read_bytes()==target.read_bytes()


@pytest.mark.parametrize("algorithm",ALGORITHMS)
def test_twenty_convex_controls_remain_one_piece(algorithm):
    path=ROOT/"tests/fixtures/convexity/synthetic_convex_polygons.geojson"
    original=path.read_bytes()
    rows=partition_geojson(json.loads(original),algorithm=algorithm)
    assert len(rows)==20 and all(r["is_partition_valid"] and len(r["pieces"])==1 for r in rows)
    assert path.read_bytes()==original


@pytest.mark.parametrize("algorithm",ALGORITHMS)
def test_benchmark_isolated_and_positive(algorithm):
    result=benchmark_polygon(U,algorithm=algorithm,warmups=1,samples=3,min_sample_ms=1)
    assert len(result["samples_us"])==3
    assert result["median_us"]>0 and result["p90_us"]>=result["median_us"]
    assert min(result["samples_us"])*result["iterations_per_sample"]>=1000
    assert result["n_pieces"]==len(partition_polygon(U,algorithm=algorithm)["pieces"])


def test_selection_and_configuration():
    with pytest.raises(ValueError): partition_geojson(collection(),region_ids=[999])
    with pytest.raises(ValueError): partition_geojson(collection(),region_ids=[True])
    with pytest.raises(ValueError): partition_polygon(L,algorithm="optimal")
    with pytest.raises(ValueError): benchmark_polygon(L,samples=0)
    with pytest.raises(ValueError): benchmark_polygon(L,min_sample_ms=float("nan"))


def test_artifacts_and_overwrite_protection(tmp_path):
    source=tmp_path/"L.geojson";source.write_text(json.dumps(collection()))
    out=tmp_path/"fresh"
    summary=run_partition(source,out,samples=0)
    assert summary["counts"]["successful_partitions"]==1
    exported=json.loads((out/"geometry/convex_pieces.geojson").read_text())
    assert len(exported["features"])==summary["counts"]["total_pieces"]
    assert all(f["properties"]["parent_region_id"]==42 for f in exported["features"])
    assert (out/"figures/04_before_after_comparison.png").exists()
    hashes={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob("*") if p.is_file()}
    with pytest.raises(FileExistsError): run_partition(source,out,samples=0)
    assert all(hashlib.sha256(p.read_bytes()).hexdigest()==sha for p,sha in hashes.items())


def test_cli_both_and_failure_exit(tmp_path):
    source=tmp_path/"input.geojson";source.write_text(json.dumps(collection()))
    base=[sys.executable,"-B","-m","gvd_uav.polygon_partition","--geojson",str(source),"--samples","0","--algorithm","both"]
    out=tmp_path/"cli"
    result=subprocess.run(base+["--out",str(out)],capture_output=True,text=True)
    assert result.returncode==0,result.stdout+result.stderr
    assert all((out/a/"metrics/partition_summary.json").exists() for a in ALGORITHMS)
    again=subprocess.run(base+["--out",str(out)],capture_output=True,text=True)
    assert again.returncode==2 and "refusing to overwrite" in again.stdout
    doc=collection();doc["features"][0]["geometry"]["coordinates"].append(TRIANGLE)
    source.write_text(json.dumps(doc))
    failed=subprocess.run(base+["--out",str(tmp_path/"unsupported")],capture_output=True,text=True)
    assert failed.returncode==1,failed.stdout+failed.stderr
