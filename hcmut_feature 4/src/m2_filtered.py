"""Build a filtered M2 reference DB from a completed reference_candidate_filter run.

Identical output format to m2_reference.build(): same NPZ schema, same CSV columns,
same directory layout. The ledger always contains all 4408 M1 rows so that
m2_verification.verify() passes its set-equality check unchanged. Rows not in the
filtered set receive descriptor_status='excluded_by_spatial_filter'.
"""
from __future__ import annotations

from collections import Counter
from importlib import import_module
from pathlib import Path
import time

import numpy as np
from experiments.algo_1.common import descriptor_config, paper_example_fields

from .common import read_json, sha, write_csv, write_json
from . import m2_io as io
from .pipeline import peak_rss

kernel = import_module('experiments.algo_1.06_descriptor.code.descriptor')


def build_filtered(cfg, filter_run_path):
    started = time.perf_counter()
    sources = io.source_hashes()
    upstream = io.filtered_m1_inputs(cfg, filter_run_path)
    folder = io.fresh('m2_reference_db')
    inputs = {
        str(p): sha(p) for p in (
            io.CONFIG, upstream['manifest'], upstream['vertices'],
            upstream['sites'], upstream['original'],
            upstream['prepared']/'rgb.npy', upstream['prepared']/'valid.npy',
            upstream['filter_run']/'metadata/manifest.json',
            upstream['filtered_vertices'],
        )
    }
    rgb = np.load(upstream['prepared']/'rgb.npy', mmap_mode='r')
    valid = np.load(upstream['prepared']/'valid.npy', mmap_mode='r')
    phi, appearance = paper_example_fields(rgb)
    h, w = valid.shape
    radius = cfg['radius_px']
    edges = np.linspace(0, radius, 5)
    site_ids = {f['properties']['site_id']
                for f in read_json(upstream['sites'])['features']}

    # Full M1 ledger (4408 rows) — needed for m2_verification set-equality check.
    all_records = io.rows(upstream['vertices'])
    # Filtered set: vertex_ids of the spatial-filter medoids.
    filtered_ids = {r['vertex_id'] for r in io.rows(upstream['filtered_vertices'])}
    filter_summary = read_json(upstream['filter_run']/'metrics/summary.json')

    from .m2_reference import support, independent_spot_check

    accepted, ledger, values, checks = [], [], [], []
    for index, row in enumerate(all_records):
        center = np.array([float(row['analysis_global_u_px']), h - float(row['analysis_global_v_px'])])
        if row['vertex_id'] not in filtered_ids:
            # Spatially clustered away — record but skip descriptor.
            ledger.append(dict(row, m1_index=index, descriptor_row=None,
                               descriptor_status='excluded',
                               descriptor_reason='excluded_by_spatial_filter',
                               support_pixels=0, invalid_support_pixels=0,
                               analysis_x_ll_px=center[0], analysis_y_ll_px=center[1]))
            continue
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
            item.update(descriptor_row=len(accepted), descriptor_status='included',
                        zero_descriptor=not bool(np.any(blocks[2])))
            if len(checks) < 8:
                error = independent_spot_check(center, phi, appearance, radius, np.asarray(blocks[:2]))
                checks.append(dict(vertex_id=row['vertex_id'], max_absolute_error=error))
            accepted.append(item)
            values.append(blocks)
        ledger.append(item)
        if (index + 1) % 1000 == 0:
            print(f'Filtered reference descriptors: {index+1}/{len(all_records)} accounted; '
                  f'{len(accepted)} included', flush=True)

    if len(ledger) != len(all_records):
        raise ValueError('Ledger length mismatch')

    arrays = dict(
        vertex_ids=np.array([r['vertex_id'] for r in accepted], dtype='U32'),
        candidate_ids=np.array([r['m1_index'] for r in accepted], dtype=np.int64),
        centers_px=np.array([[r['analysis_x_ll_px'], r['analysis_y_ll_px']] for r in accepted]).reshape(-1, 2),
        native_r_ul_px=np.array([[float(r['x_px']), float(r['y_px'])] for r in accepted]).reshape(-1, 2),
        utm=np.array([[float(r['easting_m']), float(r['northing_m'])] for r in accepted]).reshape(-1, 2),
    )
    arrays.update({key: np.array([v[i] for v in values], dtype=np.float64).reshape(-1, size)
                   for i, (key, size) in enumerate((('W_geom', 64), ('W_app', 64), ('S', 128)))})
    np.savez_compressed(folder/'reference_descriptors.npz', **arrays)
    fields = list(dict.fromkeys(k for row in ledger for k in row))
    write_csv(folder/'reference_candidates.csv', ledger, fields)

    specification = dict(
        schema='hcmut_full_r_descriptor_v1',
        config=descriptor_config(cfg['query_tau_s_px'], radius),
        selection_tau_s_applied=True,
        tau_s_px=filter_summary['tau_s_px'],
        tau_s_m=filter_summary['tau_s_m'],
        filter_run=str(upstream['filter_run']),
        filter_run_manifest_sha256=sha(upstream['filter_run']/'metadata/manifest.json'),
        retained_count=filter_summary['retained_count'],
        selection=(f"Spatial-filter medoids (tau_s={filter_summary['tau_s_px']:g} px = "
                   f"{filter_summary['tau_s_m']:g} m); then valid-support M1 vertices"),
        query_selection_tau_s_px=cfg['query_tau_s_px'],
        reference_gsd_m=upstream['frame']['gsd_m'],
        reference_radius_m=radius * upstream['frame']['gsd_m'],
        coordinate_frame='centers_px: lower-left analysis pixel edges; native_r_ul_px: original R upper-left edges',
        crs='EPSG:32648', frame=upstream['frame'],
        m1_manifest_sha256=sha(upstream['manifest']),
        m1_run_id=cfg['m1_run_id'],
        segmentation='M1 global Lab/Otsu crown hulls',
        field_source='paper_example_fields(prepared RGB)',
        support_policy=cfg['support_policy'],
        physical_unit='raw working-pixel area; multiply both blocks by 0.04 for reference square metres only',
        weights={'lambda_g': cfg['lambda_g'], 'lambda_a': cfg['lambda_a']},
        parameter_provenance=cfg['parameters_provenance'],
        query_scale_heading='required for physical support comparability; unknown by default',
    )
    write_json(folder/'descriptor_schema.json', specification)

    exclusions = dict(Counter(r['descriptor_reason'] for r in ledger if r['descriptor_status'] == 'excluded'))
    report = dict(
        status='ready' if accepted else 'empty_reference',
        m1_vertex_count=len(all_records),
        spatial_filter_retained=len(filtered_ids),
        descriptor_count=len(accepted),
        excluded_count=len(all_records) - len(accepted),
        exclusions=exclusions,
        zero_descriptor_count=sum(r.get('zero_descriptor', False) for r in accepted),
        independent_spot_checks=checks,
        elapsed_seconds=time.perf_counter() - started,
        peak_main_process_rss_bytes=peak_rss(),
        config=cfg,
        filter_run=str(upstream['filter_run']),
        tau_s_px=filter_summary['tau_s_px'],
        tau_s_m=filter_summary['tau_s_m'],
        query_ground_truth_read=False,
        m1_recomputed=False,
        native_resolution_descriptors=False,
    )
    write_json(folder/'summary.json', report)
    io.manifest(folder, inputs=inputs, sources=sources,
                extra=dict(filter_run_path=str(upstream['filter_run']),
                           filter_run_manifest_sha256=sha(upstream['filter_run']/'metadata/manifest.json'),
                           tau_s_px=filter_summary['tau_s_px']))
    print('M2_REFERENCE_DB', folder, flush=True)
    print(report, flush=True)
    return folder
