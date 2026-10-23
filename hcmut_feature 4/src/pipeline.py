"""Full-reference segmentation -> global sites -> detected vertices, without descriptors."""
from __future__ import annotations

from collections import Counter
import ctypes
from dataclasses import asdict
import gc
from importlib.metadata import version
import json
from pathlib import Path
import sys
import time

import numpy as np
import shapely
from shapely.affinity import translate

from gvd_uav.image_io import SegmentationParams, segment_rgb

from .common import PROJECT, REPOSITORY, contained, new_run, read_json, sha, write_csv, write_json
from .geo import request_geo
from .geometry import audit_point, detect, extract_sites, site_geojson

FIELDS = ['raw_id', 'vertex_id', 'x_px', 'y_px', 'analysis_global_u_px', 'analysis_global_v_px',
    'site_i', 'site_j', 'site_k', 'nearest_site_ids', 'tied_site_ids', 'tie_distance', 'tie_residual',
    'd1', 'd2', 'd3', 'fourth_nearest_distance', 'fourth_gap', 'active_fourth_margin',
    'vertex_type', 'status', 'reject_reason', 'step_analysis_px', 'discovered_grid_steps',
    'longitude', 'latitude', 'easting_m', 'northing_m', 'coordinate_reference_system', 'source_sha256',
    'solver_success', 'min_jacobian_singular_value', 'valid_mask_member', 'outside_union', 'interior']


def peak_rss():
    class Memory(ctypes.Structure):
        _fields_ = [('cb', ctypes.c_ulong), ('faults', ctypes.c_ulong)] + [(n, ctypes.c_size_t) for n in
            ('peak', 'working', 'quota_peak_paged', 'quota_paged', 'quota_peak_nonpaged', 'quota_nonpaged', 'pagefile', 'peak_pagefile')]
    memory = Memory()
    memory.cb = ctypes.sizeof(memory)
    current = ctypes.windll.kernel32.GetCurrentProcess
    current.restype = ctypes.c_void_p
    fn = ctypes.windll.psapi.GetProcessMemoryInfo
    fn.argtypes = [ctypes.c_void_p, ctypes.POINTER(Memory), ctypes.c_ulong]
    if not fn(current(), ctypes.byref(memory), memory.cb):
        raise OSError('Cannot measure peak process working set')
    return int(memory.peak)


def source_hashes():
    paths = list((PROJECT/'src').glob('*.py'))+list((PROJECT/'scripts').glob('*'))+[PROJECT/'configs/m1_reference.json']
    paths += [REPOSITORY/name for name in ['python/gvd_uav/image_io.py', 'python/gvd_uav/canopy_regions.py',
        'python/gvd_uav/uav_localization.py', 'python/gvd_uav/data_types.py',
        'experiments/algo_1/04_gvd/code/geometry.py', 'experiments/algo_1/05_candidates/code/hull_distance_candidates.py']]
    return {p.relative_to(REPOSITORY).as_posix(): sha(p) for p in paths if p.is_file()}


def choose_pilot(rgb, valid, size):
    """Deterministic reference-only scene selection; no query inputs."""
    h, w = valid.shape
    for row in range(0, h-size+1, size):
        for col in range(0, w-size+1, size):
            block = rgb[row:row+size, col:col+size].astype(np.int16)
            fraction = float(valid[row:row+size, col:col+size].mean())
            green = float(np.mean(2*block[..., 1]-block[..., 0]-block[..., 2] > 5))
            if fraction >= .999 and green >= .05:
                return [col, row, size, size], dict(valid_fraction=fraction, exg_above_5_fraction=green)
    raise ValueError('No reference-only pilot region satisfies the frozen selection rule')


def seam_audit(labels, xs, ys, sites, gsd, step):
    """Direct all-sites checks on both sides of internal 32-row query batches."""
    ids = np.array(sorted(sites))
    geometries = np.array([sites[int(i)] for i in ids], dtype=object)
    records = []
    for boundary in range(32, len(ys), 32):
        for row in (boundary-1, boundary):
            for col in sorted({0, len(xs)//2, len(xs)-1}):
                point = shapely.Point(xs[col]*gsd, ys[row]*gsd)
                distances = shapely.distance(geometries, point)
                expected = int(ids[np.lexsort((ids, distances))[0]])
                actual = int(labels[row, col])
                records.append(dict(step_analysis_px=step, row=row, col=col, actual_site_id=actual,
                    direct_global_site_id=expected, passed=actual == expected))
    if not all(r['passed'] for r in records):
        raise ValueError('Internal batch seam ownership differs from global nearest-set distance')
    return records


def map_vertices(raw, roi, frame):
    if not raw:
        return dict(count=0, passed=True)
    gsd, height = frame['gsd_m'], roi[3]
    u = np.array([r['analysis_x_px']+roi[0] for r in raw])
    v = np.array([height-r['analysis_y_px_lower_left']+roi[1] for r in raw])
    a, b, c, d, e, f = frame['analysis_affine']
    utm = np.column_stack([a*u+b*v+c, d*u+e*v+f])
    projected = np.asarray(request_geo('map', points=utm.tolist(), native_affine=frame['native_affine'], inverse=True)['result'])
    restored = np.asarray(request_geo('map', points=projected[:, :2].tolist(), native_affine=frame['native_affine'])['result'])
    error = float(np.max(np.abs(restored[:, 2:]-utm)))
    if error > 1e-6:
        raise ValueError('Vertex geographic round-trip failed')
    for row, uv, geo, en in zip(raw, np.c_[u, v], projected, utm):
        inside = 0 <= geo[0] <= frame['native_size_wh'][0] and 0 <= geo[1] <= frame['native_size_wh'][1]
        if row['status'] == 'retained' and not inside:
            raise ValueError('Retained vertex maps outside native R')
        row.update(x_px=float(geo[0]), y_px=float(geo[1]), longitude=float(geo[2]), latitude=float(geo[3]),
            easting_m=float(en[0]), northing_m=float(en[1]), analysis_global_u_px=float(uv[0]), analysis_global_v_px=float(uv[1]),
            coordinate_reference_system='EPSG:32648', source_sha256=frame['source_sha256'])
    return dict(count=len(raw), passed=True, max_roundtrip_utm_error_m=error, native_extent_checked_for_retained=True)


def process(prepared, config, *, full=False, pilot_proof=None):
    started = time.perf_counter()
    prepared = contained(prepared)
    frame = read_json(prepared/'frame.json')
    if sha(prepared/'rgb.npy') != frame['image_sha256'] or sha(prepared/'valid.npy') != frame['mask_sha256']:
        raise ValueError('Prepared full-reference raster changed')
    if frame['gsd_m'] != config['analysis_gsd_m']:
        raise ValueError('Prepared resolution differs from frozen configuration')
    if full:
        if pilot_proof is None:
            raise ValueError('A successful pilot verification report is required before full processing')
        proof = read_json(pilot_proof)
        if proof.get('stage') != 'pilot' or proof.get('status') != 'passed' or proof['source_sha256'] != frame['source_sha256']:
            raise ValueError('Pilot prerequisite failed')
        if proof.get('config_sha256') != sha(PROJECT/'configs/m1_reference.json'):
            raise ValueError('Full execution requires the same pilot configuration')
    rgb_source = np.load(prepared/'rgb.npy', mmap_mode='r')
    valid_source = np.load(prepared/'valid.npy', mmap_mode='r')
    roi, selection = ([0, 0, *frame['size_wh']], dict(rule='entire global analysis raster')) if full else choose_pilot(rgb_source, valid_source, config['pilot_size_px'])
    col, row, w, h = roi
    rgb = np.asarray(rgb_source[row:row+h, col:col+w]).copy()
    valid = np.asarray(valid_source[row:row+h, col:col+w]).copy()
    del rgb_source, valid_source
    stage = 'full' if full else 'pilot'
    ident, paths = new_run(stage)
    hashes = source_hashes()
    write_json(paths['metadata']/'config_snapshot.json', dict(config=config, frame=frame, roi_analysis_ul=roi,
        selection=selection, source_sha256=hashes, prepared=str(prepared), python=sys.version,
        versions={n: version(n) for n in ('numpy', 'scipy', 'scikit-image', 'shapely', 'Pillow')}))
    log = (paths['logs']/'progress.jsonl').open('x', encoding='utf-8')
    def progress(message):
        event = dict(seconds=time.perf_counter()-started, message=message, peak_rss_bytes=peak_rss())
        log.write(json.dumps(event)+'\n')
        log.flush()
        print(message, flush=True)
    progress(f'{stage}: {w}x{h}, global analysis ROI {roi}')
    tick = time.perf_counter()
    segmentation = segment_rgb(rgb.astype(np.float64)/255, frame['gsd_m'], SegmentationParams(veg_feature='lab', region_mode='crowns'))
    threshold = segmentation.veg_threshold
    labels = segmentation.raster.labels.copy()
    labels[~valid] = 0
    segmentation_seconds = time.perf_counter()-tick
    write_json(paths['segmentation']/'policy.json', dict(parameters=asdict(SegmentationParams()), threshold=threshold,
        otsu_domain='whole analysis rectangle, including white invalid pixels', mask_applied='zero invalid labels after unchanged segmentation',
        valid_pixels=int(valid.sum()), invalid_pixels=int((~valid).sum())))
    del segmentation
    gc.collect()
    tick = time.perf_counter()
    used, originals, sites, site_report = extract_sites(labels, frame['gsd_m'])
    del labels
    site_seconds = time.perf_counter()-tick
    if len(sites) < 3:
        raise ValueError('Fewer than three valid global compact sites')
    np.save(paths['segmentation']/'global_labels.npy', used, allow_pickle=False)
    np.save(paths['segmentation']/'valid_mask.npy', valid, allow_pickle=False)
    write_json(paths['compact_sets']/'original_regions_analysis_m.geojson', site_geojson(originals))
    write_json(paths['compact_sets']/'hull_sites_analysis_m.geojson', site_geojson(sites))
    east_offset = frame['analysis_affine'][2]+col*frame['gsd_m']
    # Local geometry +y up; origin is the lower-left of this analysis ROI.
    north_offset = frame['analysis_affine'][5]+frame['analysis_affine'][4]*(row+h)
    utm_sites = {k: translate(g, east_offset, north_offset) for k, g in sites.items()}
    geojson = site_geojson(utm_sites)
    geojson['coordinate_frame'] = 'EPSG:32648 projected metres (GeoJSON-style geometry; not RFC7946 lon/lat)'
    write_json(paths['compact_sets']/'hull_sites_utm.geojson', geojson)
    write_json(paths['compact_sets']/'site_records.json', site_report)
    progress(f'{len(sites)} complete compact hull sites; segmentation {segmentation_seconds:.2f}s; contour extraction {site_seconds:.2f}s')
    seams, grid_outputs = [], []
    def save_grid(step, ownership, xs, ys):
        seams.extend(seam_audit(ownership, xs, ys, sites, frame['gsd_m'], step))
        path = paths['gvd']/f'global_nearest_site_step_{step:g}.npz'
        np.savez_compressed(path, labels=ownership.astype(np.int32), xs_analysis_px=xs, ys_analysis_px=ys)
        grid_outputs.append(str(path))
    tick = time.perf_counter()
    identity = dict(source=frame['source_sha256'], analysis_affine=frame['analysis_affine'], roi=roi)
    raw, retained, passes = detect(sites, [w, h], valid, config, identity, save_grid, progress)
    detection_seconds = time.perf_counter()-tick
    geography = map_vertices(raw, roi, frame)
    for vertex in retained:
        vertex['discovered_grid_steps'] = sorted({r['step_analysis_px'] for r in raw if r['vertex_id'] == vertex['vertex_id']})
        audit = audit_point([vertex['x_m'], vertex['y_m']], [vertex['site_i'], vertex['site_j'], vertex['site_k']],
            sites, (0, w*frame['gsd_m'], 0, h*frame['gsd_m']), config['tie_tolerance_analysis_px']*frame['gsd_m'])
        if not audit['exact_geometry_valid']:
            raise ValueError('Independent all-sites retained-vertex revalidation failed')
    write_csv(paths['vertices']/'raw_detections.csv', raw, FIELDS)
    write_csv(paths['vertices']/'retained_vertices.csv', retained, FIELDS)
    rejected = [r for r in raw if r['status'] != 'retained']
    write_csv(paths['vertices']/'rejected_candidates.csv', rejected, FIELDS)
    write_csv(paths['geo']/'retained_vertices_utm.csv', retained, FIELDS)
    write_json(paths['gvd']/'search_passes.json', passes)
    write_csv(paths['diagnostics']/'batch_seam_audit.csv', seams,
        ['step_analysis_px', 'row', 'col', 'actual_site_id', 'direct_global_site_id', 'passed'])
    from .visualize import figures
    figures(rgb, used, valid, sites, raw, retained, grid_outputs[0], paths['figures'], frame['gsd_m'])
    if source_hashes() != hashes:
        raise ValueError('Implementation/configuration changed during run')
    summary = dict(status='passed', stage=stage, run_id=ident, config_sha256=sha(PROJECT/'configs/m1_reference.json'),
        source_sha256=frame['source_sha256'], full_reference_spatial_coverage=full,
        native_resolution_segmentation=False, mathematical_completeness_certified=False,
        analysis_gsd_m=frame['gsd_m'], roi_analysis_ul=roi, processed_pixels=w*h,
        processed_valid_pixels=int(valid.sum()), processed_valid_area_m2=float(valid.sum()*frame['gsd_m']**2),
        compact_set_count=len(sites), rejected_site_count=sum(r['status'] != 'ready' for r in site_report),
        raw_seed_attempt_count=len(raw), valid_geometry_detection_count=sum(r['status'] in ('retained', 'duplicate') for r in raw),
        retained_vertex_count=len(retained), rejected_or_duplicate_count=len(rejected),
        rejected_reason_counts=dict(Counter(r['reject_reason'] for r in rejected)),
        higher_order_ambiguous_count=sum(r['vertex_type'] == 'higher_order_ambiguous' for r in raw),
        geography=geography, retained_georeferenced_count=len(retained),
        all_retained_revalidated_against_all_sites=True, global_site_universe_shared=True,
        geometry_tiles_used=False, halo_policy='not applicable: one global segmentation and complete sites; only I/O/query batching',
        batch_seam_samples=len(seams), batch_seam_failures=0,
        clustering=config['spatial_clustering'], source_segmentation_threshold=threshold,
        segmentation_seconds=segmentation_seconds, site_extraction_seconds=site_seconds,
        detection_seconds=detection_seconds, total_seconds=time.perf_counter()-started, process_peak_rss_bytes=peak_rss(),
        descriptors_computed=False, queries_processed=False, gallery_images_created=False,
        limitations=[config['completeness'], 'vegetation segmentation on mixed urban scenes is not semantic ground truth',
            'convex hull overlaps retained unchanged; higher-order/singular ties rejected explicitly',
            'reviewed invalid pixels clipped after segmentation; their white values still affect global Otsu',
            'boundary-constrained pairwise vertices not implemented', 'georeference is internally verified, not surveyed accuracy'])
    write_json(paths['diagnostics']/'verification.json', summary)
    progress(f'Complete {stage}: {len(raw)} seed attempts, {len(retained)} retained vertices')
    log.close()
    artifacts = {p.relative_to(PROJECT).as_posix(): sha(p) for directory in paths.values() for p in directory.rglob('*') if p.is_file()}
    write_json(paths['metadata']/'manifest.json', dict(complete=True, run_id=ident, artifacts=artifacts, source_hashes=hashes))
    print(json.dumps(summary, indent=2))
    print('VERIFICATION', paths['diagnostics']/'verification.json', flush=True)
    return summary
