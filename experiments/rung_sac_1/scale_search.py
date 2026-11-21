"""Rung Sac demo 1: localize the 48 queries exactly as `rung_sac_2.scale_search`, no GPS.

The inference and scoring are `rung_sac_2.scale_search.infer` / `evaluate` unchanged (rotation
360 - FlightYawDegree, 15 multiples 0.65-1.00 of the EXIF footprint, smallest D_W, frozen with
SHA-256 before the camera GPS is read, scored against the camera GPS). Only the output folder
(`rung_sac_1/runs/localization/`), the default database (`rung_sac_1/runs/database/run`) and the
report title differ; they are set on the imported module before it runs.
"""

import argparse
from pathlib import Path
import subprocess

from experiments.rung_sac_2 import scale_search as rs2

HERE = Path(__file__).resolve().parent
rs2.RUNS_ROOT = HERE / 'runs' / 'localization'
rs2.DATABASES = HERE / 'runs' / 'database' / 'run'
_report = rs2.report
rs2.report = lambda *a: _report(*a).replace('Rung Sac demo 2', 'Rung Sac demo 1', 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('queries', 'reference'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    parser.add_argument('--tau', type=int, default=rs2.TAU, help='tau_s in working pixels')
    parser.add_argument('--radius', type=int, default=rs2.RADIUS, help='descriptor radius R in working pixels')
    parser.add_argument('--database', type=lambda path: Path(path).resolve(),
                        help='default: runs/database/run/tau_s_<tau>px_R_<radius>px')
    parser.add_argument('--run', type=lambda path: Path(path).resolve(), help='score an existing frozen run')
    args = parser.parse_args()
    args.database = args.database or rs2.DATABASES / f'tau_s_{args.tau}px_R_{args.radius}px'
    try:
        run = args.run or rs2.infer(args)
        print(f'Frozen predictions: {run}')
        print(f'Evaluation: {rs2.evaluate(run, args)}')
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Scale search failed: {exc}\n')


if __name__ == '__main__':
    main()
