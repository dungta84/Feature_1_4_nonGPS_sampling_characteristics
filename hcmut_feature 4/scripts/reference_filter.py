"""Run or test reference candidate filtering; all new artifacts remain in HCMUT."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import traceback
import xml.etree.ElementTree as ET

from ..src.common import PROJECT, REPOSITORY, contained, write_json
from ..src.reference_filter import CONFIG, RUNS, configure_cache, execute, new_run


def run_tests(folder, run):
    run = contained(run)
    if not run.is_relative_to(RUNS) or not (run/'metadata/manifest.json').is_file():
        raise ValueError('--run must identify a completed reference filter run')
    candidates = REPOSITORY/'experiments/algo_1/05_candidates/tests'
    paths = [PROJECT/'tests/test_reference_filter.py', REPOSITORY/'tests',
             candidates/'test_candidate_clustering.py', candidates/'test_cc_medoid_convex_hull.py',
             candidates/'test_hull_no_edt.py',
             str(PROJECT/'tests/test_real_artifacts.py')+'::test_completed_run_manifest_source_integrity_and_no_forbidden_stages',
             str(PROJECT/'tests/test_real_artifacts.py')+'::test_real_global_sites_raw_accounting_and_independent_all_site_geometry']
    command = [sys.executable, '-B', '-m', 'pytest', '-v', *map(str, paths),
               '--rootdir='+str(REPOSITORY), '--basetemp='+str(folder/'cache/pytest_tmp'),
               '--junitxml='+str(folder/'metrics/pytest.xml'),
               '-o', 'cache_dir='+str(folder/'cache/pytest')]
    with (folder/'logs/pytest.log').open('x', encoding='utf-8') as log:
        result = subprocess.run(command, cwd=REPOSITORY,
            env=dict(os.environ, HCMUT_REFERENCE_FILTER_RUN=str(run)), stdout=log, stderr=subprocess.STDOUT)
    suites = ET.parse(folder/'metrics/pytest.xml').getroot().iter('testsuite')
    totals = {key: 0 for key in ('tests', 'failures', 'errors', 'skipped')}
    for suite in suites:
        for key in totals:
            totals[key] += int(suite.attrib.get(key, '0'))
    write_json(folder/'metrics/execution.json', dict(command=command, exit_code=result.returncode,
        tests=totals, reference_filter_run=str(run), preserved_environment={
            k: os.environ.get(k) for k in ('TEMP', 'TMP', 'TMPDIR', 'PYTHONPATH')}))
    print((folder/'logs/pytest.log').read_text(encoding='utf-8', errors='replace')[-6500:])
    print('REFERENCE_FILTER_TESTS', folder, flush=True)
    return result.returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('run', 'test'))
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--run', type=Path, help='Completed filter run to verify with stage=test')
    args = parser.parse_args(argv)
    if args.stage == 'test' and args.run is None:
        parser.error('test requires --run')
    if args.stage == 'run' and args.run is not None:
        parser.error('--run is only used by test; filtering always creates a fresh run')
    folder = new_run(args.stage)
    print('REFERENCE_FILTER_OUTPUT', folder, flush=True)
    try:
        configure_cache(folder)
        if args.stage == 'test':
            return run_tests(folder, args.run)
        summary = execute(args.config, folder)
        print(f'RESULT {summary["input_count"]} -> {summary["retained_count"]}; '
              f'reduction={summary["reduction_percent"]:.3f}%', flush=True)
        return 0
    except Exception as exc:
        (folder/'logs/error.log').write_text(traceback.format_exc(), encoding='utf-8')
        write_json(folder/'metadata/failure.json', dict(complete=False, error_type=type(exc).__name__, error=str(exc)))
        raise


if __name__ == '__main__':
    raise SystemExit(main())
