"""Fresh reference RGB + independent query RGB -> raw 128D pixel localization."""
from experiments.algo_1.common import new_run_path
from importlib import import_module
import argparse
from dataclasses import asdict
from pathlib import Path
import shutil
import sys
import time

import numpy as np
from PIL import Image

from experiments.algo_1.common import ROOT, long_path, positive_values, read_json, sha256, write_json
from experiments.algo_1.run_pipeline import run_pipeline
generate_query = import_module('experiments.algo_1.01_input.code.generate_query').generate_query
LIMITATIONS = import_module('experiments.algo_1.08_localization.code.run_algorithm_1').LIMITATIONS
OUTPUT_ROOT = import_module('experiments.algo_1.08_localization.code.run_algorithm_1').OUTPUT_ROOT
run_localization = import_module('experiments.algo_1.08_localization.code.run_algorithm_1').run_localization
evaluate_crop = import_module('experiments.algo_1.08_localization.code.evaluation').evaluate_crop
plot_localization = import_module('experiments.algo_1.08_localization.code.visualization').plot_localization
from gvd_uav.image_io import SegmentationParams

DEFAULTS = dict(gsd=.1, tau_s=60, radius=60, lambda_g=1., lambda_a=.5, top_k=5)
INPUT_KEYS = {'reference', 'query', 'crop_size', 'crop', 'ground_truth'}


def crop_rectangle(reference_size_wh, *, crop_size=None, crop=None):
    """Integer pixel-edge crop; centre placement rounds left/top down."""
    size = np.asarray(reference_size_wh)
    if size.shape != (2,) or size.dtype.kind not in 'iu' or (size <= 0).any():
        raise ValueError('Reference width/height must be positive integers')
    if (crop_size is None) == (crop is None):
        raise ValueError('Choose one crop_size or crop rectangle')
    values = np.asarray(crop_size if crop_size is not None else crop)
    expected = 2 if crop_size is not None else 4
    if values.shape != (expected,) or values.dtype.kind not in 'iu':
        raise ValueError('Crop dimensions/coordinates must be integers')
    rect = np.r_[(size-values)//2, values] if crop_size is not None else values
    if (rect[:2] < 0).any() or (rect[2:] <= 0).any() or (rect[:2]+rect[2:] > size).any():
        raise ValueError('Crop must have positive dimensions and fit inside reference')
    return [int(v) for v in rect]


def resolved_config(config):
    unknown = set(config)-INPUT_KEYS-set(DEFAULTS)
    if unknown:
        raise ValueError(f'Unknown end-to-end options: {sorted(unknown)}')
    cfg = dict(DEFAULTS, **config)
    if not cfg.get('reference'):
        raise ValueError('reference image is required')
    if sum(cfg.get(k) is not None for k in ('query', 'crop_size', 'crop')) != 1:
        raise ValueError('Choose exactly one query, crop_size or crop')
    if cfg.get('ground_truth') is not None and cfg.get('query') is None:
        raise ValueError('ground_truth is only accepted with an external query; generated crops have their own sidecar')
    for key in ('gsd', 'tau_s', 'radius', 'lambda_g', 'lambda_a'):
        cfg[key] = positive_values([cfg[key]], key)[0]
    k = cfg['top_k']
    if isinstance(k, (bool, np.bool_)) or not isinstance(k, (int, np.integer)) or k < 1:
        raise ValueError('top_k must be a positive integer')
    cfg['top_k'] = int(k)
    for key in INPUT_KEYS:
        if isinstance(cfg.get(key), Path):
            cfg[key] = str(cfg[key])
    return cfg


def run_end_to_end(config, output=None):
    """Build the reference from pixels in this run; never consume historical caches."""
    started = time.perf_counter()
    cfg = resolved_config(config)
    reference_source = long_path(ROOT/cfg['reference'])
    with Image.open(reference_source) as source:
        reference_rgb = np.asarray(source.convert('RGB'))
        reference_mode = source.mode
    reference_size = list(reference_rgb.shape[1::-1])
    rect = None
    query_source = None
    if cfg.get('query') is not None:
        query_source = long_path(ROOT/cfg['query'])
        with Image.open(query_source) as source:
            query_rgb = np.asarray(source.convert('RGB'))
        if any(q > r for q, r in zip(query_rgb.shape[1::-1], reference_size)):
            raise ValueError('Same-scale query crop cannot be larger than reference')
    else:
        rect = crop_rectangle(reference_size, crop_size=cfg.get('crop_size'), crop=cfg.get('crop'))
    sources = [reference_source]+([query_source] if query_source else [])
    hashes = {str(p): sha256(p) for p in sources}
    run = long_path(output or new_run_path(OUTPUT_ROOT, 'run_end_to_end'))
    run.mkdir(parents=True, exist_ok=False)
    for folder in ('input', 'evaluation', 'figures', 'logs'):
        (run/folder).mkdir()
    reference = run/'input/reference.png'
    query = run/'input/query.png'
    Image.fromarray(reference_rgb).save(reference)
    truth_path = None
    if rect is not None:
        generate_query(reference, *rect, query)
        # Only the filename, never the sidecar contents, is passed to inference.
        truth_path = run/'evaluation/ground_truth.json'
        shutil.move(str(query.with_suffix('.json')), str(truth_path))
        query_rgb = np.asarray(Image.open(query).convert('RGB'))
    else:
        Image.fromarray(query_rgb).save(query)
        if cfg.get('ground_truth') is not None:
            truth_path = long_path(ROOT/cfg['ground_truth'])
    write_json(run/'config.json', dict(cfg, crop_rectangle_upper_left=rect,
               reference_source_mode=reference_mode, reference_size_wh=reference_size,
               query_size_wh=list(query_rgb.shape[1::-1]),
               conversion='RGB uint8 PNG; no resizing or rotation', gsd_assumed=True))
    write_json(run/'logs/command.json', dict(interpreter=sys.executable, argv=sys.argv, cwd=str(ROOT)))
    timings = dict(input_preparation=time.perf_counter()-started)
    tick = time.perf_counter()
    reference_run = run_pipeline(dict(image=str(reference), tau_values_px=[cfg['tau_s']],
        radii_px=[cfg['radius']], gsd_m_per_px=cfg['gsd'], figures=True, audit=True,
        segmentation=asdict(SegmentationParams(veg_feature='lab', region_mode='crowns'))),
        output=run/'reference')
    timings['reference_pipeline'] = time.perf_counter()-tick
    descriptor = reference_run/f'06_descriptor/tau_{cfg["tau_s"]:g}/R_{cfg["radius"]:g}'
    reference_meta = read_json(descriptor/'metadata.json')
    database = descriptor/'database'
    tick = time.perf_counter()
    if reference_meta['retained_candidate_count']:
        if read_json(database/'metadata.json')['reference_image_sha256'] != sha256(reference):
            raise ValueError('Fresh database reference image hash mismatch')
        query_run = run_localization(database=database, query=query, ground_truth=truth_path,
            lambda_g=cfg['lambda_g'], lambda_a=cfg['lambda_a'], gsd=cfg['gsd'],
            tau_s=cfg['tau_s'], top_k=cfg['top_k'], output=run/'query')
        result = read_json(query_run/'summary.json')
        shutil.copyfile(query_run/'prediction.json', run/'prediction.json')
        shutil.copyfile(query_run/'figures/localization.png', run/'figures/localization.png')
        evaluation = result['evaluation']
        prediction = result['prediction']
        status = result['status']
        query_count = result['query_count']
        query_timing = result['timings_seconds']
    else:
        status, prediction, query_count, query_timing = 'no_reference_candidates', None, None, {}
        # Freeze an explicit empty prediction before any optional GT access.
        write_json(run/'prediction.json', dict(status=status, prediction=None))
        truth = read_json(truth_path) if truth_path is not None else None
        evaluation = evaluate_crop(None, truth, list(query_rgb.shape[1::-1]), reference_size)
        empty = dict(candidate_ids=np.empty(0, dtype=np.int64), centers_px=np.empty((0, 2)))
        plot_localization(reference_rgb, query_rgb, empty, empty, dict(status=status),
                          None, evaluation, run/'figures/localization.png')
    timings['query_localization'] = time.perf_counter()-tick
    # Ground truth may be hashed/copied only after prediction has been frozen.
    if truth_path is not None:
        hashes[str(truth_path)] = sha256(truth_path)
        if query_source is not None:
            shutil.copyfile(truth_path, run/'evaluation/ground_truth.json')
    write_json(run/'evaluation/result.json', evaluation)
    if any(sha256(p) != digest for p, digest in hashes.items()):
        raise ValueError('Original input bytes changed during end-to-end processing')
    timings['total_before_final_reports'] = time.perf_counter()-started
    summary = dict(schema='end_to_end_pixel_localization_v1', complete=True, status=status,
        configuration=cfg, reference_size_wh=reference_size, query_size_wh=list(query_rgb.shape[1::-1]),
        crop_rectangle_upper_left=rect, reference_count=reference_meta['retained_candidate_count'],
        query_count=query_count, query_stage_skipped=(status == 'no_reference_candidates'),
        prediction=prediction, evaluation=evaluation, georeferenced=False, coordinate_units='pixels',
        historical_cache_used=False, reference_built_from_rgb=True,
        ground_truth_used_for_inference=False, reference_centers_used_for_query_detection=False,
        reference_descriptor_bundle=descriptor.relative_to(run).as_posix(),
        query_result='query/summary.json' if query_count is not None else None,
        input_sha256=hashes, inputs_unchanged=True, timings_seconds=timings,
        query_stage_timings_seconds=query_timing, limitations=LIMITATIONS)
    write_json(run/'summary.json', summary)
    lines = ['# Reference-to-query pixel localization', '', f'Status: **{status}**.',
        f'Reference candidates: {summary["reference_count"]}; query candidates: {query_count}.',
        '', 'Reference database was built from RGB in this run; no historical cache.',
        f'Query mode: {"external RGB" if query_source else "generated RGB crop"}; rectangle: {rect}.',
        f'Parameters: tau={cfg["tau_s"]:g}, R={cfg["radius"]:g}, lambda_g={cfg["lambda_g"]}, lambda_a={cfg["lambda_a"]}.']
    if prediction:
        lines += ['', f'Candidate match: {prediction["candidate"]}.',
                  f'Image-centre extension: {prediction["image_center_extension"]}.']
    if 'image_center_error_px' in evaluation:
        lines += ['', f'Image-centre error: {evaluation["image_center_error_px"]:.9f} px.']
    lines += ['', 'Outputs: prediction.json, evaluation/result.json, figures/localization.png,',
        'reference/05_candidates, reference/06_descriptor, query/metrics.',
        '', *['- '+item for item in LIMITATIONS], '']
    (run/'summary.md').write_text('\n'.join(lines), encoding='utf-8')
    write_json(run/'manifest.json', dict(complete=True, input_sha256=hashes,
        files={p.relative_to(run).as_posix(): sha256(p) for p in sorted(run.rglob('*')) if p.is_file()}))
    print(f'End-to-end output: {run}', flush=True)
    print(f'Status: {status}; reference={summary["reference_count"]}; query={query_count}; evaluation={evaluation}', flush=True)
    return run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path)
    parser.add_argument('--reference')
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument('--query')
    inputs.add_argument('--crop-size', nargs=2, type=int, metavar=('WIDTH', 'HEIGHT'))
    inputs.add_argument('--crop', nargs=4, type=int, metavar=('LEFT', 'TOP', 'WIDTH', 'HEIGHT'))
    parser.add_argument('--ground-truth')
    for flag in ('gsd', 'tau-s', 'radius', 'lambda-g', 'lambda-a'):
        parser.add_argument('--'+flag, type=float)
    parser.add_argument('--top-k', type=int)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args(argv)
    cfg = read_json(args.config) if args.config else {}
    if any(getattr(args, key) is not None for key in ('query', 'crop_size', 'crop')):
        for key in ('query', 'crop_size', 'crop'):
            cfg.pop(key, None)
    for key in INPUT_KEYS | set(DEFAULTS):
        if getattr(args, key, None) is not None:
            cfg[key] = getattr(args, key)
    destination = None
    if args.out is not None:
        destination = (ROOT/args.out).resolve()
        if not destination.is_relative_to(OUTPUT_ROOT.resolve()) or destination == OUTPUT_ROOT.resolve():
            parser.error('--out must be a fresh subdirectory of 08_localization testing/runs')
    try:
        cfg = resolved_config(cfg)
    except ValueError as exc:
        parser.error(str(exc))
    run = run_end_to_end(cfg, output=destination)
    return 0 if read_json(run/'summary.json')['status'] == 'matched' else 2


if __name__ == '__main__':
    raise SystemExit(main())
