"""Reproducible timing, policy sensitivity, artifacts and acceptance checks."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy
import shapely

from .common import (HERE, DEFAULT_SOURCE, DEFAULT_HULLS, load_geometries, prepare,
                     labels_for_policy, export_geometries, geojson, safe_output)
from .metrics import evaluate, family_report
from .junctions import diagnose, local_junctions, exterior_ties
from .synthetic import scene, benchmark_cases

POLICIES = [("ambiguity_2px", 2.), ("exact_ties", 0.), ("ambiguity_1px", 1.), ("full_assignment", None)]
SAIGON = timezone(timedelta(hours=7), "Asia/Saigon")


def timestamp():
    return datetime.now(SAIGON).strftime("%Y_%m_%d_%H%M%S_%f")


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def write_csv(path, rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with Path(path).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader(); writer.writerows(rows)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parser(algorithm):
    result = argparse.ArgumentParser(description=f"Benchmark {algorithm} canopy overlap resolution")
    result.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    result.add_argument("--hulls", type=Path, default=DEFAULT_HULLS)
    result.add_argument("--gsd", type=float, default=.1)
    result.add_argument("--warmups", type=int, default=5)
    result.add_argument("--samples", type=int, default=31)
    result.add_argument("--suite", choices=["all", "real", "synthetic", "smoke"], default="all")
    result.add_argument("--output", type=Path)
    result.add_argument("--no-figures", action="store_true")
    return result


def validate_args(args):
    if args.warmups < 0 or args.samples < 1:
        raise ValueError("warmups must be >=0 and samples >=1")
    if not np.isfinite(args.gsd) or args.gsd <= 0:
        raise ValueError("gsd must be finite and positive")


def cases(args):
    if args.suite in {"all", "real"}:
        prepared = prepare(load_geometries(args.source), load_geometries(args.hulls), gsd=args.gsd)
        yield "real_106", prepared, dict(source=str(args.source.resolve()), hulls=str(args.hulls.resolve()),
            source_sha256=digest(args.source), hulls_sha256=digest(args.hulls))
    if args.suite in {"all", "synthetic", "smoke"}:
        suite = [("smoke", dict(size=48, regions=3, overlap="dense"))] if args.suite == "smoke" else benchmark_cases()
        for name, config in suite:
            yield name, scene(**config, gsd=args.gsd), dict(synthetic=config,
                source_sha256=hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest())


def timed_resolution(resolver, prepared, *, warmups, samples):
    for _ in range(warmups): resolver(prepared)
    timings, expected = [], None
    for _ in range(samples):
        start = time.perf_counter_ns()
        result = resolver(prepared)
        timings.append((time.perf_counter_ns() - start) / 1e6)
        if expected is None:
            expected = result.labels.copy()
        elif not np.array_equal(expected, result.labels):
            raise AssertionError("resolver is nondeterministic")
    return result, dict(samples_ms=timings, median_ms=float(np.median(timings)),
                        p90_ms=float(np.percentile(timings, 90)), max_ms=max(timings),
                        warmups=warmups, samples=samples,
                        scope="prepared grid to two-pixel-policy labels, including distance maps and candidate buffers; excludes validation/export/diagnostics/plots")


def run_case(algorithm, resolver, name, prepared, provenance, args, root, *, baseline=None):
    destination = root / name
    destination.mkdir()
    for folder in ("figures", "geometry", "metrics", "logs"):
        (destination / folder).mkdir()
    logs = []
    def progress(message):
        line = f"{algorithm} / {name}: {message}"
        print(line, flush=True); logs.append(line)
        (destination / "logs/run.log").write_text("\n".join(logs)+"\n", encoding="utf-8")
    progress(f"timing {args.warmups} warmups + {args.samples} samples; {sum(w.seeds.size for w in prepared.windows):,} ROI pixels")
    start = time.perf_counter()
    result, timing = timed_resolution(resolver, prepared, warmups=args.warmups, samples=args.samples)
    measured_wall_ms = (time.perf_counter() - start) * 1000
    write_json(destination / "metrics/timings.json", timing)
    write_json(destination / "geometry/originals.geojson", geojson(prepared.originals))
    write_json(destination / "geometry/hulls_before.geojson", geojson(prepared.hulls))
    write_json(destination / "metrics/manifest.json", dict(algorithm=algorithm, case=name, provenance=provenance,
        gsd_m=prepared.grid.gsd, grid_shape=prepared.grid.shape, grid_origin_m=prepared.grid.origin,
        python=platform.python_version(), platform=platform.platform(), processor=platform.processor(),
        numpy=np.__version__, scipy=scipy.__version__, shapely=shapely.__version__,
        created_at=datetime.now(SAIGON).isoformat(),
        original_rasterization="strict polygon interior at pixel centers", hull_rasterization="closed hull covers pixel center",
        distance_units="pixels", area_units="m2", counters=result.counters,
        source_union_area_m2=float(prepared.original_union.area), before_family=family_report(prepared.hulls)))
    baseline_start = time.perf_counter()
    if baseline is None:
        progress("computing common baseline junction/tie diagnostics")
        baseline = dict(local=local_junctions(prepared.original_labels, prepared.grid),
                        exterior=exterior_ties(prepared.original_labels, prepared.grid, prepared.originals))
    baseline_ms = (time.perf_counter() - baseline_start) * 1000
    policy_summaries, comparison_rows = {}, []
    represented = None
    for policy, band in POLICIES:
        progress(f"export, validate and diagnose {policy}")
        policy_start = time.perf_counter()
        labels, ambiguous = labels_for_policy(prepared, result.best_ids, result.best_distance_px, result.second_distance_px, band)
        policy_ms = (time.perf_counter() - policy_start) * 1000
        export_start = time.perf_counter()
        outputs = export_geometries(prepared, labels)
        write_json(destination / f"geometry/{policy}.geojson", geojson(outputs, algorithm=algorithm, policy=policy))
        np.savez_compressed(destination / f"geometry/{policy}_raster.npz", labels=labels, ambiguous=ambiguous,
                            original_labels=prepared.original_labels, coverage=prepared.coverage,
                            origin=prepared.grid.origin, gsd=prepared.grid.gsd)
        export_ms = (time.perf_counter() - export_start) * 1000
        validate_start = time.perf_counter()
        report, region_rows, represented = evaluate(prepared, labels, ambiguous, outputs, represented_union=represented)
        validation_ms = (time.perf_counter() - validate_start) * 1000
        write_csv(destination / f"metrics/{policy}_regions.csv", region_rows)
        if not report["passed"]:
            write_json(destination / f"metrics/{policy}_FAILED.json", report)
            raise AssertionError(f"{algorithm}/{name}/{policy} failed correctness")
        diagnostic_start = time.perf_counter()
        diagnostics = diagnose(prepared, labels, outputs, baseline=baseline)
        diagnostics_ms = (time.perf_counter() - diagnostic_start) * 1000
        write_json(destination / f"metrics/{policy}_junctions.json", diagnostics)
        plot_start = time.perf_counter()
        if not args.no_figures:
            from .visualization import figures
            folder = destination / "figures" / policy
            folder.mkdir()
            figures(prepared, labels, ambiguous, outputs, diagnostics, folder, algorithm=algorithm, policy=policy)
        plot_ms = (time.perf_counter() - plot_start) * 1000
        report["stages_ms"] = dict(policy_selection=policy_ms, geometry_export=export_ms,
                                  validation=validation_ms, junction_diagnostics=diagnostics_ms, plotting=plot_ms)
        report["junction_matching"] = diagnostics["matching"]
        policy_summaries[policy] = report
        comparison_rows.append(dict(algorithm=algorithm, case=name, policy=policy,
            regions=len(prepared.originals), grid_pixels=int(np.prod(prepared.grid.shape)), roi_pixels=result.counters["roi_pixels"],
            median_ms=timing["median_ms"], p90_ms=timing["p90_ms"], max_ms=timing["max_ms"],
            original_canopy_loss_m2=report["original_canopy_loss_m2"],
            hull_union_retention=report["hull_union_retention"], unassigned_area_m2=report["unassigned_vector_area_m2"],
            ambiguous_expansion_loss_m2=report["ambiguous_expansion_loss_m2"],
            rasterization_loss_m2=report["rasterization_loss_m2"], assignment_boundary_loss_m2=report["assignment_boundary_loss_m2"],
            overlap_pairs=report["remaining_vector_overlap_pairs"], passed=report["passed"],
            local_junctions=diagnostics["matching"]["local"]["resolved_count"],
            matched_local_junctions=diagnostics["matching"]["local"]["matched_count"],
            verified_exterior_ties=diagnostics["resolved"]["exterior"]["continuous_verified_count"],
            matched_verified_exterior_ties=diagnostics["matching"]["verified_exterior"]["matched_count"]))
    summary = dict(algorithm=algorithm, case=name, timing=timing, counters=result.counters,
                   preparation_ms=prepared.preparation_ms, measured_runs_wall_ms=measured_wall_ms,
                   baseline_diagnostics_ms=baseline_ms, policies=policy_summaries)
    write_json(destination / "metrics/summary.json", summary)
    write_csv(destination / "metrics/comparison.csv", comparison_rows)
    progress(f"all policies passed; median resolution {timing['median_ms']:.3f} ms")
    return comparison_rows, baseline


def run_benchmark(algorithm, resolver, args):
    validate_args(args)
    root = safe_output(args.output or HERE / algorithm / "runs" / f"run_{timestamp()}", create=True)
    rows = []
    for name, prepared, provenance in cases(args):
        case_rows, _ = run_case(algorithm, resolver, name, prepared, provenance, args, root)
        rows.extend(case_rows)
    write_csv(root / "comparison.csv", rows)
    print(f"Artifacts: {root}", flush=True)
    return root, rows
