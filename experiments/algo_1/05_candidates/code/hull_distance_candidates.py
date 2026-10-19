"""Experimental numeric candidate search on unchanged, possibly overlapping hulls.

This is not the CGAL engine or a certified complete Voronoi construction.
Grid ownership seeds continuous nearest-polygon distance equations. No EDT,
centroid approximation, region merging, overlap removal or inward offset is used.
"""
from importlib import import_module
from itertools import combinations
from collections import Counter
import time
from types import SimpleNamespace

import numpy as np
import shapely
from scipy.optimize import least_squares

validate_vertices = import_module('experiments.algo_1.04_gvd.code.geometry').validate_vertices


def nearest_hull_labels(hulls, extent, gsd, step_px, progress=None):
    if not np.isfinite(step_px) or step_px <= 0 or not np.isfinite(gsd) or gsd <= 0:
        raise ValueError('Sampling step and GSD must be finite and positive')
    ids = np.array(sorted(hulls), dtype=np.int64)
    geometries = [hulls[int(i)] for i in ids]
    tree = shapely.STRtree(geometries)
    x0, x1, y0, y1 = np.asarray(extent)/gsd
    # Include image edges to seed junctions closer than half a sample to the border.
    xs = np.r_[x0, np.arange(x0+step_px/2, x1, step_px), x1]
    ys = np.r_[y0, np.arange(y0+step_px/2, y1, step_px), y1]
    labels = np.empty((len(ys), len(xs)), dtype=np.int64)
    for start in range(0, len(ys), 32):
        block_y = ys[start:start+32]
        xx, yy = np.meshgrid(xs, block_y)
        points = shapely.points(xx.ravel()*gsd, yy.ravel()*gsd)
        # Equal distances choose the smallest original ID, including inside overlaps.
        matches = tree.query_nearest(points, all_matches=True)
        order = np.lexsort((ids[matches[1]], matches[0]))
        query_ids = matches[0, order]
        first = np.r_[True, query_ids[1:] != query_ids[:-1]]
        chosen = order[first]
        owners = np.empty(len(points), dtype=np.int64)
        owners[matches[0, chosen]] = ids[matches[1, chosen]]
        labels[start:start+len(block_y)] = owners.reshape(len(block_y), len(xs))
        if progress and (start == 0 or start+32 >= len(ys) or start % 256 == 0):
            progress(f'grid {step_px:g} px: {min(start+32,len(ys))}/{len(ys)} rows')
    return labels, xs, ys


def junction_seeds(labels, xs, ys):
    """All three-ID subsets of each 2x2 nearest-hull ownership junction."""
    seeds = []
    for start in range(0, labels.shape[0]-1, 128):
        stop = min(start+128, labels.shape[0]-1)
        corners = np.stack((labels[start:stop, :-1], labels[start:stop, 1:],
                            labels[start+1:stop+1, :-1], labels[start+1:stop+1, 1:]))
        corners.sort(axis=0)
        count = 1 + np.count_nonzero(corners[1:] != corners[:-1], axis=0)
        rr, cc = np.nonzero(count >= 3)
        for row, col in zip(rr+start, cc):
            region_ids = sorted(set(map(int, labels[row:row+2, col:col+2].ravel())))
            for triple in combinations(region_ids, 3):
                seeds.append(dict(active_region_ids=list(triple),
                                  seed_px=[float((xs[col]+xs[col+1])/2), float((ys[row]+ys[row+1])/2)]))
    return seeds


def refine_seeds(hulls, seeds, extent, gsd, step_px, tie_tolerance_px=.001,
                 dedup_tolerance_px=.001, min_jacobian_singular_value=1e-8):
    lower = np.array([extent[0], extent[2]])/gsd
    upper = np.array([extent[1], extent[3]])/gsd
    accepted, attempts = [], []
    for seed in seeds:
        triple = seed['active_region_ids']
        geometries = np.array([hulls[i] for i in triple], dtype=object)
        start = np.array(seed['seed_px'])
        def equations(xy):
            distances = shapely.distance(geometries, shapely.Point(*(xy*gsd)))/gsd
            return distances[1:] - distances[0]
        fit = least_squares(equations, start,
                            bounds=(np.maximum(lower, start-4*step_px), np.minimum(upper, start+4*step_px)),
                            ftol=1e-12, xtol=1e-12, gtol=1e-12, max_nfev=150)
        singular_values = np.linalg.svd(fit.jac, compute_uv=False)
        audit = validate_vertices(SimpleNamespace(vertices=np.array([fit.x*gsd]),
                                  regions=np.array([triple])), hulls, extent, tie_tolerance_px*gsd)
        reason = None
        if not fit.success:
            reason = 'solver_not_converged'
        elif not audit or not audit[0]['valid']:
            reason = 'failed_exact_hull_distance_validation'
        elif singular_values[-1] <= min_jacobian_singular_value:
            reason = 'nonisolated_or_numerically_singular_tie'
        record = dict(seed, solution_px=fit.x.tolist(), solver_success=bool(fit.success),
                      residual_px=float(np.ptp(shapely.distance(geometries, shapely.Point(*(fit.x*gsd))))/gsd),
                      min_jacobian_singular_value=float(singular_values[-1]), rejection_reason=reason)
        attempts.append(record)
        if reason is None:
            candidate = dict(audit[0], numerical_backend='sampled_hull_distance_refinement',
                             min_jacobian_singular_value=float(singular_values[-1]))
            duplicate = any(c['active_region_ids'] == candidate['active_region_ids'] and
                            np.hypot(c['x_m']-candidate['x_m'], c['y_m']-candidate['y_m'])/gsd <= dedup_tolerance_px
                            for c in accepted)
            if not duplicate:
                accepted.append(candidate)
    accepted.sort(key=lambda r: (r['x_m'], r['y_m'], r['active_region_ids']))
    for index, candidate in enumerate(accepted):
        candidate['index'] = index
    return accepted, attempts


def search_candidates(hulls, extent, gsd, step_px, progress=None):
    if len(hulls) < 3 or any(g.is_empty or not g.is_valid or not g.equals(g.convex_hull) for g in hulls.values()):
        raise ValueError('At least three nonempty valid convex hulls are required')
    labels, xs, ys = nearest_hull_labels(hulls, extent, gsd, step_px, progress)
    seeds = junction_seeds(labels, xs, ys)
    candidates, attempts = refine_seeds(hulls, seeds, extent, gsd, step_px)
    return candidates, attempts, labels, xs, ys


def union_candidates(hulls, extent, gsd, steps=(2, 1, .5)):
    """Use identical multigrid search, union and tie-residual dedup as full image."""
    candidates, passes, artifacts = [], [], []
    for step in steps:
        start = time.perf_counter()
        found, attempts, labels, xs, ys = search_candidates(hulls, extent, gsd, step)
        new = 0
        for record in found:
            matches = [c for c in candidates if c['active_region_ids'] == record['active_region_ids']
                       and np.hypot(c['x_m']-record['x_m'], c['y_m']-record['y_m'])/gsd <= .001]
            if not matches:
                candidates.append(dict(record))
                new += 1
            elif record['tie_residual_m'] < matches[0]['tie_residual_m']:
                matches[0].update(record)
        passes.append(dict(step_px=step, candidate_count=len(found), new_in_union=new,
                           union_count=len(candidates), seed_count=len(attempts),
                           rejection_counts=dict(Counter(a['rejection_reason'] for a in attempts if a['rejection_reason'])),
                           seconds=time.perf_counter()-start))
        artifacts.append((step, attempts, labels, xs, ys))
    candidates.sort(key=lambda c:(c['x_m'], c['y_m'], c['active_region_ids']))
    for i, c in enumerate(candidates):
        c.update(index=i, candidate_type='numerically_refined_interior_order_three',
                 candidate_id_scope='this crop run only; not reference IDs')
    return candidates, passes, artifacts
