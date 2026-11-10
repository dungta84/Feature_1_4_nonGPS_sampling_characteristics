import argparse
import json

import pytest

from experiments.trials.overlap_resolution.benchmarking import run_benchmark, parser, validate_args
from experiments.trials.overlap_resolution.multi_source_bfs import resolve as bfs
from experiments.trials.overlap_resolution.exact_edt import resolve as edt


@pytest.mark.parametrize("algorithm,resolver",[("multi_source_bfs",bfs),("exact_edt",edt)])
def test_full_benchmark_smoke_pipeline(tmp_path,algorithm,resolver):
    args=parser(algorithm).parse_args(["--suite","smoke","--warmups","0","--samples","1",
                                      "--no-figures","--output",str(tmp_path/"run")])
    root,rows=run_benchmark(algorithm,resolver,args)
    assert len(rows)==4 and all(r["passed"] for r in rows)
    summary=json.loads((root/"smoke/metrics/summary.json").read_text())
    assert summary["timing"]["samples"]==1
    assert len(summary["policies"])==4
    assert (root/"smoke/geometry/ambiguity_2px.geojson").exists()
    with pytest.raises(FileExistsError): run_benchmark(algorithm,resolver,args)


def test_benchmark_rejects_bad_counts():
    args=parser("test").parse_args(["--samples","0"])
    with pytest.raises(ValueError): validate_args(args)
