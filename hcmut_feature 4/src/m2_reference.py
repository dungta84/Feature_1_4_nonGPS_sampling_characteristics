"""Describe immutable M1 vertices using the existing experimental 128D kernel."""
from __future__ import annotations

from collections import Counter
from importlib import import_module
import time

import numpy as np
from experiments.algo_1.common import descriptor_config, paper_example_fields

from .common import read_json, sha, write_csv, write_json
from . import m2_io as io
from .pipeline import peak_rss

kernel = import_module('experiments.algo_1.descriptor')
bins = import_module('experiments.algo_1.bins')


def support(center, valid, radius):
    h, w = valid.shape
    x, y = np.asarray(center, dtype=float)
    if not np.isfinite([x, y]).all() or not (0 <= x <= w and 0 <= y <= h):
        return 'outside_image', 0, 0
    if not (radius <= x <= w-radius and radius <= y <= h-radius):
        return 'insufficient_image_support', 0, 0
    cells, values, _, _ = kernel.descriptor_samples(center, valid, valid, np.linspace(0, radius, 5))
    invalid = int(np.count_nonzero(values != 1))
    return ('invalid_reference_support' if invalid else None), len(cells), invalid


def independent_spot_check(center, phi, appearance, radius, expected):
    # Full-frame membership predicates independently accumulate existing fields.
    h, w = phi.shape
    x, y = center
    r0, r1 = max(0, int(np.floor(h-y-radius))), min(h, int(np.ceil(h-y+radius)))
    c0, c1 = max(0, int(np.floor(x-radius))), min(w, int(np.ceil(x+radius)))
    dx = np.arange(c0, c1)[None, :]+.5-x
    dy = h-np.arange(r0, r1)[:, None]-.5-y
    rr = np.hypot(dx, dy)
    aa = np.minimum(np.mod(np.arctan2(dy, dx), 2*np.pi), np.nextafter(2*np.pi, 0))
    edges = np.linspace(0, radius, 5)
    answer = np.zeros((2, 64))
    for ring in range(4):
        for sector in range(16):
            use = ((edges[ring] <= rr) & (rr < edges[ring+1]) &
                   (sector*2*np.pi/16 <= aa) & (aa < (sector+1)*2*np.pi/16))
            p = phi[r0:r1, c0:c1][use]
            g = appearance[r0:r1, c0:c1][use]
            answer[:, ring*16+sector] = [p.sum(), (p*g).sum()]
    np.testing.assert_allclose(answer, expected, rtol=1e-12, atol=1e-9)
    return float(np.max(np.abs(answer-expected)))


def build(cfg):
    started = time.perf_counter()
    sources = io.source_hashes()
    upstream = io.m1_inputs(cfg)
    folder = io.fresh('m2_reference_db')
    inputs = {str(p): sha(p) for p in (io.CONFIG, upstream['manifest'], upstream['vertices'],
        upstream['sites'], upstream['original'], upstream['prepared']/'rgb.npy', upstream['prepared']/'valid.npy')}
    rgb = np.load(upstream['prepared']/'rgb.npy', mmap_mode='r')
    valid = np.load(upstream['prepared']/'valid.npy', mmap_mode='r')
    phi, appearance = paper_example_fields(rgb)
    h, w = valid.shape
    radius = cfg['radius_px']
    edges = np.linspace(0, radius, 5)
    site_ids = {f['properties']['site_id'] for f in read_json(upstream['sites'])['features']}
    records = io.rows(upstream['vertices'])
    accepted, ledger, values, checks = [], [], [], []
    for index, row in enumerate(records):
        center = np.array([float(row['analysis_global_u_px']), h-float(row['analysis_global_v_px'])])
        reason, count, invalid = support(center, valid, radius)
        if any(int(row[k]) not in site_ids for k in ('site_i', 'site_j', 'site_k')):
            reason = 'missing_active_site'
        item = dict(row, m1_index=index, descriptor_row=None, descriptor_status='excluded',
            descriptor_reason=reason, support_pixels=count, invalid_support_pixels=invalid,
            analysis_x_ll_px=center[0], analysis_y_ll_px=center[1])
        if reason is None:
            blocks = kernel.compute_integral_descriptor(center, phi, appearance, edges)
            if not np.isfinite(blocks[2]).all():
                raise ValueError('Nonfinite descriptor')
            zero = not bool(np.any(blocks[2]))
            if zero and io.drop_zero(cfg):
                # No Phi>0 pixel in the disk: identical to every other zero row, no location information.
                item.update(descriptor_reason='zero_descriptor', zero_descriptor=True)
                ledger.append(item)
                continue
            item.update(descriptor_row=len(accepted), descriptor_status='included', zero_descriptor=zero)
            if len(checks) < 8:
                error = independent_spot_check(center, phi, appearance, radius, np.asarray(blocks[:2]))
                checks.append(dict(vertex_id=row['vertex_id'], max_absolute_error=error))
            accepted.append(item)
            values.append(blocks)
        ledger.append(item)
        if (index+1) % 1000 == 0:
            print(f'Reference descriptors: {index+1}/{len(records)} accounted; {len(accepted)} included', flush=True)
    arrays = dict(vertex_ids=np.array([r['vertex_id'] for r in accepted], dtype='U32'),
        candidate_ids=np.array([r['m1_index'] for r in accepted], dtype=np.int64),
        centers_px=np.array([[r['analysis_x_ll_px'], r['analysis_y_ll_px']] for r in accepted]).reshape(-1, 2),
        native_r_ul_px=np.array([[float(r['x_px']), float(r['y_px'])] for r in accepted]).reshape(-1, 2),
        utm=np.array([[float(r['easting_m']), float(r['northing_m'])] for r in accepted]).reshape(-1, 2))
    arrays.update({key: np.array([v[i] for v in values], dtype=np.float64).reshape(-1, size)
        for i, (key, size) in enumerate((('W_geom', 64), ('W_app', 64), ('S', 128)))})
    np.savez_compressed(folder/'reference_descriptors.npz', **arrays)
    fields = list(dict.fromkeys(k for row in ledger for k in row))
    write_csv(folder/'reference_candidates.csv', ledger, fields)
    specification = dict(schema='hcmut_full_r_descriptor_v1', config=descriptor_config(cfg['query_tau_s_px'], radius),
        selection_tau_s_applied=False, selection='all valid-support M1 vertices, stable M1 vertex_id',
        query_selection_tau_s_px=cfg['query_tau_s_px'], tau_s_in_config='compatibility provenance only; not applied to reference',
        reference_gsd_m=upstream['frame']['gsd_m'], reference_radius_m=radius*upstream['frame']['gsd_m'],
        coordinate_frame='centers_px: lower-left analysis pixel edges; native_r_ul_px: original R upper-left edges',
        crs='EPSG:32648', frame=upstream['frame'], m1_manifest_sha256=sha(upstream['manifest']),
        m1_run_id=cfg['m1_run_id'], segmentation='M1 global Lab/Otsu crown hulls; EDT used inside watershed, not GVD distances',
        field_source='paper_example_fields(prepared RGB); not segmentation logistic Phi/ExG g',
        support_policy=cfg['support_policy'], physical_unit='raw working-pixel area; multiply both blocks by 0.04 for reference square metres only',
        weights={'lambda_g': cfg['lambda_g'], 'lambda_a': cfg['lambda_a']},
        parameter_provenance=cfg['parameters_provenance'], query_scale_heading='required for physical support comparability; unknown by default')
    write_json(folder/'descriptor_schema.json', specification)
    report = dict(status='ready' if accepted else 'empty_reference', m1_vertex_count=len(records),
        descriptor_count=len(accepted), excluded_count=len(records)-len(accepted),
        exclusions=dict(Counter(r['descriptor_reason'] for r in ledger if r['descriptor_status'] == 'excluded')),
        zero_descriptor_count=sum(r.get('zero_descriptor', False) for r in accepted),
        independent_spot_checks=checks, elapsed_seconds=time.perf_counter()-started,
        peak_main_process_rss_bytes=peak_rss(), config=cfg, query_ground_truth_read=False,
        m1_recomputed=False, native_resolution_descriptors=False)
    write_json(folder/'summary.json', report)
    io.manifest(folder, inputs=inputs, sources=sources)
    print('M2_REFERENCE_DB', folder, flush=True)
    print(report, flush=True)
    return folder
