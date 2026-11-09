"""Benchmark export: aggregate M3 evaluation runs for the tau_s ablation study."""
from __future__ import annotations

import argparse
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)

    exp = sub.add_parser('export', help='Produce benchmark_results/ from completed M3 evaluation runs')
    exp.add_argument('--tau0-eval', type=Path, required=True,
                     help='m3_evaluation run for tau_s=0 (unfiltered)')
    exp.add_argument('--tau0-benchmark', type=Path, required=True,
                     help='m3_benchmark run for tau_s=0')
    exp.add_argument('--tau0-m2db', type=Path, required=True,
                     help='m2_reference_db run for tau_s=0')
    exp.add_argument('--tau10-eval', type=Path,
                     help='m3_evaluation run for tau_s=10px')
    exp.add_argument('--tau10-benchmark', type=Path,
                     help='m3_benchmark run for tau_s=10px')
    exp.add_argument('--tau10-filter', type=Path,
                     help='reference_candidate_filter run for tau_s=10px')
    exp.add_argument('--tau10-m2db', type=Path,
                     help='m2_reference_db run for tau_s=10px')
    exp.add_argument('--tau20-eval', type=Path,
                     help='m3_evaluation run for tau_s=20px')
    exp.add_argument('--tau20-benchmark', type=Path,
                     help='m3_benchmark run for tau_s=20px')
    exp.add_argument('--tau20-filter', type=Path,
                     help='reference_candidate_filter run for tau_s=20px')
    exp.add_argument('--tau20-m2db', type=Path,
                     help='m2_reference_db run for tau_s=20px')
    exp.add_argument('--tau40-eval', type=Path,
                     help='m3_evaluation run for tau_s=40px')
    exp.add_argument('--tau40-benchmark', type=Path,
                     help='m3_benchmark run for tau_s=40px')
    exp.add_argument('--tau40-filter', type=Path,
                     help='reference_candidate_filter run for tau_s=40px')
    exp.add_argument('--tau40-m2db', type=Path,
                     help='m2_reference_db run for tau_s=40px')

    args = parser.parse_args(argv)

    if args.command == 'export':
        from ..src.benchmark_export import export

        runs = [dict(tau_s_px=0, evaluation_run=args.tau0_eval,
                     benchmark_run=args.tau0_benchmark, filter_run=None,
                     m2_db_run=args.tau0_m2db)]

        for tau, eval_arg, bench_arg, filt_arg, m2db_arg in (
            (10, args.tau10_eval, args.tau10_benchmark, args.tau10_filter, args.tau10_m2db),
            (20, args.tau20_eval, args.tau20_benchmark, args.tau20_filter, args.tau20_m2db),
            (40, args.tau40_eval, args.tau40_benchmark, args.tau40_filter, args.tau40_m2db),
        ):
            if eval_arg and bench_arg and m2db_arg:
                runs.append(dict(tau_s_px=tau, evaluation_run=eval_arg,
                                 benchmark_run=bench_arg, filter_run=filt_arg,
                                 m2_db_run=m2db_arg))

        folder = export(runs)
        print('BENCHMARK_RESULTS', folder, flush=True)

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
