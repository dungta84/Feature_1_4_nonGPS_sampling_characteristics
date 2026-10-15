"""Validated closed-contour RDP with configurable epsilon in local metre units.

The public wrapper never repairs input geometry. CGAL's production classifier
validates the original double coordinates before and after the independent
OpenCV native operation. Invalid/degenerate raw outputs remain available for
diagnosis, with ``output_valid=False``; the experiment harness may choose an
explicit guarded variant separately.
"""
from __future__ import annotations

import math
import time

import numpy as np
from gvd_uav.polygon_convexity import classify_polygon

from . import _rdp

METHOD = "RDP"
EPSILON_MODES = ("pixels", "metres", "perimeter_ratio")


def backend_info():
    """OpenCV, compiler and clock metadata from the built native extension."""
    return dict(_rdp.backend_info())


def _canonical(vertices, classification):
    """Open ring, exact-classifier winding, lexicographically first start."""
    result = np.array(vertices, dtype=np.float64, copy=True, order="C")
    if len(result) > 1 and np.array_equal(result[0], result[-1]):
        result = result[:-1].copy()
    if classification.get("original_winding") == "CW":
        result = result[::-1].copy()
    if len(result):
        start = int(np.lexsort((result[:, 1], result[:, 0]))[0])
        result = np.roll(result, -start, axis=0)
    return np.ascontiguousarray(result)


def _epsilon_metres(vertices, epsilon, epsilon_mode, gsd):
    if isinstance(epsilon, (bool, np.bool_)) or isinstance(gsd, (bool, np.bool_)):
        raise ValueError("epsilon and gsd must be real numeric values, not booleans")
    epsilon, gsd = float(epsilon), float(gsd)
    if not math.isfinite(epsilon) or epsilon < 0:
        raise ValueError("epsilon must be finite and nonnegative")
    if not math.isfinite(gsd) or gsd <= 0:
        raise ValueError("gsd must be finite and strictly positive")
    if epsilon_mode not in EPSILON_MODES:
        raise ValueError(f"epsilon_mode must be one of {EPSILON_MODES}")
    if epsilon_mode == "pixels":
        result = epsilon * gsd
    elif epsilon_mode == "metres":
        result = epsilon
    else:
        if epsilon > 1:
            raise ValueError("perimeter_ratio epsilon must be in [0,1]")
        edges = vertices - np.roll(vertices, -1, axis=0)
        perimeter = math.fsum(math.hypot(float(x), float(y)) for x, y in edges)
        result = epsilon * perimeter
    if not math.isfinite(result):
        raise ValueError("converted epsilon in metres must be finite")
    return epsilon, result


def _base(region_id, epsilon, epsilon_mode):
    return dict(region_id=region_id, status="invalid_input", reason="",
                input_valid=False, output_valid=False, vertices=[],
                n_vertices_before=None, n_vertices_after=0, validation_us=0.0,
                preparation_us=0.0, algorithm_us=None, native_export_us=None,
                epsilon=epsilon, epsilon_mode=epsilon_mode, epsilon_m=None,
                conversion_error_m=None)


def transform_polygon(vertices, *, region_id=0, epsilon=0.0,
                      epsilon_mode="pixels", gsd=0.1):
    """Return geometry and explicit validity diagnostics without mutating input.

    Coordinates and epsilon_m are metres. Pixels use epsilon*gsd; ratios use
    epsilon*original perimeter and are restricted to [0,1]. The returned open
    vertex list contains exact original float64 vertices, including degenerate
    raw results when an excessive epsilon removes the polygon's dimension.
    """
    record = _base(region_id, epsilon, epsilon_mode)
    start = time.perf_counter_ns()
    original = classify_polygon(vertices, region_id=region_id)
    record["validation_us"] = (time.perf_counter_ns() - start) / 1000
    record["n_vertices_before"] = original.get("n_vertices")
    record["input_valid"] = original["is_valid"]
    if not original["is_valid"]:
        record.update(status=original["validation_status"], reason=original["reason"])
        return record
    start = time.perf_counter_ns()
    ring = _canonical(vertices, original)
    try:
        epsilon, epsilon_m = _epsilon_metres(ring, epsilon, epsilon_mode, gsd)
    except (TypeError, ValueError, OverflowError) as exc:
        record.update(status="invalid_parameters", reason=str(exc))
        record["preparation_us"] = (time.perf_counter_ns() - start) / 1000
        return record
    record["preparation_us"] = (time.perf_counter_ns() - start) / 1000
    record.update(epsilon=epsilon, epsilon_m=epsilon_m)
    native = dict(_rdp.simplify(ring, epsilon_m))
    record["preparation_us"] += native["preparation_us"]
    record.update(algorithm_us=native["algorithm_us"] if native["succeeded"] else None,
                  native_export_us=native["native_export_us"],
                  conversion_error_m=native["conversion_error_m"] if native["succeeded"] else None,
                  vertices=[list(point) for point in native["vertices"]],
                  n_vertices_after=len(native["vertices"]))
    if not native["succeeded"]:
        record.update(status=native["status"], reason=native["reason"])
        return record
    start = time.perf_counter_ns()
    transformed = classify_polygon(record["vertices"], region_id=region_id)
    record["validation_us"] += (time.perf_counter_ns() - start) / 1000
    record["output_valid"] = transformed["is_valid"]
    record["status"] = "ok" if transformed["is_valid"] else transformed["validation_status"]
    record["reason"] = "" if transformed["is_valid"] else transformed["reason"]
    if transformed["is_valid"]:
        start = time.perf_counter_ns()
        record["vertices"] = _canonical(record["vertices"], transformed).tolist()
        record["preparation_us"] += (time.perf_counter_ns() - start) / 1000
    return record


def benchmark_polygon(vertices, *, epsilon=0.0, epsilon_mode="pixels", gsd=0.1,
                      warmups=5, samples=31, min_sample_ms=10.0):
    """Benchmark only prepared native approxPolyDP, including degenerate results.

    Batches are calibrated toward min_sample_ms and each per-call sample is
    batch duration/iterations. Conversion and exact validation are outside the
    timed loop. Diagnostic geometry status is separate from benchmark_status.
    """
    record = transform_polygon(vertices, epsilon=epsilon,
                               epsilon_mode=epsilon_mode, gsd=gsd)
    result = dict(status=record["status"], reason=record["reason"],
                  input_valid=record["input_valid"], output_valid=record["output_valid"],
                  epsilon_m=record["epsilon_m"], benchmark_status="not_run",
                  median_us=None, p90_us=None, samples_us=[], iterations_per_sample=0)
    if not record["input_valid"] or record["status"] in (
            "invalid_parameters", "invalid_conversion", "native_error"):
        return result
    if (type(warmups) is not int or warmups < 0 or type(samples) is not int or samples < 1
            or isinstance(min_sample_ms, (bool, np.bool_))):
        result.update(benchmark_status="invalid_parameters",
                      reason="warmups must be a nonnegative integer and samples a positive integer")
        return result
    try:
        min_sample_ms = float(min_sample_ms)
        if not math.isfinite(min_sample_ms) or min_sample_ms <= 0:
            raise ValueError("min_sample_ms must be finite and positive")
    except (TypeError, ValueError, OverflowError) as exc:
        result.update(benchmark_status="invalid_parameters", reason=str(exc))
        return result
    original = classify_polygon(vertices)
    native = dict(_rdp.benchmark(_canonical(vertices, original), record["epsilon_m"],
                                 warmups, samples, min_sample_ms))
    result.update(native)
    result["benchmark_status"] = "ok" if native["succeeded"] else "native_error"
    # Preserve the output diagnosis when a valid input collapses under RDP.
    if native["succeeded"]:
        result["reason"] = record["reason"]
    result.update(warmups=warmups, samples=samples, min_sample_ms=min_sample_ms)
    return result
