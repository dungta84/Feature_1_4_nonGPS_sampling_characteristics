"""Thin, validated Python API over the compiled CGAL engine ``_gvd_engine``.

All generalized-Voronoi computation happens in C++ with
CGAL::Segment_Delaunay_graph_2; there is deliberately no pure-Python fallback.
"""
from __future__ import annotations

from typing import Iterable, List, Sequence

import numpy as np

from .data_types import GVDVertices, Region

try:
    from . import _gvd_engine as _engine  # compiled pybind11 module
except ImportError as exc:  # pragma: no cover - build problem, not a code path
    raise ImportError(
        "The CGAL extension 'gvd_uav._gvd_engine' is not built. "
        "Install the package with `pip install -e .` (see README, Windows section)."
    ) from exc

CGAL_VERSION: str = _engine.CGAL_VERSION


SNAP = 2.0 ** -24      # ~6e-8 (input units, metres): coordinate grid of the engine input


def _flatten(regions: Sequence[Region], snap: float = SNAP):
    """Rings, labels and hole flags for the engine.

    Coordinates are snapped to the dyadic grid ``snap`` (exactly representable).
    Boundary segments that are geometrically collinear but differ by rounding
    noise (e.g. several regions cut by the same image/window border after a
    rotation) become exactly collinear again; nearly-collinear inputs at the
    1e-15 level otherwise drive CGAL's exact constructions into a division by
    zero.  The displacement is at most snap/sqrt(2).
    """
    rings: List[np.ndarray] = []
    ids: List[int] = []
    holes: List[bool] = []
    for reg in regions:
        for ring, hole in zip(reg.rings, reg.is_hole):
            ring = np.ascontiguousarray(ring, dtype=np.float64)
            if not np.all(np.isfinite(ring)):
                raise ValueError(f"non-finite coordinates in region {reg.region_id}")
            if snap:
                ring = np.round(ring / snap) * snap
            if np.allclose(ring[0], ring[-1]):
                ring = ring[:-1]
            # drop (near-)duplicate consecutive vertices: zero-length sites are degenerate
            keep = np.r_[True, np.linalg.norm(np.diff(ring, axis=0), axis=1) > 1e-9]
            ring = ring[keep]
            if len(ring) > 3 and np.linalg.norm(ring[0] - ring[-1]) <= 1e-9:
                ring = ring[:-1]
            if len(ring) < 3:
                continue
            rings.append(ring)
            ids.append(int(reg.region_id))
            holes.append(bool(hole))
    return rings, ids, holes


def _check_no_crossing(rings) -> None:
    """The CGAL traits used assume that no two boundary segments cross (STEP 1
    guarantees pairwise disjoint regions with simple rings).  Verify it."""
    import shapely
    from shapely.geometry import LinearRing
    lr = [LinearRing(r) for r in rings]
    for i, g in enumerate(lr):
        if not g.is_simple:
            raise ValueError(f"boundary ring {i} is not simple (self-intersecting)")
    tree = shapely.STRtree(lr)
    for i, g in enumerate(lr):
        for j in tree.query(g):
            if j > i and g.intersects(lr[j]):
                raise ValueError(f"boundary rings {i} and {j} intersect: regions must be pairwise "
                                 "disjoint (run STEP 1, canopy_regions.find_canopy_regions)")


def region_voronoi_vertices(regions: Iterable[Region], *, dedup_tol: float = 1e-9,
                            keep_degenerate: bool = False, bbox=None,
                            parabola_step: float = 0.05, validate: bool = True) -> GVDVertices:
    """Order-3 vertices of the generalized canopy-region Voronoi diagram.

    Parameters
    ----------
    regions : closed canopy regions C_1..C_K (K >= 3), world coordinates.
    dedup_tol : coordinates closer than this are one vertex (4+-region ties).
    keep_degenerate : keep vertices with margin m(x*) <= 0 (diagnostics only).

    Returns
    -------
    GVDVertices with x*, (i,j,l), rho*, projections y_k, kappa(x*), m(x*).
    The result is deterministic and sorted lexicographically by x*.
    """
    regions = list(regions)
    if len({r.region_id for r in regions}) < 3:
        raise ValueError("at least three distinct regions are required")
    rings, ids, holes = _flatten(regions)
    if validate:
        _check_no_crossing(rings)
    d = _engine.region_voronoi_vertices(rings, ids, holes, dedup_tol, keep_degenerate,
                                        [] if bbox is None else [float(b) for b in bbox],
                                        float(parabola_step))
    return GVDVertices(
        vertices=np.asarray(d["vertices"]),
        regions=np.asarray(d["regions"]),
        rho=np.asarray(d["rho"]),
        projections=np.asarray(d["projections"]),
        kappa=np.asarray(d["kappa"]),
        margin=np.asarray(d["margin"]),
        edge_pairs=np.asarray(d["edge_pairs"]),
        kappa_sorted=np.asarray(d["kappa_sorted"]),
        edge_offsets=np.asarray(d["edge_offsets"]),
        edge_points=np.asarray(d["edge_points"]),
        bbox=tuple(d["bbox"]),
        n_unbounded_parabolas_skipped=int(d["n_unbounded_parabolas_skipped"]),
        n_unreliable_vertices=int(d["n_unreliable_vertices"]),
        engine_counters={k: int(d[k]) for k in ("n_exact_recomputed_vertices",
                         "n_exact_recomputed_edge_endpoints", "n_unreliable_edges_skipped")},
        num_sites=int(d["num_sites"]),
        num_voronoi_vertices=int(d["num_voronoi_vertices"]),
    )


def kappa_from_units(ui, uj, ul) -> float:
    """sigma_min of J = [(u_i-u_j)^T; (u_j-u_l)^T] computed in C++ (for tests)."""
    return float(_engine.kappa_from_units(list(map(float, ui)), list(map(float, uj)),
                                          list(map(float, ul))))


def kappa_invariant(ui, uj, ul) -> float:
    """max over the orderings of the triple of sigma_min(J) (label-invariant kappa)."""
    return float(_engine.kappa_invariant(list(map(float, ui)), list(map(float, uj)),
                                         list(map(float, ul))))
