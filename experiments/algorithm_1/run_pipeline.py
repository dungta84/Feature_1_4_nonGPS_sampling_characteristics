"""Reusable phases 01-07: RGB/crop or cached geometry -> tau/R sweep -> databases."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

from experiments.algorithm_1.common import ROOT, long_path, read_json, write_json, sha256, positive_values
from experiments.algorithm_1.phase_01_input.code.generate_query import generate_query
from experiments.algorithm_1.phase_05_candidates.code.run_hull_distance_candidates import run_candidates
from experiments.algorithm_1.phase_06_descriptor.code.run_integral_descriptor import run_sweep


def run_pipeline(config, output=None):
    config = dict(config)
    taus = positive_values(config.get('tau_values_px', [60]), 'tau values')
    radii = positive_values(config.get('radii_px', [60]), 'radii')
    inputs = {k: config.get(k) for k in ('image', 'raw_cache', 'hull_source')}
    if sum(v is not None for v in inputs.values()) != 1:
        raise ValueError('Choose one image, raw_cache, or hull_source')
    if config.get('crop') is not None and inputs['image'] is None:
        raise ValueError('Crop requires RGB image input, not a full-image candidate cache')
    run = long_path(output or ROOT/'experiments/algorithm_1/testing/phase_07_matching/runs/trials'/datetime.now(
        timezone(timedelta(hours=7))).strftime('run_%Y%m%d_%H%M%S_%f_parameter_sweep'))
    run.mkdir(parents=True, exist_ok=False)
    write_json(run/'config.json', config)
    image = inputs['image']
    if config.get('crop') is not None:
        rect = config['crop']
        image = run/'phase_01_input/crop.png'
        generate_query(long_path(ROOT/inputs['image']), rect['left'], rect['top'],
                       rect['width'], rect['height'], image)
    candidates = run_candidates(image=image, raw_cache=inputs['raw_cache'], source_run=inputs['hull_source'],
                                taus=taus, steps=config.get('steps_px', [2, 1, .5]),
                                gsd=config.get('gsd_m_per_px', .1), segmentation=config.get('segmentation'),
                                output=run/'phase_05_candidates')
    descriptors = run_sweep(str(candidates), taus, radii, output=run/'phase_06_descriptor',
                            figures=config.get('figures', True), audit=config.get('audit', False), databases=True)
    write_json(run/'summary.json', dict(complete=True, config=config, candidate_bundle=str(candidates),
               descriptor_bundle=str(descriptors), combinations=len(taus)*len(radii),
               matching_executed=False, georeferenced=False,
               limitation='Numerical no-EDT backend; no completeness or flight-accuracy claim.'))
    write_json(run/'command.json', dict(interpreter=sys.executable, argv=sys.argv))
    write_json(run/'manifest.json', dict(complete=True, files={p.relative_to(run).as_posix(): sha256(p)
               for p in sorted(run.rglob('*')) if p.is_file()}))
    print(f'Pipeline complete: {run}', flush=True)
    return run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument('--image')
    inputs.add_argument('--raw-cache')
    inputs.add_argument('--hull-source')
    parser.add_argument('--tau-s', nargs='+', type=float)
    parser.add_argument('--radii', nargs='+', type=float)
    parser.add_argument('--crop', nargs=4, type=int, metavar=('LEFT', 'TOP', 'WIDTH', 'HEIGHT'))
    parser.add_argument('--gsd', type=float)
    parser.add_argument('--no-figures', action='store_true')
    parser.add_argument('--audit', action='store_true')
    args = parser.parse_args(argv)
    cfg = read_json(args.config) if args.config else {}
    for key in ('image', 'raw_cache', 'hull_source'):
        if getattr(args, key) is not None:
            for old in ('image', 'raw_cache', 'hull_source'):
                cfg.pop(old, None)
            cfg[key] = getattr(args, key)
    if args.tau_s is not None: cfg['tau_values_px'] = args.tau_s
    if args.radii is not None: cfg['radii_px'] = args.radii
    if args.gsd is not None: cfg['gsd_m_per_px'] = args.gsd
    if args.crop is not None: cfg['crop'] = dict(zip(('left', 'top', 'width', 'height'), args.crop))
    if args.no_figures: cfg['figures'] = False
    if args.audit: cfg['audit'] = True
    run_pipeline(cfg)


if __name__ == '__main__':
    main()
