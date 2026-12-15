"""Shared labelled-region conversion and unchanged candidate validation."""
import numpy as np
import shapely
from gvd_uav.data_types import Region
from gvd_uav.voronoi_wrapper import region_voronoi_vertices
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


def attempt_candidates(hulls, extent, tolerance):
    """Use the existing engine with its boundary checks; do not resolve overlaps."""
    try:
        result = region_voronoi_vertices(to_regions(hulls), bbox=extent, validate=True)
    except ValueError as exc:
        if 'intersect' not in str(exc) or 'pairwise disjoint' not in str(exc):
            raise
        return dict(status='rejected_intersecting_hull_boundaries', error=str(exc),
                    native_vertex_count=None, validated_candidate_count=None, candidates=None)
    checked = validate_vertices(result, hulls, extent, tolerance)
    valid = [r for r in checked if r['valid']]
    return dict(status='candidates_generated', error=None, native_vertex_count=len(result),
                validated_candidate_count=len(valid), candidates=checked)
