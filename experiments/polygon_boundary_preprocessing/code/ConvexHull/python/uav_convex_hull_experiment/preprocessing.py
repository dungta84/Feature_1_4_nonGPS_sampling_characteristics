"""Exact input validation and CGAL Melkman convex hulls for single open rings.

Only one duplicated closing coordinate is removed. Holes, collections and
malformed coordinates are rejected rather than silently taking an exterior.
Epsilon/epsilon_mode/gsd are accepted for the shared experiment interface but
do not affect convex-hull geometry. No RDP or production algorithm is called.
"""
from __future__ import annotations

import math
from numbers import Integral

import numpy as np

from . import _convex_hull

METHOD = "ConvexHull"


def _coordinates(vertices):
    array = np.asarray(vertices)
    if array.ndim == 1 and array.size == 0:
        array = np.empty((0, 2), dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 2 or array.dtype.kind not in "iuf":
        raise ValueError("coordinates must be a numeric (N,2) array for one hole-free ring")
    return np.ascontiguousarray(array, dtype=np.float64)


def _failure(region_id, reason):
    return dict(region_id=region_id, status="invalid_coordinates", reason=reason,
                input_valid=False, output_valid=False, vertices=[],
                n_vertices_before=None, n_vertices_after=0, validation_us=None,
                preparation_us=0.0, algorithm_us=None, native_export_us=None)


def transform_polygon(vertices, *, region_id=0, epsilon=0.0,
                      epsilon_mode="pixels", gsd=0.1):
    """Return a diagnostic record with a canonical CCW open float64 hull.

    ``n_vertices_before`` excludes exactly one duplicated closing coordinate.
    ``validation_us`` combines input and output checks; ``preparation_us``
    includes orientation/start normalization. Algorithm and native coordinate
    export are timed separately, outside Python conversion/binding overhead.
    Invalid input yields no transformed geometry and is never repaired.
    """
    try:
        array = _coordinates(vertices)
    except (ValueError, TypeError, OverflowError) as exception:
        return _failure(region_id, str(exception))
    return dict(region_id=region_id, **dict(_convex_hull.transform_polygon(array)))


def backend_info():
    """Return actual compiled CGAL/kernel/compiler and native clock details."""
    return dict(_convex_hull.backend_info())


def benchmark_polygon(vertices, *, epsilon=0.0, epsilon_mode="pixels", gsd=0.1,
                      warmups=5, samples=31, min_sample_ms=10.0):
    """Benchmark only native Melkman calls on once-prepared points.

    Samples are per-call microsecond means of calibrated native batches.
    Validation, coordinate export and buffer reset are excluded from the
    recorded call intervals. Native steady-clock measurement cost is included.
    Epsilon arguments are unused, as with ``transform_polygon``.
    """
    if (not isinstance(warmups, Integral) or isinstance(warmups, bool) or warmups < 0
            or not isinstance(samples, Integral) or isinstance(samples, bool) or samples <= 0):
        raise ValueError("warmups must be a nonnegative integer and samples a positive integer")
    try:
        duration = float(min_sample_ms)
    except (TypeError, ValueError, OverflowError) as exception:
        raise ValueError("min_sample_ms must be finite and positive") from exception
    if not math.isfinite(duration) or duration <= 0.0:
        raise ValueError("min_sample_ms must be finite and positive")
    try:
        array = _coordinates(vertices)
    except (ValueError, TypeError, OverflowError) as exception:
        return dict(status="invalid_coordinates", reason=str(exception),
                    input_valid=False, validation_us=None, preparation_us=0.0,
                    median_us=None, p90_us=None, samples_us=[], iterations_per_sample=0,
                    warmups=int(warmups), samples=int(samples), min_sample_ms=duration,
                    clock=backend_info()["clock"],
                    clock_period_ns=backend_info()["clock_period_ns"],
                    timed_scope="CGAL::ch_melkman only; output reset excluded; timer cost included")
    return dict(_convex_hull.benchmark_polygon(
        array, warmups=int(warmups), samples=int(samples), min_sample_ms=duration))
