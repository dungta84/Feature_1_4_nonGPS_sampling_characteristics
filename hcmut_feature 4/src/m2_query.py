"""Independent RGB query adapter around experiments.algo_1.run_pipeline."""
from __future__ import annotations

from importlib import import_module
from pathlib import Path
import time

import numpy as np
from PIL import Image

from experiments.algo_1.run_pipeline import run_pipeline
from experiments.algo_1.common import canonical_path
try:
    from experiments.hcmut_v2_feature4.preprocessing import QueryFrame, prepare_rgb
except ModuleNotFoundError as exc:
    if exc.name not in ('experiments.hcmut_v2_feature4','experiments.hcmut_v2_feature4.preprocessing'):
        raise
    from .compat.preprocessing import QueryFrame, prepare_rgb

from .common import PROJECT, contained, read_json, sha, write_csv, write_json
from . import m2_io as io
from .pipeline import peak_rss
from .m2_reference import support, independent_spot_check

matching = import_module('experiments.algo_1.07_matching.code.weighted_matching')


def calibration_record(value):
    allowed = {'source_gsd_m_per_px', 'heading_clockwise_grid_north_deg', 'source',
               'uses_gnss', 'independently_verified', 'nadir_planar_verified'}
    if not isinstance(value, dict) or set(value) != allowed:
        raise ValueError('Calibration requires exactly the documented non-GNSS fields')
    if value['uses_gnss'] is not False or value['independently_verified'] is not True or value['nadir_planar_verified'] is not True:
        raise ValueError('Only declared independent non-GNSS planar/nadir calibration is supported')
    if not isinstance(value['source'], str) or not value['source'].strip():
        raise ValueError('Calibration provenance required')
    gsd, heading = value['source_gsd_m_per_px'], value['heading_clockwise_grid_north_deg']
    if any(isinstance(v, bool) or not np.isscalar(v) or not np.isfinite(v) for v in (gsd, heading)) or gsd <= 0:
        raise ValueError('Invalid independent GSD/heading')
    return value


def prepare_query(rgb, cfg, target_gsd, calibration=None):
    h, w = rgb.shape[:2]
    if calibration is not None:
        calibration = calibration_record(calibration)
        frame = QueryFrame((w, h), calibration['source_gsd_m_per_px'], target_gsd,
                           calibration['heading_clockwise_grid_north_deg'])
        result = prepare_rgb(rgb, frame)
        return result, dict(mode='independent_metric_north_up', center_model_identifiable=True,
            calibration=calibration, geometry=frame.as_dict(), work_size_wh=list(frame.output_size_wh),
            pipeline_gsd=target_gsd, physical_work_gsd_m=target_gsd,
            source_ul_to_work_ul_linear=frame.linear.tolist(), source_ul_to_work_ul_offset=frame.offset.tolist(),
            GPS_used=False)
    # Computational reduction only: no inference of metric scale or heading.
    ratio = min(1., cfg['unknown_geometry_max_side_px']/max(w, h))
    size = (max(1, round(w*ratio)), max(1, round(h*ratio)))
    result = np.asarray(Image.fromarray(rgb).resize(size, Image.Resampling.LANCZOS)) if size != (w, h) else rgb.copy()
    return result, dict(mode='unknown_scale_and_heading', center_model_identifiable=False,
        source_size_wh=[w, h], work_size_wh=list(size), physical_work_gsd_m=None,
        pipeline_gsd=cfg['unknown_geometry_nominal_pipeline_gsd'],
        nominal_gsd_warning='computational morphology parameter only; not measured query GSD or scale correction',
        heading_clockwise_grid_north_deg=None, metric_support_comparable=False,
        source_ul_to_work_ul_linear=np.diag(np.array(size)/[w, h]).tolist(),
        source_ul_to_work_ul_offset=[0., 0.], resizing='LANCZOS; aspect retained up to integer rounding; no EXIF orientation/heading read',
        GPS_used=False)


def recover_center(reference_en, query_candidate_ll, frame):
    if not frame.get('center_model_identifiable'):
        return None, 'unknown_query_scale_or_grid_heading'
    delta = np.array(frame['work_size_wh'], dtype=float)/2-np.asarray(query_candidate_ll, dtype=float)
    center = np.asarray(reference_en, dtype=float)+frame['physical_work_gsd_m']*delta
    if center.shape != (2,) or not np.isfinite(center).all():
        raise ValueError('Invalid recovered center')
    return center.tolist(), 'conditional_on_correspondence_and_independent_planar_calibration'


def position_contract(prediction):
    """Explicit candidate-vs-center output; evaluation is deferred to M3."""
    for old, new in (('matched_reference_vertex_utm', 'predicted_candidate_position'),
                     ('estimated_query_center_utm', 'estimated_query_center')):
        value = prediction[old]
        if value is not None:
            point = np.asarray(value, dtype=float)
            if point.shape != (2,) or not np.isfinite(point).all():
                raise ValueError('Position must be finite UTM [easting,northing] or null')
            value = point.tolist()
        prediction[new] = value
    prediction.update(prediction_schema='hcmut_m2_prediction_v2',
        coordinate_reference_system='EPSG:32648', position_order=['easting_m', 'northing_m'],
        candidate_position_status=('unavailable' if prediction['predicted_candidate_position'] is None
            else 'ambiguous_exact_tie' if prediction['matching_status'] == 'ambiguous'
            else 'unverified_correspondence'),
        evaluation_error_semantics='proxy_localization_error_vs_query_ground_truth; not_corrected_query_center_error',
        proxy_localization_error_m=None, evaluation_performed=False)
    return prediction


def select_development(root, cfg):
    # Only filenames are read. No metadata manifest, GPS, GT or DenseUAV output.
    images = sorted((p for p in (root/'queries').rglob('*') if p.is_file() and p.suffix.lower() in ('.jpg', '.jpeg')),
                    key=lambda p: p.relative_to(root/'queries').as_posix())
    if len(images) < cfg['development_count']:
        raise ValueError('Not enough existing query JPEGs')
    chosen = images[:cfg['development_count']]
    return images, chosen


def query_arrays(pipeline, cfg, work_rgb):
    bundle = pipeline/f'06_descriptor/tau_{cfg["query_tau_s_px"]:g}/R_{cfg["radius_px"]:g}'
    with np.load(bundle/'descriptors.npz', allow_pickle=False) as source:
        original = {k: source[k] for k in source.files}
    valid = np.ones(work_rgb.shape[:2], dtype=bool)
    keep, rejected = [], []
    for i, center in enumerate(original['centers_px']):
        reason, count, _ = support(center, valid, cfg['radius_px'])
        if reason is None:
            keep.append(i)
        else:
            rejected.append(dict(candidate_id=int(original['candidate_ids'][i]), reason=reason,
                                 center_px=center.tolist(), support_pixels=count))
    return {k: v[keep] for k, v in original.items()}, rejected, read_json(bundle/'metadata.json')


def rank(arrays, reference, schema, cfg):
    return matching.rank_candidates(arrays, reference, query_ids=arrays['candidate_ids'],
        reference_ids=reference['candidate_ids'], lambda_g=cfg['lambda_g'], lambda_a=cfg['lambda_a'],
        query_config=schema['config'], reference_config=schema['config'], top_k=cfg['top_k'])


def present_matches(result, arrays, reference, frame):
    answer = []
    # Top K are candidate pairs, not K independent query-center estimates.
    for position, pair in enumerate(result['pairs'][:result['top_k']], 1):
        q, r = pair['query_row'], pair['reference_row']
        center, reason = recover_center(reference['utm'][r], arrays['centers_px'][q], frame)
        answer.append(dict(rank=position, **pair, reference_vertex_id=str(reference['vertex_ids'][r]),
            matched_reference_vertex_utm=reference['utm'][r].tolist(),
            query_candidate_work_ll_px=arrays['centers_px'][q].tolist(),
            estimated_query_center_utm=center, center_status=reason,
            interpretation='candidate pair hypothesis; correspondence is unverified'))
    return answer


def draw_query(rgb, arrays, matches, reference_rgb, reference_centers, radius, destination, frame):
    from matplotlib import pyplot as plt
    from matplotlib.patches import Circle
    destination.mkdir()
    h, w = rgb.shape[:2]
    fig, axes = plt.subplots(1, 2, figsize=(13, 6), constrained_layout=True)
    axes[0].imshow(rgb, extent=(0, w, 0, h), origin='upper')
    for i, (x, y) in enumerate(arrays['centers_px']):
        axes[0].plot(x, y, 'r+', ms=8)
        axes[0].add_patch(Circle((x, y), radius, fill=False, color='yellow', lw=.7))
        axes[0].annotate(str(int(arrays['candidate_ids'][i])), (x, y), color='white', fontsize=7)
    axes[0].set(title=f'Independent query; {len(arrays["candidate_ids"])} usable descriptors',
                xlim=(0,w), ylim=(0,h), xlabel='working x (px)', ylabel='working y (up)')
    if matches:
        r = matches[0]['reference_row']
        x, y = reference_centers[r]
        rh, rw = reference_rgb.shape[:2]
        # Render only the matched support vicinity, not another segmentation.
        c0, c1 = max(0, int(x-radius*2)), min(rw, int(x+radius*2)+1)
        r0, r1 = max(0, int(rh-y-radius*2)), min(rh, int(rh-y+radius*2)+1)
        axes[1].imshow(reference_rgb[r0:r1,c0:c1], extent=(c0,c1,rh-r1,rh-r0), origin='upper')
        axes[1].plot(x,y,'r+', ms=12)
        axes[1].add_patch(Circle((x,y),radius,fill=False,color='yellow'))
        axes[1].set(title='Best reference candidate: unverified correspondence', xlabel='analysis x (px)', ylabel='analysis y (up)')
    else:
        axes[1].text(.5,.5,'No usable match',ha='center',va='center')
    fig.suptitle(f'{frame["mode"]}; image-center prediction conditional or unavailable')
    fig.savefig(destination/'query_and_reference_candidate.png', dpi=130)
    plt.close(fig)


def process_query(image, folder, reference, schema, cfg, db_hash, reference_rgb, calibration=None, cached=None):
    started = time.perf_counter()
    image_hash = sha(image)
    if cached:
        prior = read_json(cached/'diagnostics.json')
        if (prior['query_sha256'] != image_hash or prior['config_sha256'] != sha(io.CONFIG)
                or prior['reference_manifest_sha256'] != db_hash or prior['calibration'] != calibration):
            raise ValueError('Cached query provenance mismatch')
        pipeline = contained(canonical_path(prior['pipeline_path']))
        work_path = contained(prior['prepared_rgb_path'])
        with Image.open(work_path) as picture:
            work = np.asarray(picture.convert('RGB'))
        frame = prior['frame']
        reused = True
    else:
        with Image.open(image) as picture:
            rgb = np.asarray(picture.convert('RGB'))
        work, frame = prepare_query(rgb, cfg, schema['reference_gsd_m'], calibration)
        work_path = folder/'prepared_rgb.png'
        Image.fromarray(work).save(work_path)  # Fresh RGB only; EXIF/XMP not forwarded.
        del rgb
        pipeline = run_pipeline(dict(image=str(work_path), tau_values_px=[cfg['query_tau_s_px']],
            radii_px=[cfg['radius_px']], steps_px=cfg['query_grid_steps_px'],
            gsd_m_per_px=frame['pipeline_gsd'], segmentation=dict(veg_feature='lab', region_mode='crowns'),
            figures=False, audit=False), output=folder/'existing_pipeline')
        pipeline = contained(canonical_path(pipeline))
        reused = False
    arrays, rejected, query_metadata = query_arrays(pipeline, cfg, work)
    if query_metadata['config'] != schema['config']:
        raise ValueError('Actual query/reference descriptor specification mismatch')
    result = rank(arrays, reference, schema, cfg)
    repeat = rank(arrays, reference, schema, cfg)
    if result['pairs'][:cfg['top_k']] != repeat['pairs'][:cfg['top_k']] or result['status'] != repeat['status']:
        raise ValueError('Non-deterministic ranking')
    top = present_matches(result, arrays, reference, frame)
    # Direct kernel spot-check on actual independent query pixels.
    spot = []
    if len(arrays['candidate_ids']):
        from experiments.algo_1.common import paper_example_fields
        phi, app = paper_example_fields(work)
        for i in range(min(3, len(arrays['candidate_ids']))):
            error = independent_spot_check(arrays['centers_px'][i], phi, app, cfg['radius_px'],
                                          np.array([arrays['W_geom'][i], arrays['W_app'][i]]))
            spot.append(error)
    summary = read_json(pipeline/'05_candidates/metrics/summary.json')
    prediction = dict(query_id=image.parent.name+'__'+image.stem, query_path=str(image), query_sha256=image_hash,
        status='candidate_retrieval_only' if top and not frame['center_model_identifiable'] else result['status'],
        matching_status=result['status'], center_status='unavailable', reason=None,
        matched_reference_vertex_utm=top[0]['matched_reference_vertex_utm'] if top else None,
        estimated_query_center_utm=None, query_candidate_count=len(arrays['candidate_ids']),
        reference_vertex_id=top[0]['reference_vertex_id'] if top else None,
        best_distance=result['winner']['distance'] if result['winner'] else None,
        distance_gap=result['distance_gap'], exact_minimum_tie_count=result['minimum_tie_count'],
        confidence='uncalibrated distances only; no acceptance threshold',
        top_matches=top, reference_manifest_sha256=db_hash, GPS_used=False, ground_truth_read=False)
    if not top:
        prediction['reason'] = result['status']
    elif result['status'] == 'ambiguous':
        prediction['reason'] = 'exact_descriptor_tie; best candidate is deterministic diagnostic only'
    elif frame['center_model_identifiable']:
        prediction.update(estimated_query_center_utm=top[0]['estimated_query_center_utm'],
            center_status='conditional_on_match_and_planar_calibration', reason=top[0]['center_status'])
    else:
        prediction['reason'] = 'unknown_query_scale_or_grid_heading; pixel-frame retrieval is not localization'
    position_contract(prediction)
    diagnostics = dict(query_sha256=image_hash, config_sha256=sha(io.CONFIG), reference_manifest_sha256=db_hash,
        pipeline_path=str(pipeline), prepared_rgb_path=str(work_path), frame=frame, calibration=calibration,
        existing_run_pipeline_called=True, query_pipeline_reused=reused, deterministic_ranking=True,
        hull_count=summary['hull_count'], raw_candidate_count=summary['raw_candidate_count'],
        query_cluster_count=query_metadata['retained_candidate_count'], support_exclusions=rejected,
        query_descriptor_spot_check_max_errors=spot, source_metadata_read=False, GPS_used=False,
        ground_truth_read=False, reference_database_rebuilt=False,
        elapsed_seconds=time.perf_counter()-started, peak_main_process_rss_bytes=peak_rss())
    np.savez_compressed(folder/'query_descriptors.npz', **arrays)
    write_json(folder/'prediction.json', prediction)
    write_json(folder/'diagnostics.json', diagnostics)
    write_csv(folder/'candidates.csv', [dict(candidate_id=int(i), work_x_ll_px=c[0], work_y_ll_px=c[1])
        for i,c in zip(arrays['candidate_ids'],arrays['centers_px'])], ['candidate_id','work_x_ll_px','work_y_ll_px'])
    write_csv(folder/'matches.csv', top, ['rank','query_id','reference_id','reference_vertex_id','distance',
        'matched_reference_vertex_utm','query_candidate_work_ll_px','estimated_query_center_utm','center_status'])
    draw_query(work, arrays, top, reference_rgb, reference['centers_px'], cfg['radius_px'], folder/'figures', frame)
    if sha(image) != image_hash:
        raise ValueError('Original query changed')
    return prediction, diagnostics


def pilot(database, cfg, *, root=None, limit=None, reuse=None, calibrations=None):
    started = time.perf_counter()
    sources = io.source_hashes()
    database = contained(database)
    database_provenance = io.verify_manifest(database, allow_adapter_drift=True)
    schema = read_json(database/'descriptor_schema.json')
    if read_json(database/'summary.json')['config'] != cfg:
        raise ValueError('Frozen database/query configuration mismatch')
    root = io.dataset_root(root)
    images, chosen = select_development(root, cfg)
    if limit is not None:
        if not 1 <= limit <= len(chosen):
            raise ValueError('Pilot limit must stay inside reserved development set')
        chosen = chosen[:limit]
    calibration_map = read_json(calibrations) if calibrations else {}
    for value in calibration_map.values():
        calibration_record(value)
    cached = {}
    if reuse:
        reuse = contained(reuse)
        reuse_provenance = io.verify_manifest(reuse, allow_adapter_drift=True)
        for p in (reuse/'per_query').iterdir():
            record = read_json(p/'prediction.json')
            cached[record['query_path']] = p
    db_hash = sha(database/'manifest.json')
    with np.load(database/'reference_descriptors.npz', allow_pickle=False) as source:
        reference = {k: source[k] for k in source.files}
    upstream = io.m1_inputs(cfg)
    reference_rgb = np.load(upstream['prepared']/'rgb.npy', mmap_mode='r')
    folder = io.fresh('m2_queries')
    (folder/'per_query').mkdir()
    # Persist development reservation before opening a single query's pixels.
    write_json(folder/'development_reservation.json', dict(rule=cfg['development_selection'],
        reserved_paths=[str(p.relative_to(root)) for p in images[:cfg['development_count']]],
        inference_paths=[str(p.relative_to(root)) for p in chosen],
        total_v2_query_files=len(images), use='development only; exclude from future held-out claims',
        parameters_frozen_before_pixels=True, query_ground_truth_read=False))
    inputs = {str(p): sha(p) for p in [io.CONFIG, database/'manifest.json', *chosen]}
    if reuse:
        inputs[str(reuse/'manifest.json')] = sha(reuse/'manifest.json')
    if calibrations:
        inputs[str(Path(calibrations).resolve())] = sha(calibrations)
    predictions, diagnostics = [], []
    for image in chosen:
        child = contained(folder/'per_query'/(image.parent.name+'__'+image.stem))
        child.mkdir()
        key = image.relative_to(root/'queries').as_posix()
        print('Independent development query', key, flush=True)
        prediction, diag = process_query(image, child, reference, schema, cfg, db_hash, reference_rgb,
            calibration=calibration_map.get(key), cached=cached.get(str(image)))
        predictions.append(prediction)
        diagnostics.append(diag)
        print(prediction['query_id'], prediction['status'], prediction['query_candidate_count'], flush=True)
    # Freeze predictions; this program never reads any evaluation ground truth.
    with (folder/'predictions.jsonl').open('x', encoding='utf-8') as stream:
        import json
        for record in predictions:
            stream.write(json.dumps(record, allow_nan=False)+'\n')
    write_csv(folder/'predictions.csv', predictions, ['query_id','status','matching_status','center_status','reason',
        'reference_vertex_id','predicted_candidate_position','estimated_query_center',
        'coordinate_reference_system','candidate_position_status','evaluation_error_semantics',
        'proxy_localization_error_m','evaluation_performed',
        'matched_reference_vertex_utm','estimated_query_center_utm','best_distance',
        'distance_gap','exact_minimum_tie_count','query_candidate_count','query_sha256','reference_manifest_sha256'])
    write_json(folder/'prediction_schema.json', dict(schema='hcmut_m2_prediction_v2',
        predicted_candidate_position='UTM [easting_m,northing_m] of best matched reference vertex; null if no match',
        estimated_query_center='independent query image center; null without trustworthy scale/heading geometry',
        coordinate_reference_system='EPSG:32648',
        candidate_error='M3 may compare predicted_candidate_position with existing query GT as proxy localization error only',
        query_ground_truth='existing dataset GT; never read by M2 inference',
        evaluation_performed=False, proxy_localization_error_m=None,
        development_split='first three V2 JPEGs reserved as development; remaining 109 not processed here',
        legacy_aliases={'matched_reference_vertex_utm':'predicted_candidate_position',
                        'estimated_query_center_utm':'estimated_query_center'}))
    report = dict(status='pilot_completed', query_count=len(predictions),
        query_center_estimate_count=sum(p['estimated_query_center_utm'] is not None for p in predictions),
        candidate_retrieval_count=sum(p['matched_reference_vertex_utm'] is not None for p in predictions),
        reference_database=str(database), reference_manifest_sha256=db_hash, config=cfg,
        GPS_used=False, ground_truth_read=False, reference_database_rebuilt=False,
        elapsed_seconds=time.perf_counter()-started, peak_main_process_rss_bytes=peak_rss(),
        reused_query_pipelines=sum(d['query_pipeline_reused'] for d in diagnostics),
        input_adapter_source_changes={'database': database_provenance['adapter_source_changes'],
            'reused_pilot': reuse_provenance['adapter_source_changes'] if reuse else {}},
        no_accuracy_metrics_computed=True, full_112_benchmark_executed=False)
    write_json(folder/'summary.json', report)
    io.manifest(folder, inputs=inputs, sources=sources, extra={'prediction_sha256':sha(folder/'predictions.jsonl')})
    print('M2_QUERY_PILOT', folder, flush=True)
    print(report, flush=True)
    return folder
