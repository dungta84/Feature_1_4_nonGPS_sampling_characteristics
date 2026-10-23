"""Global compact-set geometry using existing Feature 4 numerical primitives."""
from __future__ import annotations

from collections import Counter
import hashlib
from importlib import import_module
import json
import time

import numpy as np
from scipy import ndimage
import shapely
from shapely.geometry import Point, mapping

from gvd_uav.data_types import GeoRaster
from gvd_uav.uav_localization import masks_to_regions, separate_touching
from gvd_uav.canopy_regions import region_geometry

legacy = import_module('experiments.algo_1.05_candidates.code.hull_distance_candidates')


def extract_sites(labels, gsd):
    """Global separation once; bounded per-site contours match whole-image code.

    Objects are not cut by geometry tiles. Bounding boxes contain complete global
    labels; local origin offsets preserve exactly the original contour lattice.
    """
    used = separate_touching(labels)
    h, _ = used.shape
    originals, hulls, reports = {}, {}, []
    for ident, slices in enumerate(ndimage.find_objects(used), 1):
        if slices is None:
            continue
        rr, cc = slices
        local = np.where(used[rr, cc] == ident, ident, 0).astype(np.int32)
        zeros = np.zeros(local.shape)
        # Extract on an exact half-pixel lattice first. Compose integer ROI
        # offsets before multiplying by GSD, matching the full-image arithmetic
        # and avoiding tiny offset-association differences in convex hulls.
        raster = GeoRaster(zeros, zeros, 1., labels=local)
        regions = masks_to_regions(raster, min_pixels=4)
        if not regions:
            reports.append(dict(site_id=ident, status='rejected_fewer_than_4_pixels', pixel_count=int(np.count_nonzero(local))))
            continue
        if len(regions) != 1 or regions[0].region_id != ident:
            raise ValueError('Site identity changed during contour extraction')
        regions[0].rings = [(ring+np.array([cc.start, h-rr.stop]))*gsd for ring in regions[0].rings]
        geometry = region_geometry(regions[0])
        hull = geometry.convex_hull
        if geometry.is_empty or not geometry.is_valid or hull.geom_type != 'Polygon' or not hull.is_valid:
            raise ValueError(f'Invalid compact-set geometry for label {ident}')
        originals[ident], hulls[ident] = geometry, hull
        reports.append(dict(site_id=ident, status='ready', original_area_m2=geometry.area, hull_area_m2=hull.area,
            pixel_count=int(np.count_nonzero(local)), component_type=geometry.geom_type,
            complete_label_bbox_rc=[rr.start, cc.start, rr.stop, cc.stop]))
    return used, originals, hulls, reports


def site_geojson(sites):
    return dict(type='FeatureCollection', coordinate_frame='local analysis metres; origin lower-left, +y up',
        features=[dict(type='Feature', properties=dict(site_id=ident, area_m2=geometry.area), geometry=mapping(geometry))
                  for ident, geometry in sorted(sites.items())])


def audit_point(xy_m, active, sites, extent, tolerance_m):
    """Independent all-sites nearest identities and higher-order tie diagnosis."""
    ids = np.array(sorted(sites), dtype=np.int64)
    geometries = np.array([sites[int(i)] for i in ids], dtype=object)
    point = Point(*xy_m)
    distances = shapely.distance(geometries, point)
    order = np.lexsort((ids, distances))
    nearest = distances[order]
    active_distances = np.array([distances[np.flatnonzero(ids == i)[0]] for i in active])
    fourth = float(nearest[3]) if len(nearest) > 3 else None
    tied = ids[distances <= nearest[0]+tolerance_m].tolist()
    outside = bool(np.all(distances > 0))
    interior = extent[0] < xy_m[0] < extent[1] and extent[2] < xy_m[1] < extent[3]
    remaining = [distances[j] for j, ident in enumerate(ids) if ident not in active]
    margin = float(min(remaining)-max(active_distances)) if remaining else None
    residual = float(np.ptp(active_distances))
    valid = (interior and outside and len(set(active)) == 3 and residual <= tolerance_m
             and (margin is None or margin > tolerance_m))
    return dict(site_i=int(active[0]), site_j=int(active[1]), site_k=int(active[2]),
        nearest_site_ids=ids[order[:4]].tolist(), tied_site_ids=tied,
        d1=float(nearest[0]), d2=float(nearest[1]), d3=float(nearest[2]),
        fourth_nearest_distance=fourth, fourth_gap=None if fourth is None else float(fourth-nearest[2]),
        active_fourth_margin=margin, tie_distance=float(np.mean(active_distances)), tie_residual=residual,
        outside_union=outside, interior=bool(interior), exact_geometry_valid=bool(valid),
        vertex_type='higher_order_ambiguous' if len(tied) > 3 else 'interior_order_three')


def stable_id(prefix, identity):
    encoded = json.dumps(identity, sort_keys=True, separators=(',', ':')).encode()
    return prefix+'_'+hashlib.sha256(encoded).hexdigest()[:20]


def unique_candidates(raw, tolerance_px, gsd, identity):
    """Dedup only same active sites at numerical tolerance; preserve raw ledger."""
    accepted = [r for r in raw if r['status'] == 'valid_detection']
    accepted.sort(key=lambda r: (r['tie_residual'], r['x_m'], r['y_m'], r['raw_id']))
    representatives = []
    for row in accepted:
        triple = [row['site_i'], row['site_j'], row['site_k']]
        duplicate = next((r for r in representatives if [r['site_i'], r['site_j'], r['site_k']] == triple
                          and np.hypot(r['x_m']-row['x_m'], r['y_m']-row['y_m']) <= tolerance_px*gsd), None)
        if duplicate is not None:
            row.update(status='duplicate', reject_reason='duplicate_numerical_discovery', vertex_id=duplicate['vertex_id'])
            continue
        row['vertex_id'] = stable_id('v', [identity, triple, round(row['x_m']/gsd, 6), round(row['y_m']/gsd, 6)])
        row.update(status='retained', reject_reason=None)
        representatives.append(row)
    representatives.sort(key=lambda r: r['vertex_id'])
    if len({r['vertex_id'] for r in representatives}) != len(representatives):
        raise ValueError('Vertex ID collision')
    return representatives


def detect(sites, size_wh, valid_mask, config, identity, save_grid=None, progress=print):
    """Every seed/refinement uses the same full site universe at every grid step."""
    gsd = config['analysis_gsd_m']
    extent = (0, size_wh[0]*gsd, 0, size_wh[1]*gsd)
    raw, passes = [], []
    for step in config['grid_steps_analysis_px']:
        started = time.perf_counter()
        labels, xs, ys = legacy.nearest_hull_labels(sites, extent, gsd, step, progress)
        seeds = legacy.junction_seeds(labels, xs, ys)
        if save_grid:
            save_grid(step, labels, xs, ys)
        del labels, xs, ys
        _, attempts = legacy.refine_seeds(sites, seeds, extent, gsd, step,
            tie_tolerance_px=config['tie_tolerance_analysis_px'],
            dedup_tolerance_px=config['dedup_tolerance_analysis_px'],
            min_jacobian_singular_value=config['minimum_jacobian_singular_value'])
        for attempt in attempts:
            xy_px = np.array(attempt['solution_px'])
            xy_m = xy_px*gsd
            record = audit_point(xy_m, attempt['active_region_ids'], sites, extent, config['tie_tolerance_analysis_px']*gsd)
            col, row = int(np.floor(xy_px[0])), int(np.floor(size_wh[1]-xy_px[1]))
            in_mask = 0 <= row < valid_mask.shape[0] and 0 <= col < valid_mask.shape[1] and bool(valid_mask[row, col])
            reason = attempt['rejection_reason']
            if record['vertex_type'] == 'higher_order_ambiguous':
                reason = 'higher_order_tie'
            elif not record['exact_geometry_valid']:
                reason = reason or 'all_sites_geometry_validation_failed'
            elif not in_mask:
                reason = 'outside_reviewed_valid_domain'
            record.update(raw_id=stable_id('raw', [identity, step, attempt['active_region_ids'], attempt['seed_px']]),
                vertex_id=None, x_m=float(xy_m[0]), y_m=float(xy_m[1]), analysis_x_px=float(xy_px[0]),
                analysis_y_px_lower_left=float(xy_px[1]), step_analysis_px=step,
                seed_px=attempt['seed_px'], solver_success=attempt['solver_success'],
                min_jacobian_singular_value=attempt['min_jacobian_singular_value'],
                valid_mask_member=bool(in_mask), status='valid_detection' if reason is None else 'rejected', reject_reason=reason)
            raw.append(record)
        passes.append(dict(step_px=step, seed_attempts=len(attempts), seconds=time.perf_counter()-started,
            reasons=dict(Counter(r['rejection_reason'] for r in attempts))))
        progress(f'Grid {step:g}px finished: {len(seeds)} seeds; {passes[-1]["seconds"]:.2f}s')
    retained = unique_candidates(raw, config['dedup_tolerance_analysis_px'], gsd, identity)
    return raw, retained, passes
