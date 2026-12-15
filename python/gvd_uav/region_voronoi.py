"""STEP 2 of the pipeline: the generalized Voronoi diagram of the sets {C_k}.

Given the validated family {C_k} (STEP 1, ``canopy_regions``), CGAL
(Segment_Delaunay_graph_2 over the labelled boundary segments) returns
    * the EDGES of Vor{C_k}: bisectors {d_i = d_j <= d_l, l != i, j} between two
      distinct regions, sampled exactly on CGAL's primal (segments, rays,
      lines, parabolic arcs), clipped to Omega;
    * the order-3 VERTICES x* (Definition 9.1) with rho*, y_k, kappa, m.
The CELLS V_k = {x in Omega : d_k(x) <= d_l(x) for all l} are then assembled
as the faces of the planar subdivision formed by these edges and the boundary
of Omega (shapely polygonize; no distance computation is involved in forming
the faces).  Each face contains exactly one component of some C_k and is
labelled by it; V_k is the union of the faces labelled k.

Checks returned in ``report``: the cells partition Omega (area balance),
C_k is contained in V_k, and each order-3 vertex lies on the boundaries of
the three cells V_i, V_j, V_l.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict

import numpy as np
import shapely
from shapely.geometry import LineString, box
from shapely.ops import polygonize, unary_union

from .canopy_regions import CanopyRegions
from .data_types import GVDVertices
from .voronoi_wrapper import region_voronoi_vertices


@dataclass
class RegionVoronoiDiagram:
    C: CanopyRegions                        # STEP 1 output (the sites)
    gvd: GVDVertices                        # edges + order-3 vertices from CGAL
    cells: Dict[int, object] = field(default_factory=dict)   # k -> V_k (shapely)
    report: Dict[str, object] = field(default_factory=dict)


def generalized_voronoi_of_regions(C: CanopyRegions, compute_cells: bool = True,
                                   parabola_step: float = 0.05, snap: float = 1e-6
                                   ) -> RegionVoronoiDiagram:
    """STEP 2: Vor{C_k} on Omega = C.domain (requires K >= 3)."""
    if C.K < 3:
        raise ValueError("Definition 9.1 needs at least three regions C_k")
    x0, x1, y0, y1 = C.domain
    gvd = region_voronoi_vertices(C.regions, bbox=(x0, x1, y0, y1), parabola_step=parabola_step)
    D = RegionVoronoiDiagram(C, gvd)
    D.report = {"n_edges": int(len(gvd.edge_pairs)),
                "n_region_pairs_adjacent": int(len({tuple(p) for p in gvd.edge_pairs})),
                "n_order3_vertices": len(gvd),
                "n_unbounded_parabolas_skipped": gvd.n_unbounded_parabolas_skipped,
                "n_unreliable_vertices_dropped": gvd.n_unreliable_vertices,
                **(gvd.engine_counters or {})}
    if not compute_cells:
        return D

    omega = box(x0, y0, x1, y1)
    lines = [LineString(pl) for pl in gvd.edge_polylines() if len(pl) >= 2]
    net = shapely.set_precision(unary_union(lines + [omega.exterior]), snap)
    net = unary_union(net.intersection(omega.buffer(snap)))
    faces = list(polygonize(net))
    tree = shapely.STRtree(list(C.geoms.values()))
    keys = list(C.geoms)
    gl = list(C.geoms.values())
    parts: Dict[int, list] = {k: [] for k in keys}
    unlabelled = 0
    for f in faces:
        cand = tree.query(f)
        best, best_a = None, 0.0
        for c in cand:
            a = f.intersection(gl[c]).area
            if a > best_a:
                best, best_a = keys[c], a
        if best is None:                   # sliver face without a region inside
            unlabelled += 1
            continue
        parts[best].append(f)
    D.cells = {k: unary_union(v) for k, v in parts.items() if v}
    area_cells = sum(g.area for g in D.cells.values())
    inside = [C.geoms[k].intersection(D.cells[k]).area / C.geoms[k].area
              for k in D.cells if C.geoms[k].area > 0]
    # each order-3 vertex must lie on the boundary of V_i, V_j, V_l
    on_bd = []
    for v in range(len(gvd)):
        p = shapely.Point(gvd.vertices[v])
        if not omega.contains(p):          # vertices outside Omega: cells are clipped to Omega
            continue
        on_bd.append(max(D.cells[int(k)].boundary.distance(p) if int(k) in D.cells else np.inf
                         for k in gvd.regions[v]))
    D.report.update({
        "n_faces": len(faces), "n_unlabelled_faces": unlabelled, "n_cells": len(D.cells),
        "area_balance_rel_err": float(abs(area_cells - omega.area) / omega.area),
        "C_k_in_V_k_min_fraction": float(min(inside)) if inside else None,
        "vertex_on_3_cell_boundaries_max_dist_m": float(max(on_bd)) if on_bd else None,
    })
    return D
