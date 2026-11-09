"""Independent RGB query -> raw 128D retrieval -> reference-pixel localization trial."""
from core.common import new_run_path
from importlib import import_module
import argparse
import csv
from dataclasses import asdict
from pathlib import Path
import shutil
import sys
import time

import numpy as np
from PIL import Image

from core.common import (
    ROOT, descriptor_config, long_path, positive_values, read_json, sha256, write_json,
)
run_candidates = import_module('core.run_candidates').run_candidates
run_sweep = import_module('core.run_descriptor').run_sweep
load_database = import_module('core.database').load_database
rank_candidates = import_module('core.matching').rank_candidates
from gvd_uav.image_io import SegmentationParams
from core.evaluation import evaluate_crop
from core.localization import localize_match
from core.visualization import plot_localization

OUTPUT_ROOT = ROOT/'experiments/algo_1/testing/08_localization/runs'
LIMITATIONS = [
    'Reference coordinates are pixels; there is no georeference or GPS position.',
    'The numerical no-EDT nearest-hull candidate backend is not certified complete.',
    'A minimum distance is retrieval evidence, not a calibrated match-correctness threshold.',
    'The image-centre extension assumes equal scale and zero relative rotation.',
    'Same-source crop evaluation does not establish independent flight accuracy.',
    'Clipped support disks follow the existing disk-intersect-image descriptor policy.',
]


def csv_records(path, records, columns):
    with path.open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(records)


def drop_zero_rows(arrays):
    """Remove all-zero descriptors (no vegetation in the disk); they tie at distance 0."""
    keep = np.any(np.asarray(arrays['W_geom']) != 0, axis=1) | np.any(np.asarray(arrays['W_app']) != 0, axis=1)
    return {k: (np.asarray(v)[keep] if np.ndim(v) and len(v) == len(keep) else v) for k, v in arrays.items()}, int((~keep).sum())


def run_localization(*, database, query, lambda_g, lambda_a, ground_truth=None,
                     gsd=.1, tau_s=None, top_k=5, drop_zero_descriptors=False, output=None):
    started = time.perf_counter()
    timings = {}
    database, query = long_path(ROOT/database), long_path(ROOT/query)
    reference, dbmeta = load_database(database)
    dropped = dict(reference=0, query=0)
    if drop_zero_descriptors:
        reference, dropped['reference'] = drop_zero_rows(reference)
    tau = float(dbmeta['config']['tau_s_px'] if tau_s is None else tau_s)
    positive_values([gsd], 'gsd')
    config = descriptor_config(tau, dbmeta['config']['radius_px'])
    # Validate weights/config/top-k before creating output, even for an empty query.
    empty = dict(W_geom=np.empty((0, 64)), W_app=np.empty((0, 64)))
    rank_candidates(empty, reference, query_ids=np.empty(0, dtype=np.int64),
                    reference_ids=reference['candidate_ids'], lambda_g=lambda_g, lambda_a=lambda_a,
                    query_config=config, reference_config=dbmeta['config'], top_k=top_k)
    reference_image = long_path(ROOT/dbmeta['reference_image_id'])
    reference_rgb = np.asarray(Image.open(reference_image).convert('RGB'))
    if reference_rgb.shape[1::-1] != tuple(dbmeta['image_size_wh']):
        raise ValueError('Reference RGB dimensions disagree with database')
    if dbmeta.get('reference_image_sha256') and sha256(reference_image) != dbmeta['reference_image_sha256']:
        raise ValueError('Reference RGB hash mismatch')
    query_rgb = np.asarray(Image.open(query).convert('RGB'))
    query_size = list(query_rgb.shape[1::-1])
    reference_size = dbmeta['image_size_wh']
    protected = [database/name for name in (
        'metadata.json', 'reference_candidates.csv', 'reference_descriptors.npz')]
    protected += [query, reference_image]
    hashes = {str(p): sha256(p) for p in protected}
    timings['load_inputs'] = time.perf_counter()-started
    run = long_path(output or new_run_path(OUTPUT_ROOT, 'run_single_crop'))
    run.mkdir(parents=True, exist_ok=False)
    for name in ('input', 'metrics', 'figures', 'logs'):
        (run/name).mkdir()
    query_copy = run/'input/query.png'
    # Preserve source PNG bytes; do not copy/read its sidecar for inference.
    if query.suffix.lower() == '.png':
        shutil.copyfile(query, query_copy)
    else:
        Image.fromarray(query_rgb).save(query_copy)
    resolved = dict(database=str(database), query=str(query), query_size_wh=query_size,
                    reference_size_wh=reference_size, query_descriptor_config=config,
                    reference_descriptor_config=dbmeta['config'],
                    weights=dict(lambda_g=float(lambda_g), lambda_a=float(lambda_a)),
                    top_k=int(top_k), gsd_m_per_px=float(gsd), gsd_assumed=True,
                    ground_truth_path=str(ground_truth) if ground_truth is not None else None,
                    relative_rotation_degrees=0, same_scale_assumed=True,
                    drop_zero_descriptors=bool(drop_zero_descriptors))
    write_json(run/'config.json', resolved)
    write_json(run/'logs/command.json', dict(interpreter=sys.executable, argv=sys.argv, cwd=str(ROOT)))
    tick = time.perf_counter()
    # This call receives only a standalone RGB and fixed segmentation parameters.
    candidates = run_candidates(image=query_copy, taus=[tau], gsd=gsd,
                                segmentation=asdict(SegmentationParams(veg_feature='lab', region_mode='crowns')),
                                output=run/'query_candidates')
    timings['query_detection'] = time.perf_counter()-tick
    tick = time.perf_counter()
    descriptors = run_sweep(str(candidates), [tau], [config['radius_px']],
                            output=run/'query_descriptor', figures=False, audit=True, databases=False)
    folder = descriptors/f'tau_{tau:g}'/f'R_{config["radius_px"]:g}'
    with np.load(folder/'descriptors.npz', allow_pickle=False) as saved:
        query_arrays = {k: saved[k] for k in ('candidate_ids', 'centers_px', 'W_geom', 'W_app', 'S')}
    if drop_zero_descriptors:
        query_arrays, dropped['query'] = drop_zero_rows(query_arrays)
    timings['query_descriptor'] = time.perf_counter()-tick
    tick = time.perf_counter()
    matching = rank_candidates(query_arrays, reference,
                               query_ids=query_arrays['candidate_ids'], reference_ids=reference['candidate_ids'],
                               lambda_g=lambda_g, lambda_a=lambda_a, query_config=config,
                               reference_config=dbmeta['config'], top_k=top_k)
    timings['matching'] = time.perf_counter()-tick
    np.savez_compressed(run/'metrics/distances.npz', distances=matching['distances'],
                        query_ids=query_arrays['candidate_ids'], reference_ids=reference['candidate_ids'])
    match_report = {k: v for k, v in matching.items() if k != 'distances'}
    write_json(run/'metrics/matching.json', match_report)
    columns = ['query_row', 'reference_row', 'query_id', 'reference_id', 'distance']
    csv_records(run/'metrics/all_pairs.csv', matching['pairs'], columns)
    csv_records(run/'metrics/top_matches.csv',
                [dict(rank=i+1, **record) for item in matching['per_query']
                 for i, record in enumerate(item['top_matches'])], ['rank', *columns])
    csv_records(run/'metrics/winner_runner_up.csv',
                [dict(role=role, **matching[role]) for role in ('winner', 'runner_up') if matching[role]],
                ['role', *columns])
    tick = time.perf_counter()
    prediction = localize_match(matching['winner'], query_arrays['centers_px'],
                                reference['centers_px'], query_size, reference_size)
    # Freeze inference on disk BEFORE the optional GT file is opened or hashed.
    write_json(run/'prediction.json', dict(status=matching['status'], prediction=prediction,
                                          reference_image_id=dbmeta['reference_image_id']))
    timings['localization'] = time.perf_counter()-tick
    tick = time.perf_counter()
    truth = None
    if ground_truth is not None:
        truth_path = long_path(ROOT/ground_truth)
        hashes[str(truth_path)] = sha256(truth_path)
        truth = read_json(truth_path)
    evaluation = evaluate_crop(prediction, truth, query_size, reference_size)
    write_json(run/'metrics/evaluation.json', evaluation)
    timings['evaluation'] = time.perf_counter()-tick
    tick = time.perf_counter()
    plot_localization(reference_rgb, query_rgb, query_arrays, reference, matching,
                      prediction, evaluation, run/'figures/localization.png')
    timings['visualization'] = time.perf_counter()-tick
    if any(sha256(p) != digest for p, digest in hashes.items()):
        raise ValueError('Source bytes changed during localization')
    timings['total'] = time.perf_counter()-started
    candidate_meta = read_json(candidates/'metrics/summary.json')
    descriptor_meta = read_json(folder/'metadata.json')
    summary = dict(schema='pixel_localization_trial_v1', complete=True, status=matching['status'],
                   reference_count=len(reference['candidate_ids']), query_count=len(query_arrays['candidate_ids']),
                   query_hull_count=candidate_meta['hull_count'],
                   query_raw_candidate_count=candidate_meta['raw_candidate_count'],
                   query_boundary_limited_descriptors=descriptor_meta['boundary_limited_descriptors'],
                   configuration=resolved, prediction=prediction, evaluation=evaluation,
                   winner=matching['winner'], runner_up=matching['runner_up'],
                   minimum_tie_count=matching['minimum_tie_count'], distance_gap=matching['distance_gap'],
                   no_acceptance_threshold=True, georeferenced=False, coordinate_units='pixels',
                   reference_centers_used_for_query_detection=False, ground_truth_used_for_inference=False,
                   zero_descriptors_dropped=dropped,
                   inputs_unchanged=True, input_sha256=hashes, timings_seconds=timings,
                   limitations=LIMITATIONS)
    write_json(run/'summary.json', summary)
    lines = ['# Single-crop pixel localization', '',
             f'Status: **{matching["status"]}**; {summary["query_count"]} query candidates × {summary["reference_count"]} reference entries.',
             '', f'Weights: lambda_g={lambda_g}, lambda_a={lambda_a}; tau={tau:g} px; R={config["radius_px"]:g} px. Raw 128D; no normalization.', '']
    if prediction:
        point = prediction['candidate']
        center = prediction['image_center_extension']
        lines += [f'- Query ID {point["query_id"]} -> reference ID {point["reference_id"]}; distance={point["distance"]:.9f}.',
                  f'- Algorithm 1 candidate (lower-left pixel coordinates): {point["reference_px_lower_left"]}.',
                  f'- Image-centre extension (upper-left pixel coordinates): {center["reference_px_upper_left"]}.']
    if evaluation.get('image_center_error_px') is not None:
        lines += [f'- Candidate error: {evaluation["candidate_error_px"]:.9f} px.',
                  f'- Image-centre error: {evaluation["image_center_error_px"]:.9f} px.']
    lines += ['', 'Runner-up means the second globally ranked query-reference pair.',
              'Exact minimum ties are flagged; representative order is query ID, then reference ID.',
              '', f'Total time: {timings["total"]:.6f} s.', '',
              'See prediction.json, metrics/matching.json, metrics/evaluation.json and figures/localization.png.',
              '', *['- '+item for item in LIMITATIONS], '']
    (run/'summary.md').write_text('\n'.join(lines), encoding='utf-8')
    write_json(run/'manifest.json', dict(complete=True, input_sha256=hashes,
               files={p.relative_to(run).as_posix(): sha256(p)
                      for p in sorted(run.rglob('*')) if p.is_file()}))
    print(f'Localization output: {run}', flush=True)
    print(f'Status: {matching["status"]}; winner: {matching["winner"]}; evaluation: {evaluation}', flush=True)
    return run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path)
    parser.add_argument('--database')
    parser.add_argument('--query')
    parser.add_argument('--ground-truth')
    parser.add_argument('--lambda-g', type=float)
    parser.add_argument('--lambda-a', type=float)
    parser.add_argument('--gsd', type=float)
    parser.add_argument('--tau-s', type=float)
    parser.add_argument('--top-k', type=int)
    parser.add_argument('--drop-zero-descriptors', action='store_true',
                        help='drop all-zero 128D descriptors on reference and query before matching')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args(argv)
    config = read_json(args.config) if args.config else {}
    for key in ('database', 'query', 'ground_truth', 'lambda_g', 'lambda_a', 'top_k'):
        if getattr(args, key) is not None:
            config[key] = getattr(args, key)
    for key in ('gsd', 'tau_s'):
        if getattr(args, key) is not None:
            config[key] = getattr(args, key)
    if any(key not in config for key in ('database', 'query', 'lambda_g', 'lambda_a')):
        parser.error('database, query, lambda_g and lambda_a are required via arguments or config')
    if args.drop_zero_descriptors:
        config['drop_zero_descriptors'] = True
    if args.out is not None:
        config['output'] = args.out
    if config.get('output') is not None:
        destination = (ROOT/config['output']).resolve()
        if not destination.is_relative_to(OUTPUT_ROOT.resolve()) or destination == OUTPUT_ROOT.resolve():
            parser.error('--out must name a fresh subdirectory of 08_localization testing/runs')
        config['output'] = destination
    run = run_localization(**config)
    return 0 if read_json(run/'summary.json')['status'] == 'matched' else 2


if __name__ == '__main__':
    raise SystemExit(main())
