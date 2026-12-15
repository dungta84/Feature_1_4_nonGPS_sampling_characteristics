"""Shared geometry contract, grid preparation and candidate ownership.

Distances are in pixels; geometries and grid origins are in metres. Original
pixel interiors are immutable. Polygon export separately preserves every point
of the original vector geometry, including subpixel pieces and boundaries.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from numbers import Integral
from pathlib import Path
from time import perf_counter

import numpy as np
import shapely
from shapely.geometry import Polygon, MultiPolygon, box, mapping, shape

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DEFAULT_SOURCE = PROJECT / "experiments/polygon_boundary_preprocessing/results/ConvexHull/run_2026_10_09_01/geometry/source.geojson"
DEFAULT_HULLS = DEFAULT_SOURCE.with_name("convex_hull_raw.geojson")
AREA_ABS_TOL = 1e-9
AREA_REL_TOL = 1e-10
DISTANCE_TOL = 1e-10  # floating comparison tolerance, in pixels


@dataclass(frozen=True)
class Grid:
    shape: tuple[int, int]
    origin: tuple[float, float]
    gsd: float

    def centers(self, rows, cols):
        x = self.origin[0] + (np.asarray(cols) + .5) * self.gsd
        y = self.origin[1] + (self.shape[0] - np.asarray(rows) - .5) * self.gsd
        return x, y

    @property
    def domain(self):
        x, y = self.origin
        h, w = self.shape
        return box(x, y, x + w * self.gsd, y + h * self.gsd)


@dataclass(frozen=True)
class Window:
    region_id: int
    rows: slice
    cols: slice
    seeds: np.ndarray
    eligible: np.ndarray


@dataclass
class Prepared:
    originals: dict
    hulls: dict
    grid: Grid
    windows: list[Window]
    original_labels: np.ndarray
    coverage: np.ndarray
    original_union: object
    hull_union: object
    preparation_ms: float


@dataclass
class Resolution:
    labels: np.ndarray
    ambiguous: np.ndarray
    best_ids: np.ndarray
    best_distance_px: np.ndarray
    second_distance_px: np.ndarray
    counters: dict
    algorithm_ms: float


def area_tolerance(area):
    return AREA_ABS_TOL + AREA_REL_TOL * area


def load_geometries(path):
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    if document.get("type") != "FeatureCollection":
        raise ValueError("expected a GeoJSON FeatureCollection")
    result = {}
    for feature in document["features"]:
        ident = feature.get("properties", {}).get("region_id")
        validate_id(ident)
        if ident in result:
            raise ValueError(f"duplicate region_id {ident}")
        result[ident] = shape(feature["geometry"])
    return result


def validate_id(ident):
    if (not isinstance(ident, Integral) or isinstance(ident, (bool, np.bool_))
            or ident <= 0 or ident > np.iinfo(np.int64).max):
        raise ValueError("region IDs must be positive int64 integers; zero is background")


def validate_family(originals, hulls):
    if originals.keys() != hulls.keys():
        raise ValueError("original and hull region IDs must match")
    for ident in originals:
        validate_id(ident)
        for kind, geom in (("original", originals[ident]), ("hull", hulls[ident])):
            if (not isinstance(geom, (Polygon, MultiPolygon)) or geom.is_empty
                    or not geom.is_valid or geom.area <= 0
                    or not np.all(np.isfinite(shapely.get_coordinates(geom)))):
                raise ValueError(f"region {ident}: invalid {kind} Polygon/MultiPolygon")
        hull = hulls[ident]
        if (not isinstance(hull, Polygon) or len(hull.interiors)
                or hull.symmetric_difference(hull.convex_hull).area > area_tolerance(hull.area)):
            raise ValueError(f"region {ident}: hull must be a convex, hole-free Polygon")
        if originals[ident].difference(hull).area > area_tolerance(originals[ident].area):
            raise ValueError(f"region {ident}: original extends outside its hull")
    ids = sorted(originals)
    geoms = [originals[k] for k in ids]
    tree = shapely.STRtree(geoms)
    for i, geom in enumerate(geoms):
        for j in tree.query(geom, predicate="intersects"):
            if j > i and geom.intersection(geoms[j]).area > area_tolerance(min(geom.area, geoms[j].area)):
                raise ValueError(f"original regions {ids[i]} and {ids[j]} overlap")


def prepare(originals, hulls, *, gsd=.1, origin=None, shape=None, max_pixels=16_000_000):
    started = perf_counter()
    if isinstance(gsd, bool) or not np.isfinite(gsd) or gsd <= 0:
        raise ValueError("gsd must be finite and positive")
    validate_family(originals, hulls)
    original_union = shapely.union_all(list(originals.values()))
    hull_union = shapely.union_all(list(hulls.values()))
    if (origin is None) != (shape is None):
        raise ValueError("origin and shape must be provided together")
    if origin is None:
        if not hulls:
            origin, shape = (0., 0.), (0, 0)
        else:
            xmin, ymin, xmax, ymax = hull_union.bounds
            x0 = math.floor(xmin / gsd + 1e-10) * gsd
            y0 = math.floor(ymin / gsd + 1e-10) * gsd
            origin = (x0, y0)
            shape = (math.ceil((ymax - y0) / gsd - 1e-10),
                     math.ceil((xmax - x0) / gsd - 1e-10))
    if (len(shape) != 2 or any(not isinstance(v, Integral) or isinstance(v, bool) or v < 0 for v in shape)
            or len(origin) != 2 or not np.all(np.isfinite(origin))):
        raise ValueError("shape must be two nonnegative integers and origin two finite coordinates")
    if math.prod(shape) > max_pixels:
        raise ValueError(f"grid exceeds max_pixels={max_pixels}; increase gsd or explicitly raise the limit")
    grid = Grid(tuple(map(int, shape)), tuple(map(float, origin)), float(gsd))
    if hulls and (0 in shape or hull_union.difference(grid.domain).area > area_tolerance(hull_union.area)):
        raise ValueError("grid domain must cover all hulls")
    original_labels = np.zeros(grid.shape, np.int64)
    coverage = np.zeros(grid.shape, np.int32)
    windows = []
    h, w = grid.shape
    x0, y0 = grid.origin
    for ident in sorted(originals):
        xmin, ymin, xmax, ymax = hulls[ident].bounds
        c0 = max(0, math.floor((xmin - x0) / gsd + 1e-10))
        c1 = min(w, math.ceil((xmax - x0) / gsd - 1e-10))
        r0 = max(0, h - math.ceil((ymax - y0) / gsd - 1e-10))
        r1 = min(h, h - math.floor((ymin - y0) / gsd + 1e-10))
        rows, cols = slice(r0, r1), slice(c0, c1)
        x, y = grid.centers(np.arange(r0, r1)[:, None], np.arange(c0, c1)[None, :])
        seeds = shapely.contains_xy(originals[ident], x, y)
        eligible = shapely.intersects_xy(hulls[ident], x, y)
        if not seeds.any():
            raise ValueError(f"region {ident} has no raster seed; decrease gsd (currently {gsd} m/pixel)")
        if np.any(seeds & ~eligible):
            raise ValueError(f"region {ident}: seed outside raster hull")
        locked = original_labels[rows, cols]
        if np.any(seeds & (locked != 0)):
            raise ValueError("multiple originals claim the same pixel interior")
        locked[seeds] = ident
        coverage[rows, cols] += eligible
        windows.append(Window(int(ident), rows, cols, seeds, eligible))
    return Prepared(dict(originals), dict(hulls), grid, windows, original_labels,
                    coverage, original_union, hull_union, (perf_counter() - started) * 1000)


def labels_for_policy(prepared, best_ids, best, second, ambiguity_px=2.):
    if ambiguity_px is not None and (isinstance(ambiguity_px, bool)
                                    or not np.isfinite(ambiguity_px) or ambiguity_px < 0):
        raise ValueError("ambiguity_px must be nonnegative or None for full assignment")
    locked = prepared.original_labels > 0
    ambiguous = np.zeros(prepared.grid.shape, bool)
    if ambiguity_px is not None:
        # Finite runner-up implies two distinct eligible regions, not two seeds.
        gap = np.full(prepared.grid.shape, np.inf)
        finite = np.isfinite(second)
        np.subtract(second, best, out=gap, where=finite)
        ambiguous = (~locked) & (prepared.coverage > 1) & (gap <= ambiguity_px + DISTANCE_TOL)
    labels = best_ids.copy()
    labels[ambiguous] = 0
    labels[locked] = prepared.original_labels[locked]
    return labels, ambiguous


def resolve_candidates(prepared, distance_function, *, ambiguity_px=2., metric=""):
    started = perf_counter()
    best = np.full(prepared.grid.shape, np.inf)
    second = np.full(prepared.grid.shape, np.inf)
    best_ids = np.zeros(prepared.grid.shape, np.int64)
    work = dict(metric=metric, regions=len(prepared.windows), roi_pixels=0,
                seeds=0, eligible_pixels=0, queue_pushes=0, neighbor_checks=0)
    for window in prepared.windows:
        distances, counters = distance_function(window.seeds)
        if distances.shape != window.seeds.shape or np.any(~np.isfinite(distances)):
            raise ValueError("distance backend returned an invalid distance map")
        work["roi_pixels"] += window.seeds.size
        work["seeds"] += int(window.seeds.sum())
        work["eligible_pixels"] += int(window.eligible.sum())
        for key, value in counters.items():
            work[key] = work.get(key, 0) + int(value)
        b, s, ids = (array[window.rows, window.cols] for array in (best, second, best_ids))
        win = window.eligible & (distances < b)
        # Windows are sorted by ID; equal distances retain the smaller ID.
        s[win] = b[win]
        b[win] = distances[win]
        ids[win] = window.region_id
        runner_up = window.eligible & ~win & (distances < s)
        s[runner_up] = distances[runner_up]
    labels, ambiguous = labels_for_policy(prepared, best_ids, best, second, ambiguity_px)
    return Resolution(labels, ambiguous, best_ids, best, second, work,
                      (perf_counter() - started) * 1000)


def pixel_cells(mask, grid):
    """Union horizontal runs of exact pixel boxes; no contour interpolation."""
    rectangles = []
    for row in np.flatnonzero(mask.any(axis=1)):
        transitions = np.diff(np.r_[False, mask[row], False].astype(np.int8))
        starts, stops = np.flatnonzero(transitions == 1), np.flatnonzero(transitions == -1)
        x0 = grid.origin[0] + starts * grid.gsd
        x1 = grid.origin[0] + stops * grid.gsd
        # Identical lattice arithmetic on shared sides avoids floating slivers.
        y0 = grid.origin[1] + (grid.shape[0] - row - 1) * grid.gsd
        y1 = grid.origin[1] + (grid.shape[0] - row) * grid.gsd
        rectangles.extend(shapely.box(x0, y0, x1, y1).tolist())
    return shapely.union_all(rectangles)


def polygonal(geometry):
    if isinstance(geometry, (Polygon, MultiPolygon)):
        return geometry
    parts = [g for g in shapely.get_parts(geometry) if isinstance(g, (Polygon, MultiPolygon))]
    return shapely.union_all(parts)


def export_geometries(prepared, labels):
    outputs = {}
    for window in prepared.windows:
        ident = window.region_id
        # Only expansion pixels; original geometry is inserted without rasterization.
        expansion = (labels == ident) & (prepared.original_labels == 0)
        addition = pixel_cells(expansion, prepared.grid).intersection(prepared.hulls[ident])
        addition = polygonal(addition.difference(prepared.original_union))
        outputs[ident] = polygonal(prepared.originals[ident].union(addition))
    return outputs


def geojson(geometries, *, algorithm="", policy=""):
    return dict(type="FeatureCollection", features=[dict(type="Feature",
        properties=dict(region_id=int(ident), algorithm=algorithm, policy=policy, area_m2=float(g.area)),
        geometry=mapping(g)) for ident, g in sorted(geometries.items())])


def safe_output(path, *, create=False):
    target = Path(path).resolve()
    if target == HERE or HERE not in target.parents:
        raise ValueError("all generated output must be below experiments/trials/overlap_resolution/")
    if create:
        target.mkdir(parents=True, exist_ok=False)
    return target
