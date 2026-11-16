"""Render the query/reference match of selected Rung Sac queries under several (lambda_g, lambda_a).

Reuses the frozen tau_s = 20 px inference run for the prepared query image and candidate table,
re-ranks with each weight pair, and draws the same figure as the evaluation step.
Reads query GPS to print the error in each title, so these figures are diagnostics, not predictions.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

import numpy as np

from core.common import read_json
from experiments.rung_sac.audit_query_support import RADIUS_PX, prepare_query, read_metadata
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.old_pipeline.evaluate_localization import gps_positions, local_distance_m
from experiments.rung_sac.old_pipeline.lambda_sweep import block_distances, write_csv
from experiments.rung_sac.old_pipeline.localization_figures import query_pair
from experiments.rung_sac.old_pipeline.localize_queries import ANGLES, LAMBDA_A, LAMBDA_G, RUNS_ROOT, describe_orientations, load_reference
from experiments.rung_sac.reference_grid import read_reference

TAU = 20  # Rung Sac default
# The six rows of the LAMBDA_SWEEP.md comparison, as (lambda_g, lambda_a).
WEIGHTS = ((LAMBDA_G, LAMBDA_A), (1.0, 10 ** -0.25), (1.0, 1.0), (0.5, 1.0), (1.0, 0.0), (0.0, 1.0))
# Queries whose winner changes with the weights, plus one stable hit (0284) and one stable miss (0288).
IMAGES = ('DJI_0284', 'DJI_0287', 'DJI_0288', 'DJI_0293', 'DJI_0301', 'DJI_0306', 'DJI_0316', 'DJI_0320')


def best_pair(blocks, lambda_g, lambda_a):
    """(angle index, query row, reference row) of the unique global minimum, else None."""
    found = []
    best = np.inf
    for index, (geom, app) in enumerate(blocks):
        if not geom.size:
            continue
        score = lambda_g * geom + lambda_a * app
        low = score.min()
        if low < best:
            best, found = low, []
        if low == best:
            found.extend((index, int(q), int(r)) for q, r in zip(*np.nonzero(score == low)))
    return found[0] if len(found) == 1 else None


def describe(metadata, refs):
    rgb, supported, _ = prepare_query(metadata, RADIUS_PX)
    return describe_orientations(rgb, supported, refs)[TAU]


def number(value):
    return f'{value:.2g}'.replace('.', ',')


def run(args):
    reference_ref, _ = load_reference(args.db20, TAU, sha256(args.reference))
    arrays, _, geo = reference_ref
    metadata = read_metadata(args.queries)
    names = {Path(row['SourceFile']).name for row in metadata}
    chosen = [row for row in metadata if Path(row['SourceFile']).stem in args.images]
    if len(chosen) != len(set(args.images)):
        raise ValueError('Some requested images are not in the query folder')
    with ProcessPoolExecutor(max_workers=4) as pool:
        described = list(pool.map(describe, chosen, repeat({TAU: reference_ref})))
    grid, reference, _ = read_reference(args.reference)
    gps = gps_positions(args.queries, names)
    output = create_run(RUNS_ROOT / 'lambda_query_figures')
    rows = []
    for row, oriented in zip(chosen, described):
        image = Path(row['SourceFile'])
        source = args.run / 'inference' / 'per_query' / image.stem / f'tau_{TAU}px'
        blocks = [block_distances(oriented[angle], arrays) for angle in ANGLES]
        for lambda_g, lambda_a in WEIGHTS:
            pair = best_pair(blocks, lambda_g, lambda_a)
            record = dict(image=image.name, lambda_g=lambda_g, lambda_a=lambda_a, status='ambiguous',
                          angle_ccw_deg='', query_id='', reference_id='', proxy_error_m='inf')
            match = position = None
            label = f'{image.name} · λg = {number(lambda_g)}, λa = {number(lambda_a)}'
            if pair is not None:
                angle = ANGLES[pair[0]]
                match = dict(angle_ccw_deg=angle, query_id=int(oriented[angle]['candidate_ids'][pair[1]]),
                             reference_id=int(arrays['candidate_ids'][pair[2]]))
                position = geo[match['reference_id']]
                error = local_distance_m(np.array(position['wgs84_lon_lat']), gps[image.name], grid)
                record.update(match, status='matched', proxy_error_m=error)
                label += f' · sai số {error:.0f} m'
            if (lambda_g, lambda_a) == (LAMBDA_G, LAMBDA_A):  # self-check against the frozen run
                frozen = read_json(source / 'prediction.json')['best_pair']
                if frozen is None or match != {key: frozen[key] for key in match or ()}:
                    raise ValueError(f'Current weights do not reproduce the frozen prediction: {image.name}')
            folder = output / image.stem / f'lambda_g_{lambda_g:.2g}_lambda_a_{lambda_a:.2g}'
            folder.mkdir(parents=True)
            # query_pair prints prediction['image'] in the title, so the weights and error ride along there.
            query_pair(folder, dict(image=label, tau_s_px=TAU, radius_px=RADIUS_PX, status=record['status'],
                                    best_pair=match, predicted_candidate_position=position), source, reference)
            rows.append(record)
    write_csv(output / 'summary.csv', rows)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('queries', 'reference', 'db20', 'run'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    parser.add_argument('--images', nargs='+', default=IMAGES, help='Query stems, e.g. DJI_0287')
    print(f'Lambda query figures: {run(parser.parse_args())}')


if __name__ == '__main__':
    main()
