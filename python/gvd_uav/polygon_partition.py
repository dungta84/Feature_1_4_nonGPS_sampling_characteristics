"""Task02 Step B: exact CGAL partitioning, independent checks and fresh outputs.

Greene is the primary O(n log n) geometric-operation backend. Hertel-Mehlhorn
is a comparison backend, not an O(n log n) whole-call claim. Original regions
and their IDs remain the sites; pieces never enter the Voronoi engine here.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

from . import _gvd_engine
from .polygon_convexity import DEFAULT_GEOJSON, DEFAULT_IMAGE, DOMAIN, LABEL_COLORS, classify_geojson

ALGORITHMS = ("greene", "hertel_mehlhorn")
AREA_ABS_TOL = 1e-9
AREA_REL_TOL = 1e-10
BOUNDARY_TOL = 1e-8
TINY_PIECE_FRACTION = 1e-3
DEMO_IDS = (27, 64, 97, 90, 88, 2, 8)
CGAL_MANUAL = "https://doc.cgal.org/latest/Partition_2/index.html"
CGAL_REFERENCE = "https://doc.cgal.org/latest/Partition_2/group__PkgPartition2Ref.html"


def _algorithm(algorithm):
    if algorithm not in ALGORITHMS:
        raise ValueError(f"algorithm must be one of {ALGORITHMS}")


def _array(vertices):
    array = np.asarray(vertices)
    if array.ndim == 1 and array.size == 0:
        array = np.empty((0, 2), dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 2 or array.dtype.kind not in "iuf":
        raise ValueError("coordinates must be a numeric (N,2) array")
    return np.ascontiguousarray(array, dtype=np.float64)


def verify_partition(vertices, pieces):
    """GEOS checks set coverage; CGAL remains the exact geometry authority.

    overlap_area is excess multiplicity area: sum(piece areas)-union area.
    No snapping, buffering or repair is performed. Units are supplied metres.
    """
    original = Polygon(vertices)
    polygons = [Polygon(p["vertices"]) for p in pieces]
    tolerance = max(AREA_ABS_TOL, AREA_REL_TOL * original.area)
    if not original.is_valid or original.is_empty or not polygons:
        return dict(independent_valid=False, independent_reason="invalid or empty verification geometry")
    if any(not p.is_valid or p.is_empty or p.area <= 0 for p in polygons):
        return dict(independent_valid=False, independent_reason="invalid or empty piece")
    union = unary_union(polygons)
    area_sum = sum(p.area for p in polygons)
    difference = original.symmetric_difference(union).area
    overlap = max(0.0, area_sum - union.area)
    area_error = abs(area_sum - original.area)
    boundary_error = original.boundary.hausdorff_distance(union.boundary)
    return dict(independent_valid=bool(difference <= tolerance and overlap <= tolerance
                                      and area_error <= tolerance and boundary_error <= BOUNDARY_TOL),
                independent_reason="", symmetric_difference_area=difference,
                overlap_area=overlap, area_sum_error=area_error,
                boundary_discrepancy=boundary_error, area_tolerance=tolerance,
                boundary_tolerance=BOUNDARY_TOL)


def _finish(record, vertices, region_id):
    record["region_id"] = region_id
    record["is_partition_valid"] = False
    for index, piece in enumerate(record["pieces"], 1):
        piece.update(parent_region_id=region_id, piece_id=index,
                     display_id=f"{region_id}.{index}", is_convex=True)
    if record["partition_status"] not in ("partitioned", "unchanged_convex"):
        return record
    start = time.perf_counter()
    try:
        record.update(verify_partition(vertices, record["pieces"]))
    except Exception as exc:
        record.update(independent_valid=False, independent_reason=str(exc))
    record["independent_verification_ms"] = (time.perf_counter() - start) * 1000
    record["is_partition_valid"] = bool(record["cgal_partition_valid"]
                                        and record["exact_area_preserved"]
                                        and record["no_new_vertices"]
                                        and record["independent_valid"])
    if not record["is_partition_valid"]:
        record.update(partition_status="independent_verification_failed",
                      reason=record.get("independent_reason") or "independent set checks failed")
    else:
        areas = np.asarray([p["area"] for p in record["pieces"]])
        record.update(n_pieces=len(areas), minimum_piece_area=float(areas.min()),
                      median_piece_area=float(np.median(areas)), maximum_piece_area=float(areas.max()),
                      minimum_piece_area_fraction=float(areas.min() / record["area"]),
                      tiny_piece_count=int(np.count_nonzero(areas < TINY_PIECE_FRACTION * record["area"])))
    return record


def partition_polygon(vertices, *, region_id=0, algorithm="greene"):
    """One copied ring, with native validation and explicit failure records."""
    _algorithm(algorithm)
    try:
        array = _array(vertices)
    except (TypeError, ValueError, OverflowError) as exc:
        return dict(region_id=region_id, algorithm=algorithm, is_valid=False,
                    is_partition_valid=False, validation_status="invalid_coordinates",
                    partition_status="invalid_input", reason=str(exc), pieces=[])
    start = time.perf_counter()
    result = dict(_gvd_engine.partition_polygon(array, algorithm))
    result["native_call_wall_us"] = (time.perf_counter() - start) * 1e6
    # Residual contains array/list conversion, bookkeeping and uninstrumented
    # native work; it is an estimate, not a pure binding microbenchmark.
    instrumented = sum(result.get(k, 0) or 0 for k in (
        "validation_time_us", "convexity_time_us", "preparation_time_us",
        "partition_time_us", "verification_time_us", "native_export_time_us"))
    result["binding_and_uninstrumented_us"] = max(0., result["native_call_wall_us"] - instrumented)
    return _finish(result, array, region_id)


def partition_geojson(document, *, algorithm="greene", region_ids=None):
    """Retain Step A's GeoJSON identity/topology rules, including error rows.

    The native partition API validates again for safe direct binding calls.
    This duplicated first-pass validation is outside the partition-only timer.
    """
    _algorithm(algorithm)
    classified = classify_geojson(document)
    requested = None if region_ids is None else list(region_ids)
    if requested is not None:
        if not requested or any(type(i) is not int for i in requested):
            raise ValueError("region_ids must contain integers")
    selected = None if requested is None else set(requested)
    if selected is not None:
        missing = selected - {r["region_id"] for r in classified if type(r["region_id"]) is int}
        if missing:
            raise ValueError(f"region IDs not found: {sorted(missing)}")
    records = []
    for record in classified:
        if selected is not None and (type(record["region_id"]) is not int or record["region_id"] not in selected):
            continue
        if not record["is_valid"]:
            records.append(dict(record, algorithm=algorithm, partition_status="invalid_input",
                                is_partition_valid=False, pieces=[]))
            continue
        vertices = document["features"][record["feature_index"]]["geometry"]["coordinates"][0]
        result = partition_polygon(vertices, region_id=record["region_id"], algorithm=algorithm)
        result["feature_index"] = record["feature_index"]
        records.append(result)
    return records


def benchmark_polygon(vertices, *, algorithm="greene", warmups=5, samples=31, min_sample_ms=10.0):
    _algorithm(algorithm)
    if type(warmups) is not int or warmups < 0 or type(samples) is not int or samples < 1:
        raise ValueError("warmups must be >=0 and samples >=1")
    return dict(_gvd_engine.benchmark_partition(_array(vertices), algorithm,
                                               warmups, samples, min_sample_ms))


def _hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write_json(path, document):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(document, stream, indent=2, allow_nan=False)
        stream.write("\n")


def _write_csv(path, records):
    fields = sorted({key for row in records for key, value in row.items()
                     if key != "pieces" and not isinstance(value, (dict, list))})
    with Path(path).open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows({k: row.get(k) for k in fields} for row in records)


def _piece_geojson(records):
    features = []
    for record in records:
        if not record["is_partition_valid"]:
            continue
        for piece in record["pieces"]:
            ring = piece["vertices"]
            features.append(dict(type="Feature", properties={
                key: value for key, value in piece.items() if key != "vertices"
            } | dict(algorithm=record["algorithm"], units="m"),
                geometry=dict(type="Polygon", coordinates=[ring + [ring[0]]])))
    return dict(type="FeatureCollection", features=features)


def run_partition(geojson_path, output_dir, *, algorithm="greene", image_path=None,
                  region_ids=None, warmups=5, samples=31, min_sample_ms=10.0):
    _algorithm(algorithm)
    if type(samples) is not int or samples < 0 or type(warmups) is not int or warmups < 0:
        raise ValueError("samples/warmups must be nonnegative integers")
    if not np.isfinite(min_sample_ms) or not 0 < min_sample_ms <= 1000:
        raise ValueError("min_sample_ms must be finite in (0,1000]")
    source = Path(geojson_path)
    source_hash = _hash(source)
    image_hash = _hash(image_path) if image_path else None
    start = time.perf_counter()
    document = json.loads(source.read_text(encoding="utf-8"))
    parse_ms = (time.perf_counter() - start) * 1000
    # Read/configuration failures do not create an output directory.
    if image_path:
        from PIL import Image
        with Image.open(image_path) as image:
            if image.size != (876, 1095):
                raise ValueError("background must be 876x1095 for the declared metre domain")
    start = time.perf_counter()
    records = partition_geojson(document, algorithm=algorithm, region_ids=region_ids)
    first_pass_ms = (time.perf_counter() - start) * 1000
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=False)
    for folder in ("metrics", "geometry", "figures"):
        (out / folder).mkdir()
    benchmark_start = time.perf_counter()
    for record in records:
        if not record["is_partition_valid"] or not samples:
            continue
        vertices = document["features"][record["feature_index"]]["geometry"]["coordinates"][0]
        timing = benchmark_polygon(vertices, algorithm=algorithm, warmups=warmups,
                                   samples=samples, min_sample_ms=min_sample_ms)
        if timing["n_pieces"] != record["n_pieces"]:
            raise RuntimeError("benchmark and verified partition piece counts disagree")
        record.update(partition_median_us=timing["median_us"], partition_p90_us=timing["p90_us"],
                      iterations_per_sample=timing["iterations_per_sample"],
                      observed_clock_tick_us=timing["observed_clock_tick_us"],
                      partition_benchmark=timing)
        print(f"{algorithm}: region {record['region_id']}, {record['n_vertices']} vertices, "
              f"{record['n_pieces']} pieces, median {timing['median_us']:.3f} us", flush=True)
    benchmark_ms = (time.perf_counter() - benchmark_start) * 1000
    successes = [r for r in records if r["is_partition_valid"]]
    failures = [dict(region_id=r["region_id"], feature_index=r["feature_index"],
                     status=r["partition_status"], validation_status=r["validation_status"],
                     reason=r["reason"]) for r in records if not r["is_partition_valid"]]
    all_areas = [p["area"] for r in successes for p in r["pieces"]]
    summary = dict(scope="Task02 Deliverable 1 Step B; no Algorithm 1/Voronoi integration",
                   generated_at_utc=datetime.now(timezone.utc).isoformat(), algorithm=algorithm,
                   selected_as_primary=algorithm == "greene",
                   provenance=dict(geojson=str(source.resolve()), geojson_sha256=source_hash,
                                   image=str(Path(image_path).resolve()) if image_path else None,
                                   image_sha256=image_hash, selected_region_ids=[r["region_id"] for r in records]),
                   coordinates=dict(units="m", axes="x right, y up; local non-geographic frame",
                                    image_extent=list(DOMAIN) if image_path else None,
                                    image_origin="upper" if image_path else None,
                                    assumed_gsd_m_per_px=0.1 if image_path and Path(image_path).resolve() == DEFAULT_IMAGE.resolve() else None),
                   backend=dict(_gvd_engine.convexity_backend_info()),
                   runtime=dict(python=platform.python_version(), platform=platform.platform(), processor=platform.processor()),
                   counts=dict(total_regions=len(records), valid_inputs=sum(bool(r["is_valid"]) for r in records),
                               successful_partitions=len(successes), failures=len(failures),
                               unchanged_convex=sum(r["partition_status"] == "unchanged_convex" for r in records),
                               total_pieces=len(all_areas), tiny_pieces=sum(r.get("tiny_piece_count", 0) for r in successes)),
                   tolerances=dict(area_absolute=AREA_ABS_TOL, area_relative=AREA_REL_TOL,
                                   boundary=BOUNDARY_TOL, tiny_piece_fraction=TINY_PIECE_FRACTION,
                                   note="Reporting checks only; exact CGAL validator must also pass."),
                   timings=dict(parse_ms=parse_ms, first_pass_ms=first_pass_ms, benchmark_wall_ms=benchmark_ms,
                                samples=samples, warmups=warmups, min_sample_ms=min_sample_ms,
                                boundary="native algorithm plus CGAL piece construction/destruction; validation, verification, bindings and export excluded"),
                   failures=failures, complexity=dict(
                       primary_bound="O(n log n) geometric operations" if algorithm == "greene" else "O(n) after triangulation; full-call O(n log n) not established",
                       exact_arithmetic="Bit complexity is additional; finite timing data does not prove Big-O.",
                       manual=CGAL_MANUAL, reference=CGAL_REFERENCE),
                   piece_area_statistics=dict(min=min(all_areas), median=float(np.median(all_areas)), max=max(all_areas)) if all_areas else None,
                   per_region=records)
    export_start = time.perf_counter()
    _write_csv(out / "metrics/partition_regions.csv", records)
    _write_json(out / "geometry/convex_pieces.geojson", _piece_geojson(records))
    plot_partition(document, records, out / "figures", image_path=image_path)
    summary["timings"]["csv_geojson_figures_export_ms"] = (time.perf_counter() - export_start) * 1000
    if _hash(source) != source_hash or (image_path and _hash(image_path) != image_hash):
        raise RuntimeError("source dataset/image changed during partition run")
    _write_json(out / "metrics/partition_summary.json", summary)
    return summary


def plot_partition(document, records, output_dir, *, image_path=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch, Polygon as PlotPolygon
    from PIL import Image

    out = Path(output_dir)
    rgb = None
    if image_path:
        with Image.open(image_path) as image:
            rgb = np.asarray(image.convert("RGB"))
    rings = {}
    for r in records:
        geometry = document["features"][r["feature_index"]].get("geometry") or {}
        try:
            if geometry.get("type") == "Polygon":
                ring = np.asarray(geometry["coordinates"][0], dtype=float)
            elif geometry.get("type") == "MultiPolygon":
                # Gray unsupported first exterior; the report preserves all
                # components and never calls a partial component a partition.
                ring = np.asarray(geometry["coordinates"][0][0], dtype=float)
            else:
                continue
            if ring.ndim == 2 and ring.shape[1] == 2 and len(ring) >= 3 and np.isfinite(ring).all():
                rings[r["feature_index"]] = ring
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    if not rings:
        bounds = DOMAIN
    else:
        points = np.concatenate(list(rings.values()))
        lo, hi = points.min(axis=0), points.max(axis=0)
        pad = max(float(np.max(hi - lo)) * .04, .05)
        bounds = (lo[0] - pad, hi[0] + pad, lo[1] - pad, hi[1] + pad)
    if rgb is not None:
        bounds = DOMAIN
    def draw(ax, selected, after, extent, piece_labels=False):
        if rgb is not None:
            ax.imshow(rgb, origin="upper", extent=DOMAIN)
        for record in selected:
            ring = rings.get(record["feature_index"])
            if ring is None:
                continue
            color = plt.get_cmap("tab20")((record["feature_index"]) % 20)
            before_color = ("#29a356" if record.get("is_convex") else "#e56a16") if record["is_valid"] else "gray"
            if after and record["is_partition_valid"]:
                for piece in record["pieces"]:
                    ax.add_patch(PlotPolygon(piece["vertices"], closed=True, facecolor=color,
                                             edgecolor="#1559b7", linewidth=.65, alpha=.42))
                if piece_labels:
                    labeled = sorted(record["pieces"], key=lambda p:p["area"], reverse=True)[:24]
                    for piece in labeled:
                        anchor = Polygon(piece["vertices"]).representative_point()
                        ax.text(anchor.x, anchor.y, piece["display_id"], fontsize=7, ha="center", va="center",
                                bbox=dict(facecolor="white", alpha=.7, edgecolor="none", pad=.4))
            ax.plot(ring[:, 0], ring[:, 1], color=before_color, linewidth=.9)
            if not after:
                ax.add_patch(PlotPolygon(ring, closed=True, facecolor=before_color, edgecolor="none", alpha=.25))
            if not piece_labels:
                category = "invalid" if not record["is_valid"] else "convex" if record["is_convex"] else "nonconvex"
                text_color, background_color = LABEL_COLORS[category]
                ax.text(*ring[0], str(record["region_id"]), fontsize=7, color=text_color, fontweight="bold",
                        bbox=dict(facecolor=background_color, alpha=.5 if category == "invalid" else 1.0,
                                  edgecolor="none", pad=.25))
        ax.set(xlim=extent[:2], ylim=extent[2:], xlabel="x (m, local)", ylabel="y (m, local)", aspect="equal")
        count = sum(r.get("n_pieces", 0) for r in selected)
        ax.set_title((f"After: {count} convex pieces" if after else "Before: original regions") + f" | {len(selected)} parents")
        convex = sum(bool(r.get("is_convex")) and r["is_valid"] for r in selected)
        nonconvex = sum(r.get("is_convex") is False and r["is_valid"] for r in selected)
        invalid = sum(not r["is_valid"] for r in selected)
        ax.legend(handles=[Patch(facecolor="#29a356", label=f"Convex parents: {convex}"),
                           Patch(facecolor="#e56a16", label=f"Nonconvex parents: {nonconvex}"),
                           Patch(facecolor="gray", label=f"Invalid/unsupported: {invalid}"),
                           Patch(facecolor="none", edgecolor="#1559b7", label="Piece edges (after)")], fontsize=7)
    for after, name in [(False,"01_regions_original.png"),(False,"02_regions_classified.png"),(True,"03_regions_convex_partitioned.png")]:
        fig, ax = plt.subplots(figsize=(9,11), layout="constrained")
        draw(ax, records, after, bounds)
        fig.savefig(out/name, dpi=180); plt.close(fig)
    fig, axes = plt.subplots(1,2,figsize=(15,10),layout="constrained")
    for ax, after in zip(axes,[False,True]): draw(ax, records, after, bounds)
    fig.suptitle(f"{records[0]['algorithm'] if records else 'Partition'}: same source polygons; pieces retain parent IDs")
    fig.savefig(out/"04_before_after_comparison.png",dpi=180);plt.close(fig)
    demos = [r for r in records if r["is_partition_valid"] and (r["region_id"] in DEMO_IDS or len(records) <= 10)]
    for record in demos:
        ring = rings[record["feature_index"]];lo,hi=ring.min(axis=0),ring.max(axis=0)
        pad=max(float(np.max(hi-lo))*.06,.05)
        extent=(lo[0]-pad,hi[0]+pad,lo[1]-pad,hi[1]+pad)
        fig,axes=plt.subplots(1,2,figsize=(11,5.5),layout="constrained")
        draw(axes[0],[record],False,extent,True);draw(axes[1],[record],True,extent,True)
        fig.suptitle(f"Region {record['region_id']}: {record['n_vertices']} vertices, {record['n_pieces']} pieces. "
                     "Piece labels at interior display anchors; at most 24 largest labeled, all pieces drawn.",fontsize=10)
        fig.savefig(out/f"zoom_region_{record['region_id']:03d}.png",dpi=200);plt.close(fig)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geojson",type=Path,default=DEFAULT_GEOJSON)
    parser.add_argument("--image",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--algorithm",choices=(*ALGORITHMS,"both"),default="greene")
    parser.add_argument("--region-id",type=int,action="append")
    parser.add_argument("--warmups",type=int,default=5)
    parser.add_argument("--samples",type=int,default=31,help="0 disables repeated benchmarking")
    parser.add_argument("--min-sample-ms",type=float,default=10.)
    args=parser.parse_args(argv)
    try:
        if args.out.exists():
            raise FileExistsError(f"refusing to overwrite existing output directory: {args.out}")
        algorithms=ALGORITHMS if args.algorithm=="both" else (args.algorithm,)
        summaries=[]
        for algorithm in algorithms:
            target=args.out/algorithm if len(algorithms)>1 else args.out
            summaries.append(run_partition(args.geojson,target,algorithm=algorithm,image_path=args.image,
                                           region_ids=args.region_id,warmups=args.warmups,samples=args.samples,
                                           min_sample_ms=args.min_sample_ms))
        for summary in summaries:
            print(json.dumps(dict(algorithm=summary["algorithm"],counts=summary["counts"])))
        return 1 if any(s["failures"] for s in summaries) else 0
    except (OSError,ValueError,RuntimeError) as exc:
        print(f"partition error: {exc}")
        return 2


if __name__=="__main__":
    raise SystemExit(main())
