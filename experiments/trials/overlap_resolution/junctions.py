"""Approximate local junction and exterior nearest-set tie diagnostics.

No CGAL invocation and no claim of certified order-three Voronoi vertices.
All algorithms are evaluated with the same Euclidean raster evaluator.
"""
from itertools import combinations

import numpy as np
import shapely
from scipy import ndimage as ndi

from .common import DISTANCE_TOL


def _clusters(mask, grid, ids):
    groups, count = ndi.label(mask, structure=np.ones((3, 3), np.uint8))
    result = []
    for component, bounds in enumerate(ndi.find_objects(groups), 1):
        if bounds is None:
            continue
        rr, cc = np.nonzero(groups[bounds] == component)
        rr, cc = rr + bounds[0].start, cc + bounds[1].start
        x, y = grid.centers(rr, cc)
        # Actual member nearest the centroid: never pick a point outside the cluster.
        pos = np.argmin((x - x.mean()) ** 2 + (y - y.mean()) ** 2)
        result.append(dict(region_ids=list(map(int, ids)), x_m=float(x[pos]), y_m=float(y[pos]),
                           row=int(rr[pos]), col=int(cc[pos]), support_pixels=len(rr)))
    return result


def local_junctions(labels, grid):
    """Distinct positive IDs in a 3x3 neighborhood, clustered per ID tuple."""
    if labels.size == 0:
        return dict(triple=[], higher_order=[])
    h, w = labels.shape
    padded = np.pad(labels, 1)
    neighbors = np.stack([padded[dr:dr+h, dc:dc+w] for dr in range(3) for dc in range(3)])
    neighbors.sort(axis=0)
    first = (neighbors > 0) & np.concatenate([np.ones((1, h, w), bool), neighbors[1:] != neighbors[:-1]])
    count = first.sum(axis=0)
    rr, cc = np.nonzero(count >= 3)
    if not len(rr):
        return dict(triple=[], higher_order=[])
    values = neighbors[:, rr, cc]
    distinct = first[:, rr, cc]
    # Only junction pixels enter Python tuple grouping, not the full image.
    masks = {}
    for column, (row, col) in enumerate(zip(rr, cc)):
        ids = tuple(int(v) for v in values[:, column][distinct[:, column]])
        if ids not in masks:
            masks[ids] = []
        masks[ids].append((row, col))
    result = dict(triple=[], higher_order=[])
    for ids, pixels in sorted(masks.items()):
        mask = np.zeros(labels.shape, bool)
        rc = np.asarray(pixels)
        mask[rc[:, 0], rc[:, 1]] = True
        result["triple" if len(ids) == 3 else "higher_order"].extend(_clusters(mask, grid, ids))
    return result


def match_junctions(before, after, *, radius_m):
    """Deterministic one-to-one, shortest-distance matching of equal ID tuples."""
    candidates = []
    for i, a in enumerate(before):
        for j, b in enumerate(after):
            if a["region_ids"] == b["region_ids"]:
                distance = float(np.hypot(a["x_m"] - b["x_m"], a["y_m"] - b["y_m"]))
                if distance <= radius_m + 1e-12:
                    candidates.append((distance, i, j))
    used_a, used_b, matches = set(), set(), []
    for distance, i, j in sorted(candidates):
        if i not in used_a and j not in used_b:
            used_a.add(i); used_b.add(j)
            matches.append(dict(before=i, after=j, displacement_m=distance, region_ids=before[i]["region_ids"]))
    return dict(baseline_count=len(before), resolved_count=len(after), matched_count=len(matches),
                lost_count=len(before) - len(matches), new_count=len(after) - len(matches),
                retention=None if not before else len(matches) / len(before),
                matches=matches, radius_m=radius_m)


def exterior_ties(labels, grid, geometries, *, tie_px=2.):
    """Stream four closest distinct regions over the entire observation grid.

    Distances are exact between centers, not to continuous polygon boundaries.
    Representatives must also pass a continuous-geometry distance/gap check.
    """
    if len(geometries) < 3 or labels.size == 0:
        return dict(triple=[], higher_order_pixels=0, tie_px=tie_px, continuous_verified_count=0)
    best = np.full((4, *labels.shape), np.inf)
    ids = np.zeros((4, *labels.shape), np.int64)
    for ident in sorted(geometries):
        seeds = labels == ident
        if not seeds.any():
            raise ValueError(f"exterior diagnostic missing raster region {ident}")
        distances = ndi.distance_transform_edt(~seeds)
        candidate_id = np.full(labels.shape, ident, np.int64)
        for rank in range(4):
            win = distances < best[rank]
            old_d, old_id = best[rank][win].copy(), ids[rank][win].copy()
            best[rank][win] = distances[win]
            ids[rank][win] = candidate_id[win]
            distances[win], candidate_id[win] = old_d, old_id
    x, y = grid.centers(np.arange(labels.shape[0])[:, None], np.arange(labels.shape[1])[None, :])
    union = shapely.union_all(list(geometries.values()))
    outside = ~shapely.intersects_xy(union, x, y)
    tie = outside & (best[2] - best[0] <= tie_px + DISTANCE_TOL)
    strict = tie & (best[3] - best[2] > tie_px + DISTANCE_TOL)
    higher = tie & ~strict
    rr, cc = np.nonzero(strict)
    tuples = np.sort(ids[:3, rr, cc], axis=0).T
    records = []
    if len(tuples):
        unique, inverse = np.unique(tuples, axis=0, return_inverse=True)
        for group, triple in enumerate(unique):
            mask = np.zeros(labels.shape, bool)
            chosen = inverse == group
            mask[rr[chosen], cc[chosen]] = True
            records.extend(_clusters(mask, grid, triple))
    verified = 0
    for record in records:
        point = shapely.Point(record["x_m"], record["y_m"])
        distances = sorted((float(g.distance(point)), int(k)) for k, g in geometries.items())
        nearest_ids = sorted(k for _, k in distances[:3])
        band = tie_px * grid.gsd
        spread = distances[2][0] - distances[0][0]
        margin = float("inf") if len(distances) == 3 else distances[3][0] - distances[2][0]
        passed = bool(not union.intersects(point) and distances[0][0] > 0
                      and nearest_ids == record["region_ids"]
                      and spread <= band + 1e-10 and margin > band + 1e-10)
        record.update(continuous_verified=passed, nearest_distance_m=distances[0][0],
                      three_distance_spread_m=spread, fourth_margin_m=None if np.isinf(margin) else margin)
        verified += passed
    return dict(triple=records, higher_order_pixels=int(higher.sum()), tie_px=tie_px,
                continuous_verified_count=verified,
                interpretation="approximate exterior nearest-set tie witnesses; not certified Voronoi vertices")


def diagnose(prepared, labels, outputs, *, baseline=None):
    if baseline is None:
        baseline = dict(local=local_junctions(prepared.original_labels, prepared.grid),
                        exterior=exterior_ties(prepared.original_labels, prepared.grid, prepared.originals))
    local = local_junctions(labels, prepared.grid)
    exterior = exterior_ties(labels, prepared.grid, outputs)
    match = dict(local=match_junctions(baseline["local"]["triple"], local["triple"], radius_m=2 * prepared.grid.gsd),
                 exterior=match_junctions(baseline["exterior"]["triple"], exterior["triple"], radius_m=2 * prepared.grid.gsd),
                 verified_exterior=match_junctions(
                     [r for r in baseline["exterior"]["triple"] if r["continuous_verified"]],
                     [r for r in exterior["triple"] if r["continuous_verified"]], radius_m=2 * prepared.grid.gsd))
    return dict(baseline=baseline, resolved=dict(local=local, exterior=exterior), matching=match)
