"""M3 entrypoint: freeze predictions first, evaluate in a separate process later."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
from ..src.m3_runtime import configure


def main(argv=None):
    configure()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['infer','worker','evaluate','test'])
    parser.add_argument('--run',type=Path)
    parser.add_argument('--index',type=int)
    parser.add_argument('--baseline',type=Path)
    parser.add_argument('--evaluation',type=Path)
    parser.add_argument('--reuse-run',type=Path)
    parser.add_argument('--protocol',type=Path,
                        help='Override m3_protocol.json path for ablation runs')
    args=parser.parse_args(argv)
    if args.protocol:
        from ..src import m3_io as _m3io
        _m3io.PROTOCOL = args.protocol.resolve()
        os.environ['HCMUT_M3_PROTOCOL'] = str(_m3io.PROTOCOL)
    if args.stage=='infer':
        from ..src.m3_predict import infer
        infer(args.run,reuse_run=args.reuse_run)
    elif args.stage=='worker':
        if args.run is None or args.index is None: parser.error('--run and --index required')
        from ..src.m3_predict import worker
        worker(args.run,args.index)
    elif args.stage=='evaluate':
        if args.run is None: parser.error('--run required')
        from ..src.m3_evaluate import evaluate
        evaluate(args.run,baseline=args.baseline)
    else:
        from ..src.m3_tests import run_tests
        return run_tests(args.run,args.evaluation)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
