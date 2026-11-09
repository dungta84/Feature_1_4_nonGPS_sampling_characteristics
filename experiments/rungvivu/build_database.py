"""Build the Can Gio (Rừng Vi Vu) Feature 4 reference database with core.run_pipeline."""

import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from core.common import read_json, write_json
from core.run_pipeline import run_pipeline
from experiments.rung_sac.build_database import create_run, load_config, sha256

ROOT = Path(__file__).resolve().parents[2]
RUNS_ROOT = Path(__file__).resolve().parent / 'runs'
PROTOCOL = read_json(Path(__file__).with_name('localization.json'))
SEGMENTATION = dict(veg_feature='lab', region_mode='crowns')


def database_folder(run, config):
    return run / '06_descriptor' / f'tau_{config["tau_s_px"]:g}' / f'R_{config["radius_px"]:g}'


def build(reference, config_path, runs_root=RUNS_ROOT):
    started = perf_counter()
    config, name = load_config(config_path)
    source_hash = sha256(reference)
    run = create_run(runs_root / name / 'database')
    pipeline = run / 'pipeline'
    run_pipeline(dict(image=str(reference), tau_values_px=[config['tau_s_px']], radii_px=[config['radius_px']],
                      gsd_m_per_px=PROTOCOL['gsd_m_per_px_assumed'], segmentation=SEGMENTATION,
                      figures=True, audit=True), output=pipeline)
    if sha256(reference) != source_hash:
        raise ValueError('Reference changed while building the database')
    candidates = read_json(pipeline / '05_candidates/metrics/summary.json')
    folder = database_folder(pipeline, config)
    descriptor_meta = read_json(folder / 'metadata.json')
    with np.load(folder / 'database/reference_descriptors.npz', allow_pickle=False) as saved:
        blocks = np.c_[saved['W_geom'], saved['W_app']]
    zero = int(np.count_nonzero(~np.any(blocks != 0, axis=1)))
    report = dict(
        status='ready', reference=str(reference), source_sha256=source_hash, config=config,
        database=folder.joinpath('database').relative_to(ROOT).as_posix(),
        preprocessing=[
            'RGB JPEG decoded as is: no resizing, rotation, colour correction or masking',
            f'Lab + Otsu crown segmentation ({SEGMENTATION}), GSD {PROTOCOL["gsd_m_per_px_assumed"]} m/px assumed',
            'canopy regions -> convex hulls (no EDT)',
            'GVD vertices by core.hull_distance.union_candidates on 2, 1, 0.5 px grids, '
            'then core.filter.revalidate geometric checks',
            f'core.filter.cluster_candidates: connected components at tau_s = {config["tau_s_px"]} px, original medoids kept',
            f'128D descriptor: 4 rings x 16 sectors, R = {config["radius_px"]} px, Phi = ExG, g = grey',
            'zero / near-zero descriptors removed by core before the database is written',
        ],
        filtering=dict(
            river_regions_removed=False,
            river_note='No river or water mask is applied. Crowns are the only compact sets, so GVD vertices '
                       'can lie over the river; their disks may contain little or no vegetation.',
            image_border='core keeps disks clipped by the image border (disk-intersect-image policy)',
            zero_descriptors_in_database=zero,
            near_zero_fraction=descriptor_meta.get('near_zero_fraction'),
            near_zero_dropped_count=descriptor_meta.get('near_zero_dropped_count', 0),
            near_zero_dropped_ids=descriptor_meta.get('near_zero_dropped_ids', []),
            near_zero_rule='core.run_descriptor drops descriptors with sum(W_geom) <= fraction * pi * R^2 '
                           '(zero or near-zero vegetation in the disk) before the database is written'),
        canopy_hull_count=candidates.get('hull_count'),
        raw_candidate_count=candidates.get('raw_candidate_count'),
        retained_candidate_count=descriptor_meta['retained_candidate_count'],
        boundary_limited_descriptors=descriptor_meta['boundary_limited_descriptors'],
        nonzero_descriptor_count=len(blocks) - zero,
        elapsed_seconds=perf_counter() - started)
    write_json(run / 'summary.json', report)
    print(f'Database ready: {run} ({len(blocks)} descriptors, {zero} all-zero)', flush=True)
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', required=True, type=Path)
    parser.add_argument('--config', required=True, type=Path)
    args = parser.parse_args()
    try:
        build(args.reference.resolve(), args.config.resolve())
    except (OSError, ValueError) as exc:
        parser.exit(2, f'Build failed: {exc}\n')


if __name__ == '__main__':
    main()
