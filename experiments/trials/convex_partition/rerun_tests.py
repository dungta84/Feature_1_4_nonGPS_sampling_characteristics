"""Replay the two documented datasets into fresh, stage-specific outputs."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments/convex_partition"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-name", required=True, help="unused run directory name")
    args = parser.parse_args()
    if not args.run_name.startswith("run_") or Path(args.run_name).name != args.run_name:
        parser.error("run-name must be a single directory name starting with run_")
    paths = {
        "check_convex_non_convex": RESULTS / "check_convex/check_convex_non_convex" / args.run_name,
        "check_convex_convex": RESULTS / "check_convex/check_convex_convex" / args.run_name,
        "partition_non_convex": RESULTS / "partition/partition_non_convex" / args.run_name,
        "partition_convex": RESULTS / "partition/partition_convex" / args.run_name,
    }
    manifest = RESULTS / f"verification_{args.run_name}.json"
    if manifest.exists() or any(path.exists() for path in paths.values()):
        parser.error("choose a new run-name; an output already exists")
    sources = [ROOT / name for name in (
        "experiments/algorithm_1/testing/phase_08_localization/results/output_steps/C_k_crowns.geojson",
        "examples/rung-ngap-man-can-gio-viviu-14.jpg",
        "tests/fixtures/convexity/synthetic_convex_polygons.geojson",
        "tests/fixtures/convexity/coordinate_canvas.png",
    )]
    evidence = dict(run_name=args.run_name, started_at_utc=datetime.now(timezone.utc).isoformat(),
                    interpreter=sys.executable, status="running", commands=[],
                    sources=[dict(path=str(p.relative_to(ROOT)), sha256=digest(p)) for p in sources],
                    output_directories={k: str(v.relative_to(ROOT)) for k, v in paths.items()})

    def save():
        manifest.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    def run(label, arguments, log):
        log.parent.mkdir(parents=True, exist_ok=True)
        command = [sys.executable, "-B", *map(str, arguments)]
        record = dict(label=label, command=command, cwd=str(ROOT),
                      log=str(log.relative_to(ROOT)), started_at_utc=datetime.now(timezone.utc).isoformat())
        evidence["commands"].append(record)
        save()
        print(f"START {label}", flush=True)
        started = time.perf_counter()
        with log.open("x", encoding="utf-8") as stream:
            result = subprocess.run(command, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
        record.update(exit_code=result.returncode, wall_seconds=round(time.perf_counter() - started, 3))
        save()
        print(f"END {label}: exit {result.returncode}, {record['wall_seconds']} s", flush=True)
        if result.returncode:
            evidence["status"] = "failed"
            save()
            raise RuntimeError(f"{label} failed; inspect {log}")

    generated = paths["check_convex_convex"] / "geometry/synthetic_convex_polygons.geojson"
    canvas = generated.with_name("coordinate_canvas.png")
    run("check stored synthetic fixture", ["tests/fixtures/convexity/generate_convex_fixtures.py", "--check"],
        paths["check_convex_convex"] / "logs/fixture_check.log")
    run("regenerate 20 convex polygons", ["tests/fixtures/convexity/generate_convex_fixtures.py",
        "--output", generated, "--canvas", canvas], paths["check_convex_convex"] / "logs/fixture_generation.log")
    if digest(generated) != digest(sources[2]) or digest(canvas) != digest(sources[3]):
        raise RuntimeError("regenerated synthetic artifacts differ from the certified source")
    evidence["synthetic_regeneration_matches_source"] = True
    for kind, source, image in (("non_convex", sources[0], sources[1]), ("convex", generated, canvas)):
        out = paths[f"check_convex_{kind}"]
        run(f"check_convex {kind}", ["-m", "gvd_uav.polygon_convexity", "--geojson", source,
            "--image", image, "--out", out, "--repetitions", "100", "--warmups", "5"],
            out / "logs/classification_cli.log")
    run("synthetic dataset overview", ["experiments/convex_partition/code/plot_convexity_fixture.py", "--geojson", generated,
        "--csv", paths["check_convex_convex"] / "metrics/convexity_classification.csv",
        "--out", paths["check_convex_convex"] / "figures/01_synthetic_convex_dataset.png"],
        paths["check_convex_convex"] / "logs/overview.log")
    # Run benchmarks serially so these tasks do not compete with each other.
    for kind, source, image in (("non_convex", sources[0], sources[1]), ("convex", generated, None)):
        out = paths[f"partition_{kind}"]
        for algorithm in ("greene", "hertel_mehlhorn"):
            arguments = ["-m", "gvd_uav.polygon_partition", "--geojson", source, "--algorithm", algorithm,
                         "--out", out / algorithm, "--warmups", "5", "--samples", "31", "--min-sample-ms", "10"]
            if image:
                arguments += ["--image", image]
            run(f"partition {kind}: {algorithm}", arguments, out / f"logs/{algorithm}_cli.log")
    regression = paths["partition_non_convex"]
    (regression / "metrics").mkdir(exist_ok=True)
    regression_runs = ROOT / "experiments/regression/runs"
    before = set(regression_runs.glob("run_*"))
    run("full regression suite", ["experiments/run_tests.py"], regression / "logs/full_pytest.log")
    fresh = set(regression_runs.glob("run_*")) - before
    if len(fresh) != 1:
        raise RuntimeError("could not identify the new regression artifact directory")
    regression_run = fresh.pop()
    shutil.copyfile(regression_run / "metrics/pytest.xml", regression / "metrics/pytest.xml")
    evidence["regression_artifacts"] = str(regression_run.relative_to(ROOT))
    for source in evidence["sources"]:
        if digest(ROOT / source["path"]) != source["sha256"]:
            raise RuntimeError(f"input changed: {source['path']}")
    evidence.update(status="commands_passed", finished_at_utc=datetime.now(timezone.utc).isoformat(),
                    source_hashes_unchanged=True)
    save()
    print(f"All commands passed. Execution evidence: {manifest}", flush=True)


if __name__ == "__main__":
    main()
