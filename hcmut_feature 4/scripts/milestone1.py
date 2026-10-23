"""Isolated Milestone 1 only: validation, preparation, pilot, full-R geometry, tests."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

from ..src.common import OUTPUT, PROJECT, REPOSITORY, isolation, new_run, read_json, write_json
from ..src.geo import request_geo


def main(argv=None):
    isolation()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['validate', 'prepare', 'pilot', 'full', 'test'])
    parser.add_argument('--validation', type=Path)
    parser.add_argument('--prepared', type=Path)
    parser.add_argument('--pilot-proof', type=Path)
    args = parser.parse_args(argv)
    config = read_json(PROJECT/'configs/m1_reference.json')
    if args.stage == 'validate':
        ident, paths = new_run('validation')
        report = request_geo('validate')
        write_json(paths['metadata']/'reference_validation.json', report)
        print(json.dumps(report, indent=2))
        print('VALIDATION', paths['metadata']/'reference_validation.json', flush=True)
    elif args.stage == 'prepare':
        if args.validation is None:
            parser.error('--validation is required')
        _, paths = new_run('preparation')
        validation = read_json(args.validation)['result']
        report = request_geo('prepare', output=str(paths['cache']), config=config, validation=validation)
        write_json(paths['metadata']/'preparation.json', report)
        write_json(paths['metadata']/'validation_snapshot.json', validation)
        print(json.dumps(report, indent=2))
        print('PREPARED', paths['cache'], flush=True)
    elif args.stage in ('pilot', 'full'):
        if args.prepared is None:
            parser.error('--prepared is required')
        from ..src.pipeline import process
        process(args.prepared, config, full=args.stage == 'full', pilot_proof=args.pilot_proof)
    else:
        ident, paths = new_run('tests')
        command = [sys.executable, '-B', '-m', 'pytest', '-v', str(PROJECT/'tests'),
            str(REPOSITORY/'experiments/algo_1/05_candidates/tests/test_hull_no_edt.py'),
            '--basetemp='+str(paths['tmp']/'pytest'),
            '--junitxml='+str(paths['diagnostics']/'pytest.xml'),
            '-o', 'cache_dir='+str(paths['cache']/'pytest'), '--rootdir='+str(PROJECT)]
        with (paths['logs']/'pytest.log').open('x', encoding='utf-8') as log:
            result = subprocess.run(command, cwd=REPOSITORY, stdout=log, stderr=subprocess.STDOUT)
        write_json(paths['metadata']/'execution.json', dict(command=command, exit_code=result.returncode))
        print((paths['logs']/'pytest.log').read_text(encoding='utf-8')[-7000:])
        print('TEST_RUN', ident, flush=True)
        return result.returncode
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
