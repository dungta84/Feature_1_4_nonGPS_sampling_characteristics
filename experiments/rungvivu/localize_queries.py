"""Freeze Can Gio Feature 4 predictions with core.run_localization, without reading ground truth."""

import argparse
import contextlib
import csv
import io
from pathlib import Path
import traceback

from core.common import read_json, write_json
from core.run_localization import run_localization
from experiments.rung_sac.build_database import create_run, load_config, sha256
from experiments.rungvivu.build_database import PROTOCOL, RUNS_ROOT, database_folder

FIELDS = ('query', 'status', 'query_candidates', 'reference_entries', 'winner_query_id', 'winner_reference_id',
          'distance', 'distance_gap', 'minimum_tie_count', 'predicted_center_x_px', 'predicted_center_y_px',
          'zero_reference_dropped', 'zero_query_dropped', 'error')


def query_images(folder):
    # Only image files are listed; metadata/queries.csv holds the ground truth and is not opened here.
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in ('.jpg', '.jpeg', '.png'))


def localize_one(image, database, output, drop_zero):
    row = dict.fromkeys(FIELDS)
    row['query'] = image.stem
    log = io.StringIO()
    try:
        with contextlib.redirect_stdout(log):
            run = run_localization(database=database, query=image, lambda_g=PROTOCOL['lambda_geom'],
                                   lambda_a=PROTOCOL['lambda_app'], top_k=PROTOCOL['top_k'],
                                   drop_zero_descriptors=drop_zero, output=output)
    except Exception as exc:  # a failed query is recorded as a miss; the batch continues
        output.mkdir(parents=True, exist_ok=True)
        (output / 'error.txt').write_text(log.getvalue() + traceback.format_exc(), encoding='utf-8')
        row.update(status='error', error=f'{type(exc).__name__}: {exc}')
        return row
    s = read_json(run / 'summary.json')
    winner = s['winner'] or {}
    center = s['prediction']['image_center_extension']['reference_px_upper_left'] if s['prediction'] else (None, None)
    row.update(status=s['status'], query_candidates=s['query_count'], reference_entries=s['reference_count'],
               winner_query_id=winner.get('query_id'), winner_reference_id=winner.get('reference_id'),
               distance=winner.get('distance'), distance_gap=s['distance_gap'],
               minimum_tie_count=s['minimum_tie_count'], predicted_center_x_px=center[0],
               predicted_center_y_px=center[1], zero_reference_dropped=s['zero_descriptors_dropped']['reference'],
               zero_query_dropped=s['zero_descriptors_dropped']['query'])
    return row


def verify_freeze(run):
    manifest = read_json(run / 'prediction_manifest.json')
    for name, digest in manifest['artifacts'].items():
        if sha256(run / name) != digest:
            raise ValueError(f'Frozen prediction changed: {name}')
    return manifest


def infer(args):
    config, name = load_config(args.config)
    database = database_folder(args.database / 'pipeline', config) / 'database'
    if read_json(database / 'metadata.json')['config']['tau_s_px'] != config['tau_s_px']:
        raise ValueError('Database tau_s differs from the config')
    images = query_images(args.queries)
    if len(images) != PROTOCOL['query_count']:
        raise ValueError(f'Expected {PROTOCOL["query_count"]} queries, found {len(images)}')
    variant = 'localization_dropzero' if args.drop_zero_descriptors else 'localization'
    run = create_run(RUNS_ROOT / name / variant)
    write_json(run / 'config.json', dict(protocol=PROTOCOL, config=config, database=str(database),
               database_summary_sha256=sha256(args.database / 'summary.json'), queries=str(args.queries),
               drop_zero_descriptors=args.drop_zero_descriptors, ground_truth_read=False))
    rows = []
    for image in images:
        row = localize_one(image, database, run / 'per_query' / image.stem, args.drop_zero_descriptors)
        rows.append(row)
        print(f'{image.stem}: {row["status"]} -> {row["predicted_center_x_px"]}, {row["predicted_center_y_px"]}', flush=True)
    with (run / 'predictions.csv').open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    artifacts = {p.relative_to(run).as_posix(): sha256(p) for p in sorted(run.rglob('*')) if p.is_file()}
    write_json(run / 'prediction_manifest.json', dict(query_count=len(images), ground_truth_read=False,
               status_counts={s: sum(r['status'] == s for r in rows) for s in sorted({r['status'] for r in rows})},
               artifacts=artifacts))
    verify_freeze(run)
    print(f'Frozen predictions: {run}', flush=True)
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--queries', required=True, type=Path)
    parser.add_argument('--database', required=True, type=Path, help='database run printed by build_database')
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--drop-zero-descriptors', action='store_true')
    args = parser.parse_args()
    args.queries, args.database, args.config = (p.resolve() for p in (args.queries, args.database, args.config))
    infer(args)


if __name__ == '__main__':
    main()
