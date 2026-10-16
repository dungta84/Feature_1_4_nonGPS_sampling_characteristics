"""CGAL polygon validation/classification and the Task02 Step A report command.

No segmentation, snapping, geometry repair or partitioning is performed here.
Coordinates are interpreted as supplied; only a closing duplicate and winding
are normalized by the native backend on a working copy.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import time

import numpy as np

from . import _gvd_engine


REPOSITORY = Path(__file__).resolve().parents[2]
DEFAULT_GEOJSON = REPOSITORY / "experiments/algorithm_1/testing/phase_08_localization/results/trials/output_steps/C_k_crowns.geojson"
DEFAULT_IMAGE = REPOSITORY / "examples/rung-ngap-man-can-gio-viviu-14.jpg"
DEFAULT_OUTPUT = REPOSITORY / "results/convex_partition/check_convex"
DOMAIN = (0.0, 87.6, 0.0, 109.5)
COLORS = {"convex": "#16883e", "nonconvex": "#ed681c", "invalid": "#808080"}
LABEL_COLORS = {"convex": ("white", "black"), "nonconvex": ("black", "white"),
                "invalid": ("white", "black")}
CGAL_SOURCE = "https://doc.cgal.org/latest/Polygon/group__PkgPolygon2Functions.html"
CGAL_IMPLEMENTATION = "https://raw.githubusercontent.com/CGAL/cgal/master/Polygon/include/CGAL/Polygon_2/Polygon_2_algorithms_impl.h"


def _failure(region_id, status, reason):
    return dict(region_id=region_id, n_vertices=None, n_distinct_vertices=None,
                is_valid=False, is_convex=None, n_reflex_vertices=None, area=None,
                validation_status=status, reason=reason, closing_vertex_removed=False,
                original_winding=None, orientation_reversed=False,
                validation_time_us=None, convexity_time_us=None, reflex_time_us=None)


def classify_polygon(vertices, *, region_id=0):
    """Return a diagnostic record; CGAL validates/classifies an Nx2 ring.

    Invalid input has nullable classification, area, reflex count and timings.
    The supplied array/list is never mutated. Collinear vertices are retained.
    """
    try:
        array = np.asarray(vertices)
        if array.ndim == 1 and array.size == 0:
            array = np.empty((0, 2), dtype=np.float64)
        if array.ndim != 2 or array.shape[1] != 2 or array.dtype.kind not in "iuf":
            raise ValueError("coordinates must be a numeric (N,2) array")
        array = np.ascontiguousarray(array, dtype=np.float64)
    except (ValueError, TypeError, OverflowError) as exc:
        return _failure(region_id, "invalid_coordinates", str(exc))
    result = dict(_gvd_engine.classify_polygon(array))
    return dict(region_id=region_id, **result)


def classify_geojson(document):
    """Classify every feature, including explicit invalid/unsupported records.

    IDs must be unique JSON integers. Polygon holes and MultiPolygon inputs are
    explicitly unsupported for Step A; their exteriors are never substituted.
    Malformed FeatureCollections raise ValueError before producing artifacts.
    """
    if not isinstance(document, dict) or document.get("type") != "FeatureCollection":
        raise ValueError("input must be a GeoJSON FeatureCollection")
    features = document.get("features")
    if not isinstance(features, list):
        raise ValueError("FeatureCollection.features must be a list")
    identifiers = []
    for feature in features:
        props = feature.get("properties") if isinstance(feature, dict) else None
        identifiers.append(props.get("region_id") if isinstance(props, dict) else None)
    counts = Counter(i for i in identifiers if type(i) is int)
    records = []
    for index, (feature, ident) in enumerate(zip(features, identifiers)):
        if type(ident) is not int or counts[ident] != 1:
            record = _failure(ident, "invalid_region_id", "region_id must be a unique integer")
        elif not isinstance(feature, dict) or feature.get("type") != "Feature":
            record = _failure(ident, "invalid_feature", "entry must be a GeoJSON Feature")
        else:
            geometry = feature.get("geometry")
            if not isinstance(geometry, dict):
                record = _failure(ident, "invalid_geometry", "missing geometry object")
            elif geometry.get("type") == "MultiPolygon":
                record = _failure(ident, "unsupported_multi_components", "MultiPolygon is unsupported in Step A")
            elif geometry.get("type") != "Polygon":
                record = _failure(ident, "unsupported_geometry_type", "only hole-free Polygon geometry is supported")
            else:
                rings = geometry.get("coordinates")
                if not isinstance(rings, list) or not rings:
                    record = _failure(ident, "invalid_coordinates", "Polygon needs an exterior ring")
                elif len(rings) > 1:
                    record = _failure(ident, "unsupported_holes", "Polygon holes are unsupported in Step A")
                else:
                    record = classify_polygon(rings[0], region_id=ident)
                    if record["is_valid"] and not record["closing_vertex_removed"]:
                        record.update(is_valid=False, is_convex=None, n_reflex_vertices=None,
                                      area=None, convexity_time_us=None, reflex_time_us=None,
                                      validation_status="invalid_ring_not_closed",
                                      reason="GeoJSON exterior must repeat its first coordinate exactly")
        record["feature_index"] = index
        records.append(record)
    return records


def _statistics(values):
    values = [v for v in values if v is not None]
    return (dict(min=min(values), median=statistics.median(values), max=max(values),
                 total=sum(values)) if values else dict(min=None, median=None, max=None, total=0))


def _plot_classification(document, records, image_path, destination):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch, Polygon
    from PIL import Image

    with Image.open(image_path) as image:
        rgb = np.asarray(image.convert("RGB"))
    if rgb.shape[:2] != (1095, 876):
        raise ValueError("Step A overlay expects the original 876x1095 aerial image")
    figure, ax = plt.subplots(figsize=(10, 12), layout="constrained")
    ax.imshow(rgb, origin="upper", extent=DOMAIN)
    counts = Counter("invalid" if not r["is_valid"] else
                     "convex" if r["is_convex"] else "nonconvex" for r in records)
    for feature, record in zip(document["features"], records):
        geometry = feature.get("geometry") if isinstance(feature, dict) else None
        if not isinstance(geometry, dict):
            continue
        coords = geometry.get("coordinates", [])
        if not isinstance(coords, list):
            continue
        groups = [coords] if geometry.get("type") == "Polygon" else coords if geometry.get("type") == "MultiPolygon" else []
        category = "invalid" if not record["is_valid"] else "convex" if record["is_convex"] else "nonconvex"
        for rings in groups:
            if not isinstance(rings, list):
                continue
            for ring_index, ring in enumerate(rings):
                try:
                    array = np.asarray(ring, dtype=float)
                except (TypeError, ValueError, OverflowError):
                    continue
                if array.ndim != 2 or array.shape[1] != 2 or not np.isfinite(array).all() or len(array) < 3:
                    continue
                ax.add_patch(Polygon(array, closed=True, facecolor=COLORS[category] if ring_index == 0 else "none",
                                     edgecolor=COLORS[category], alpha=0.30,
                                     linewidth=0.8, zorder=2))
                # Label original IDs at an existing vertex, without estimating
                # new geometry or constructing partitions/centroids.
                if ring_index == 0:
                    text_color, background_color = LABEL_COLORS[category]
                    ax.text(*array[0], str(record["region_id"]), fontsize=9, fontweight="bold",
                            ha="right" if array[0, 0] > DOMAIN[1] - 3 else "left",
                            va="bottom",
                            color=text_color, bbox=dict(facecolor=background_color,
                            alpha=0.45 if category == "invalid" else 1.0,
                            edgecolor="none", pad=0.35), clip_on=True, zorder=3)
    handles = [Patch(facecolor=COLORS[key], label=f"{label}: {counts[key]}", alpha=0.65)
               for key, label in [("convex", "Convex"), ("nonconvex", "Nonconvex"),
                                  ("invalid", "Invalid / unsupported")]]
    ax.legend(handles=handles, loc="upper right", framealpha=0.95)
    ax.set(xlim=DOMAIN[:2], ylim=DOMAIN[2:], xlabel="x (m, local image frame)",
           ylabel="y (m, local image frame)", aspect="equal",
           title=f"CGAL convexity classification — {len(records)} original canopy crowns\n"
                 "Assumed GSD 0.10 m/px; lower-left origin; no convex partitioning")
    figure.savefig(destination, dpi=180)
    plt.close(figure)


def run_classification(geojson_path=DEFAULT_GEOJSON, image_path=DEFAULT_IMAGE,
                       output_dir=DEFAULT_OUTPUT, *, repetitions=100, warmups=5):
    """Write CSV, JSON and an overlay for the historical crown dataset.

    Repeated samples still validate each working polygon; only the native
    is_convex() interval contributes to the reported convexity microseconds.
    Existing output artifacts are not overwritten.
    """
    if repetitions < 1 or warmups < 0:
        raise ValueError("repetitions must be >=1 and warmups >=0")
    geojson_path, image_path, output_dir = map(Path, (geojson_path, image_path, output_dir))
    csv_path = output_dir / "metrics/convexity_classification.csv"
    summary_path = output_dir / "metrics/convexity_summary.json"
    figure_path = output_dir / "figures/02_regions_classified.png"
    for path in (csv_path, summary_path, figure_path):
        if path.exists():
            raise FileExistsError(f"refusing to overwrite existing result: {path}")
    start = time.perf_counter()
    dataset_bytes = geojson_path.read_bytes()
    document = json.loads(dataset_bytes)
    parsing_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    records = classify_geojson(document)
    first_pass_ms = (time.perf_counter() - start) * 1000
    valid = [r for r in records if r["is_valid"]]
    benchmark = []
    start = time.perf_counter()
    for record in valid:
        vertices = np.ascontiguousarray(document["features"][record["feature_index"]]
                                        ["geometry"]["coordinates"][0], dtype=np.float64)
        for _ in range(warmups):
            _gvd_engine.classify_polygon(vertices)
        samples = [_gvd_engine.classify_polygon(vertices) for _ in range(repetitions)]
        signatures = [(s["is_valid"], s["is_convex"], s["n_reflex_vertices"], s["area"]) for s in samples]
        expected = (record["is_valid"], record["is_convex"], record["n_reflex_vertices"], record["area"])
        if any(signature != expected for signature in signatures):
            raise RuntimeError(f"non-deterministic CGAL result for region {record['region_id']}")
        timing = _statistics(s["convexity_time_us"] for s in samples)
        record["convexity_time_us"] = timing["median"]
        benchmark.append(dict(region_id=record["region_id"], convexity_time_us=timing))
    benchmark_ms = (time.perf_counter() - start) * 1000
    failures = [dict(region_id=r["region_id"], feature_index=r["feature_index"],
                     validation_status=r["validation_status"], reason=r["reason"])
                for r in records if not r["is_valid"]]
    unsupported = sum(r["validation_status"].startswith("unsupported_") for r in records)
    summary = dict(
        generated_at_utc=datetime.now(timezone.utc).isoformat(), scope="Task02 Deliverable 1 Step A: convexity only",
        dataset=dict(path=str(geojson_path.resolve()), sha256=hashlib.sha256(dataset_bytes).hexdigest(),
                     region_definition="input GeoJSON polygon regions C_k (no segmentation)", region_ids=[r["region_id"] for r in records]),
        image=dict(path=str(image_path.resolve()), sha256=hashlib.sha256(image_path.read_bytes()).hexdigest(),
                   width_px=876, height_px=1095),
        coordinates=dict(units="m", origin="lower-left", x_axis="right", y_axis="up",
                         domain=list(DOMAIN), assumed_gsd_m_per_px=0.1, georeferenced=False),
        backend=dict(_gvd_engine.convexity_backend_info()),
        runtime=dict(python=platform.python_version(), platform=platform.platform(),
                     processor=platform.processor(), logical_cpus=os.cpu_count()),
        counts=dict(total=len(records), valid=len(valid), invalid=len(records)-len(valid)-unsupported,
                    unsupported=unsupported, invalid_or_unsupported=len(failures),
                    convex=sum(r["is_convex"] is True for r in valid),
                    nonconvex=sum(r["is_convex"] is False for r in valid)),
        vertex_counts=_statistics(r["n_vertices"] for r in records),
        reflex_vertex_counts=_statistics(r["n_reflex_vertices"] for r in valid),
        normalization=dict(closing_coordinates_removed=sum(r["closing_vertex_removed"] for r in records),
                           clockwise_rings_reversed=sum(r["orientation_reversed"] for r in records),
                           snapping=False, simplification=False, geometry_repair=False),
        timings=dict(file_read_and_json_parse_ms=parsing_ms, first_pass_python_and_native_ms=first_pass_ms,
                     validation_time_us=_statistics(r["validation_time_us"] for r in records),
                     reflex_time_us=_statistics(r["reflex_time_us"] for r in records),
                     convexity_time_us=_statistics(r["convexity_time_us"] for r in valid),
                     benchmark_wall_ms=benchmark_ms, repetitions_per_polygon=repetitions,
                     warmups_per_polygon=warmups, csv_time="median native is_convex() interval across repetitions",
                     zero_median_count=sum(r["convexity_time_us"] == 0 for r in valid),
                     perf_counter_resolution_s=time.get_clock_info("perf_counter").resolution,
                     note="Single-dataset timings; not an asymptotic benchmark. Early exit can shorten nonconvex scans. "
                          "Zero microsecond samples are below timer resolution, not zero-cost scans. "
                          "Convexity total sums per-region medians; it is not a separately timed whole-dataset scan. "
                          "Validation/reflex times are from the first pass."),
        complexity=dict(convexity="O(n) worst-case orientation scan, excluding validation/parsing/binding",
                        validation="O(n log n): distinct-vertex set and CGAL simplicity plane sweep",
                        area_winding_reflex="O(n)", parsing="O(B) in file bytes plus O(N) coordinate conversion",
                        arithmetic="Predicate-operation bounds; exact arithmetic cost depends on coordinate bit complexity",
                        sources=[CGAL_SOURCE, CGAL_IMPLEMENTATION]),
        failures=failures, per_region_convexity_timings=benchmark,
        outputs=dict(csv=str(csv_path), summary=str(summary_path), figure=str(figure_path)))
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    _plot_classification(document, records, image_path, figure_path)
    fields = ["region_id", "n_vertices", "is_valid", "is_convex", "n_reflex_vertices", "area",
              "validation_status", "convexity_time_us", "validation_time_us", "reflex_time_us",
              "closing_vertex_removed", "original_winding", "orientation_reversed", "reason"]
    with csv_path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)
    with summary_path.open("x", encoding="utf-8") as stream:
        json.dump(summary, stream, indent=2, allow_nan=False)
        stream.write("\n")
    if hashlib.sha256(geojson_path.read_bytes()).hexdigest() != summary["dataset"]["sha256"]:
        raise RuntimeError("source dataset changed during classification")
    if hashlib.sha256(image_path.read_bytes()).hexdigest() != summary["image"]["sha256"]:
        raise RuntimeError("source image changed during classification")
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description="CGAL convexity detection only; no partitioning")
    parser.add_argument("--geojson", type=Path, default=DEFAULT_GEOJSON)
    parser.add_argument("--image", type=Path, default=DEFAULT_IMAGE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--repetitions", type=int, default=100)
    parser.add_argument("--warmups", type=int, default=5)
    args = parser.parse_args(argv)
    try:
        summary = run_classification(args.geojson, args.image, args.out,
                                     repetitions=args.repetitions, warmups=args.warmups)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"convexity classification failed: {exc}\n")
    print(json.dumps(dict(counts=summary["counts"], outputs=summary["outputs"]), indent=2))
    return 0 if not summary["failures"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
