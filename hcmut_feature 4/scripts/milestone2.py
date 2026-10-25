"""Isolated M2: reuse experimental kernels/pipeline and immutable full-R M1."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
import os

from ..src.common import PROJECT, REPOSITORY, isolation, write_json
from ..src import m2_io as io


def main(argv=None):
    isolation()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['build', 'build_filtered', 'pilot', 'verify', 'test'])
    parser.add_argument('--database', type=Path)
    parser.add_argument('--pilot', type=Path)
    parser.add_argument('--dataset-root', type=Path)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--reuse', type=Path)
    parser.add_argument('--calibrations', type=Path)
    parser.add_argument('--filter-run', type=Path,
                        help='Completed reference_candidate_filter run for build_filtered')
    args = parser.parse_args(argv)
    cfg = io.config()
    if args.stage == 'build':
        from ..src.m2_reference import build
        build(cfg)
    elif args.stage == 'build_filtered':
        if args.filter_run is None:
            parser.error('build_filtered requires --filter-run')
        from ..src.m2_filtered import build_filtered
        build_filtered(cfg, args.filter_run)
    elif args.stage == 'pilot':
        if args.database is None:
            parser.error('--database is required; no implicit database rebuild')
        from ..src.m2_query import pilot
        pilot(args.database, cfg, root=args.dataset_root, limit=args.limit,
              reuse=args.reuse, calibrations=args.calibrations)
    elif args.stage == 'verify':
        if args.database is None or args.pilot is None:
            parser.error('--database and --pilot required')
        from ..src.m2_verification import verify
        verify(args.database, args.pilot, cfg)
    else:
        folder = io.fresh('m2_tests')
        command = [sys.executable, '-B', '-m', 'pytest', '-v', str(PROJECT/'tests'),
            str(REPOSITORY/'experiments/algo_1/05_candidates/tests/test_hull_no_edt.py'),
            str(REPOSITORY/'experiments/algo_1/06_descriptor/tests/test_descriptor.py'),
            str(REPOSITORY/'experiments/algo_1/06_descriptor/tests/test_bins.py'),
            str(REPOSITORY/'experiments/algo_1/07_matching/tests/test_ranking.py'),
            '--basetemp='+str(folder/'tmp'), '--junitxml='+str(folder/'pytest.xml'),
            '-o', 'cache_dir='+str(folder/'cache'), '--rootdir='+str(PROJECT)]
        env = dict(os.environ)
        if args.database:
            env['HCMUT_M2_DATABASE'] = str(args.database.resolve())
        if args.pilot:
            env['HCMUT_M2_PILOT'] = str(args.pilot.resolve())
        with (folder/'pytest.log').open('x', encoding='utf-8') as log:
            result = subprocess.run(command, cwd=REPOSITORY, stdout=log, stderr=subprocess.STDOUT, env=env)
        write_json(folder/'execution.json', dict(command=command, exit_code=result.returncode,
            database=str(args.database) if args.database else None, pilot=str(args.pilot) if args.pilot else None))
        print((folder/'pytest.log').read_text(encoding='utf-8')[-9000:])
        print('M2_TESTS', folder, flush=True)
        return result.returncode
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
