"""Step B serial scaling experiment; algorithm-only time is NOT pipeline Big-O."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
from gvd_uav import _gvd_engine
from gvd_uav.polygon_partition import (ALGORITHMS, benchmark_polygon, partition_polygon,
                                       CGAL_MANUAL, CGAL_REFERENCE)

ROOT = Path(__file__).resolve().parents[3]


def run(source, out, algorithms, warmups, samples, min_sample_ms):
    if out.exists():
        raise FileExistsError(f"refusing to overwrite existing output directory: {out}")
    before = source.read_bytes()
    start = time.perf_counter()
    document = json.loads(before)
    parsing_ms = (time.perf_counter()-start)*1000
    features = [f for f in document["features"] if f["properties"]["family"] in
                ("shallow_sawtooth", "deep_sawtooth", "alternating_star")]
    out.mkdir(parents=True)
    (out/"metrics").mkdir(); (out/"figures").mkdir()
    rows = []
    for algorithm in algorithms:
        previous = {}
        for feature in features:
            props = feature["properties"]
            vertices = feature["geometry"]["coordinates"][0]
            start = time.perf_counter()
            result = partition_polygon(vertices, region_id=props["region_id"], algorithm=algorithm)
            pipeline_us = (time.perf_counter()-start)*1e6
            row = dict(algorithm=algorithm, family=props["family"], region_id=props["region_id"],
                       n=result["n_vertices"], reflex=result.get("n_reflex_vertices"),
                       valid=result["is_partition_valid"], status=result["partition_status"],
                       reason=result["reason"], first_call_python_pipeline_us=pipeline_us,
                       validation_us=result.get("validation_time_us"),
                       preparation_us=result.get("preparation_time_us"),
                       verification_us=result.get("verification_time_us"),
                       output_vertices_inserted=result.get("output_boundary_vertices_inserted",0),
                       native_export_us=result.get("native_export_time_us"),
                       binding_and_uninstrumented_us=result.get("binding_and_uninstrumented_us"),
                       independent_verification_us=result.get("independent_verification_ms",0)*1000)
            if not result["is_partition_valid"]:
                rows.append(row)
                print(f"FAILED {algorithm} {props['family']} n={row['n']}: {row['reason']}", flush=True)
                continue
            timing = benchmark_polygon(vertices, algorithm=algorithm, warmups=warmups,
                                       samples=samples, min_sample_ms=min_sample_ms)
            if timing["n_pieces"] != result["n_pieces"]:
                raise RuntimeError("benchmark piece count disagrees with validated output")
            n = row["n"]; median = timing["median_us"]; key=props["family"]
            row.update(n_pieces=result["n_pieces"], median_us=median, p90_us=timing["p90_us"],
                       iterations_per_sample=timing["iterations_per_sample"],
                       observed_clock_tick_us=timing["observed_clock_tick_us"],
                       doubling_ratio=median/previous[key] if key in previous else None,
                       t_over_n=median/n, t_over_n_log2_n=median/(n*np.log2(n)),
                       t_over_n_squared=median/(n*n),
                       minimum_piece_area=result["minimum_piece_area"],
                       tiny_piece_count=result["tiny_piece_count"], samples_us=timing["samples_us"])
            previous[key] = median
            rows.append(row)
            print(f"{algorithm} {key}: n={n}, pieces={result['n_pieces']}, "
                  f"median={median:.3f} us, p90={timing['p90_us']:.3f} us", flush=True)
    fields=sorted({k for r in rows for k in r if k!="samples_us"})
    with (out/"metrics/scaling.csv").open("x",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        writer.writerows({k:r.get(k) for k in fields} for r in rows)
    summary=dict(generated_at_utc=datetime.now(timezone.utc).isoformat(),
                 source=str(source.resolve()), source_sha256=hashlib.sha256(before).hexdigest(),
                 backend=dict(_gvd_engine.convexity_backend_info()),
                 runtime=dict(python=platform.python_version(),platform=platform.platform(),
                              processor=platform.processor()),
                 parsing_ms=parsing_ms, warmups=warmups,samples=samples,min_sample_ms=min_sample_ms,
                 timing_boundary="Native algorithm plus piece construction/destruction; validation, "
                                 "verification, binding conversion and export excluded.",
                 caveats=["Geometric operation bound is not bit-complexity or end-to-end latency.",
                          "Exact output edge subdivision groups supporting lines in "
                          "O((n+E_out) log(n+E_out)+K) geometric operations, separately measured.",
                          "Finite empirical scaling is not a proof of asymptotic Big-O.",
                          "HM O(n) postprocessing assumes a triangulation; whole-call bound not established."],
                 references=[CGAL_MANUAL,CGAL_REFERENCE],cases=rows,
                 failures=[r for r in rows if not r["valid"]])
    with (out/"metrics/scaling_summary.json").open("x",encoding="utf-8") as stream:
        json.dump(summary,stream,indent=2,allow_nan=False);stream.write("\n")
    plot(rows,out/"figures",warmups,samples)
    if source.read_bytes()!=before:
        raise RuntimeError("benchmark source changed")
    return len(summary["failures"])


def plot(rows, out, warmups, samples):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    good=[r for r in rows if r["valid"]]
    groups={}
    for row in good:groups.setdefault((row["algorithm"],row["family"]),[]).append(row)
    fig,axes=plt.subplots(1,2,figsize=(13,5),layout="constrained")
    for (algorithm,family),values in groups.items():
        n=[v["n"] for v in values]
        label=f"{algorithm}: {family}"
        axes[0].loglog(n,[v["median_us"] for v in values],"o-",label=label)
        axes[1].semilogx(n[1:],[v["doubling_ratio"] for v in values[1:]],"o-",label=label,base=2)
    axes[0].set(xlabel="Vertices n",ylabel="Partition median (us)",
                title=f"Measured T(n), {warmups} warmups / {samples} samples")
    axes[1].axhline(2,color="gray",ls="--",lw=.7);axes[1].axhline(4,color="gray",ls=":",lw=.7)
    axes[1].set(xlabel="Vertices n",ylabel="T(n) / T(n/2)",title="Doubling ratios; empirical only")
    for ax in axes:ax.grid(alpha=.25);ax.legend(fontsize=6)
    fig.savefig(out/"05_scaling_and_doubling.png",dpi=180);plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(16,5),layout="constrained")
    for (algorithm,family),values in groups.items():
        for ax,field in zip(axes,("t_over_n","t_over_n_log2_n","t_over_n_squared")):
            ax.loglog([v["n"] for v in values],[v[field] for v in values],"o-",label=f"{algorithm}: {family}")
    for ax,title in zip(axes,("T(n)/n","T(n)/(n log2 n)","T(n)/n²")):
        ax.set(xlabel="Vertices n",ylabel="Normalized us",title=title);ax.grid(alpha=.25);ax.legend(fontsize=6)
    fig.suptitle("Normalized native timings; not an asymptotic proof")
    fig.savefig(out/"06_normalized_scaling.png",dpi=180);plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geojson",type=Path,default=ROOT/"tests/fixtures/partition/partition_cases.geojson")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--algorithm",choices=(*ALGORITHMS,"both"),default="both")
    parser.add_argument("--warmups",type=int,default=5)
    parser.add_argument("--samples",type=int,default=31)
    parser.add_argument("--min-sample-ms",type=float,default=10)
    args=parser.parse_args()
    if args.warmups<0 or args.samples<1 or not np.isfinite(args.min_sample_ms) or not 0<args.min_sample_ms<=1000:
        parser.error("invalid benchmark warmups/samples/min_sample_ms")
    try:
        failures=run(args.geojson,args.out,ALGORITHMS if args.algorithm=="both" else (args.algorithm,),
                     args.warmups,args.samples,args.min_sample_ms)
        print(f"Scaling complete; failed cases: {failures}")
        return 1 if failures else 0
    except (OSError,ValueError,RuntimeError) as exc:
        print(f"benchmark error: {exc}");return 2


if __name__=="__main__":
    raise SystemExit(main())

