"""Experimental Lab/Otsu crowns -> hulls -> existing EDT -> CGAL candidates.

Run as a module from the repository root; production algorithms are unchanged.
"""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
import numpy as np
import shapely

from gvd_uav.image_io import load_rgb, segment_rgb, SegmentationParams
from gvd_uav.canopy_regions import find_canopy_regions
from gvd_uav.data_types import Region
from gvd_uav.voronoi_wrapper import region_voronoi_vertices
from experiments.overlap_resolution.common import prepare, export_geometries, geojson
from experiments.overlap_resolution.exact_edt.implementation import resolve
from experiments.overlap_resolution.metrics import evaluate, family_report

ROOT = Path(__file__).resolve().parents[4]


def to_regions(geometries):
    regions = []
    for ident, geom in sorted(geometries.items()):
        rings, holes = [], []
        for part in shapely.get_parts(geom):
            if part.geom_type != "Polygon":
                raise ValueError(f"Nonpolygonal region {ident}")
            for ring, hole in [(part.exterior, False), *[(r, True) for r in part.interiors]]:
                rings.append(np.asarray(ring.coords)[:-1])
                holes.append(hole)
        regions.append(Region(ident, rings, holes))
    return regions


def validate_vertices(gvd, geometries, extent, tolerance):
    ids = sorted(geometries)
    geoms = np.array([geometries[k] for k in ids], dtype=object)
    records = []
    for i, xy in enumerate(gvd.vertices):
        x, y = map(float, xy)
        if not (extent[0] < x < extent[1] and extent[2] < y < extent[3]):
            continue
        point = shapely.Point(x, y)
        distances = shapely.distance(geoms, point)
        active = list(map(int, gvd.regions[i]))
        triple = np.array([distances[ids.index(k)] for k in active])
        others = [distances[j] for j, k in enumerate(ids) if k not in active]
        residual = float(np.ptp(triple))
        margin = float(min(others) - max(triple)) if others else float("inf")
        outside = not any(g.covers(point) for g in geoms)
        valid = len(set(active)) == 3 and outside and residual <= tolerance and margin > tolerance
        records.append(dict(index=i, x_m=x, y_m=y, active_region_ids=active,
                            rho_m=float(np.mean(triple)), tie_residual_m=residual,
                            fourth_site_margin_m=margin, outside_union=outside, valid=bool(valid)))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).parents[1]/"configs/lab_hull_edt.json")
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    run = ROOT/"experiments/algorithm_1/testing/phase_05_candidates/runs/trials"/(
        "run_"+datetime.now(timezone(timedelta(hours=7))).strftime("%Y%m%d_%H%M%S_%f")+"_lab_hull_edt")
    run.mkdir(parents=True, exist_ok=False)
    for name in ("figures", "geometry", "metrics", "logs"):
        (run/name).mkdir()
    (run/"logs/command.json").write_text(json.dumps(dict(interpreter=sys.executable,
        argv=sys.argv, cwd=str(Path.cwd())), indent=2)+"\n", encoding="utf-8")
    def save(path, value):
        (run/path).write_text(json.dumps(value, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    started = time.perf_counter()
    image = ROOT/cfg["image"]
    rgb = load_rgb(str(image))
    gsd = cfg["gsd_m_per_px"]
    params = SegmentationParams(**cfg["segmentation"])
    seg = segment_rgb(rgb, gsd, params)
    original = find_canopy_regions(seg.raster)
    hulls = {k: g.convex_hull for k, g in original.geoms.items()}
    prepared = prepare(original.geoms, hulls, gsd=gsd, origin=seg.raster.origin, shape=rgb.shape[:2])
    result = resolve(prepared, ambiguity_px=cfg["ambiguity_px"])
    resolved = export_geometries(prepared, result.labels)
    edt_report, rows, _ = evaluate(prepared, result.labels, result.ambiguous, resolved)
    assert edt_report["passed"], edt_report
    # EDT removes area overlaps but can leave touching closed polygon boundaries.
    # Explicit small inward offset permits the existing disjoint-ring CGAL contract.
    offset = cfg["handoff_inset_px"]*gsd
    handoff = {k: g.buffer(-offset, join_style="mitre").simplify(0) for k, g in resolved.items()}
    assert all(not g.is_empty and g.is_valid for g in handoff.values())
    handoff_family = family_report(handoff)
    assert handoff_family["overlapping_pairs"] == handoff_family["touching_pairs"] == 0
    stages = {"original": original.geoms, "hulls": hulls, "edt": resolved, "handoff": handoff}
    for name, geoms in stages.items():
        save(f"geometry/{name}.geojson", geojson(geoms, algorithm=name))
    np.savez_compressed(run/"geometry/labels.npz", original_labels=seg.raster.labels,
                        separated_labels=original.labels, edt_labels=result.labels, ambiguous=result.ambiguous)
    print(f"{run}\nCGAL: {len(handoff)} regions", flush=True)
    gvd = region_voronoi_vertices(to_regions(handoff), bbox=seg.raster.extent())
    tol = cfg["tie_tolerance_px"]*gsd
    records = validate_vertices(gvd, handoff, seg.raster.extent(), tol)
    save("metrics/candidates.json", records)
    valid = [r for r in records if r["valid"]]
    assert valid, "No independently validated candidate"
    save("geometry/candidates.geojson", dict(type="FeatureCollection", features=[dict(
        type="Feature", properties=r, geometry=dict(type="Point", coordinates=[r["x_m"], r["y_m"]])) for r in valid]))
    reports = {name: dict(family_report(geoms), convex_regions=sum(
        g.symmetric_difference(g.convex_hull).area <= 1e-9 for g in geoms.values()),
        total_vertices=sum(len(r) for reg in to_regions(geoms) for r in reg.rings)) for name, geoms in stages.items()}
    summary = dict(config=cfg, segmentation_parameters=asdict(params), image_sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                   image_shape=list(rgb.shape), otsu_threshold=seg.veg_threshold,
                   canopy_pixels_without_label=int(np.count_nonzero(seg.canopy & (seg.raster.labels == 0))),
                   stages=reports, edt_validation=edt_report, per_region_edt=rows,
                   handoff_inset_m=offset, handoff_area_removed_m2=sum(resolved[k].area-handoff[k].area for k in resolved),
                   native_vertices=len(gvd), in_domain_vertices=len(records), validated_candidates=len(valid),
                   rejected_candidates=len(records)-len(valid), max_tie_residual_m=max(r["tie_residual_m"] for r in valid),
                   elapsed_seconds=time.perf_counter()-started, candidate_validation_tolerance_m=tol)
    save("metrics/summary.json", summary)
    h, w = rgb.shape[:2]
    def draw(ax, geoms, points=False):
        ax.imshow(rgb, extent=(0, w*gsd, 0, h*gsd))
        lines = [ring for region in to_regions(geoms) for ring in region.rings]
        ax.add_collection(LineCollection([np.vstack([r, r[0]]) for r in lines], colors="#ffff00", linewidths=.5))
        if points:
            xy = np.array([[r["x_m"], r["y_m"]] for r in valid])
            ax.scatter(*xy.T, c="#ff2525", s=13, edgecolors="white", linewidths=.4, label=f"{len(valid)} validated vertices")
            ax.legend(loc="lower right")
        ax.set(xlim=(0,w*gsd), ylim=(0,h*gsd), aspect="equal")
        ax.axis("off")
    fig, axes = plt.subplots(1, 4, figsize=(22, 8), constrained_layout=True)
    for ax, (name, geoms), title in zip(axes, stages.items(), ["Lab/Otsu + crowns", "Convex hull", "EDT overlap resolution", "CGAL order-three vertices"]):
        draw(ax, geoms, name == "handoff")
        ax.set_title(f"{title}\n{len(geoms)} regions; {reports[name]['convex_regions']} convex")
    fig.savefig(run/"figures/pipeline_comparison.png", dpi=170)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(10, 12), constrained_layout=True)
    draw(ax, handoff, True)
    ax.set_title("Lab/Otsu crowns -> hull -> EDT -> Voronoi candidates")
    fig.savefig(run/"figures/voronoi_candidates.png", dpi=180)
    plt.close(fig)
    text = f"""# Lab/Otsu crowns → convex hull → EDT → Voronoi

Regions: {len(hulls)}. Hull overlap pairs: {reports['hulls']['overlapping_pairs']}.
EDT overlap pairs: {reports['edt']['overlapping_pairs']}; touching pairs: {reports['edt']['touching_pairs']}.
Convex regions after EDT: {reports['edt']['convex_regions']}/{len(hulls)}.
Validated interior candidates: {len(valid)}; rejected: {len(records)-len(valid)}.
Maximum tie residual: {summary['max_tie_residual_m']:.9g} m; tolerance: {tol} m.

EDT is exact distance to original raster seed centers, restricted to each hull;
original vector regions are preserved during EDT. Expansion ambiguity threshold: {cfg['ambiguity_px']} px.
CGAL handoff applies a separate inward offset of {cfg['handoff_inset_px']} px ({offset} m)
to all EDT regions to remove touching boundaries. Removed area: {summary['handoff_area_removed_m2']:.9g} m².
Candidates use distances to these final polygonal sets, with original IDs.
Convexity is not guaranteed after EDT; hulls are not taken again.

GSD {gsd} m/px is assumed, not measured. Lab crowns leave
{summary['canopy_pixels_without_label']} canopy pixels without labels before separation (known legacy limitation).
This is an experimental geometry preview, not full Algorithm 1 compliance or a flight accuracy result.
No descriptor, riverbank candidate or localization is computed.

![Pipeline](figures/pipeline_comparison.png)
![Candidates](figures/voronoi_candidates.png)
"""
    (run/"summary.md").write_text(text, encoding="utf-8")
    print(f"Validated candidates: {len(valid)}; summary: {run/'summary.md'}", flush=True)
    return run


if __name__ == "__main__":
    main()
