"""Run both segmentation methods without publishing or integrating a method."""
import argparse
from dataclasses import asdict
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback

import numpy as np
from PIL import Image

from .artifacts import ROOT, STUDY, file_hash, fresh_directory, hashes_under, write_json
from .river_trees import ResearchConfig, segment_scene


def run_experiment(config: ResearchConfig) -> Path:
    run = fresh_directory(STUDY / "outputs", "run")
    print(f"OUTPUT_RUN={run}", flush=True)
    started = time.perf_counter()
    # Only process-local plotting cache; never change TEMP/TMP or PYTHONPATH.
    cache = run / "cache" / "matplotlib"
    cache.mkdir(parents=True)
    os.environ["MPLCONFIGDIR"] = str(cache)
    image = Path(config.image)
    if not image.is_absolute():
        image = ROOT / image
    log = run / "progress.log"

    def progress(message):
        print(message, flush=True)
        with log.open("a", encoding="utf-8") as out:
            out.write(message + "\n")

    try:
        write_json(run / "config.json", asdict(config))
        image_hash = file_hash(image)
        sources = list((STUDY / "code").glob("*.py")) + [ROOT / "python/gvd_uav/image_io.py"]
        source_hashes = {p.relative_to(ROOT).as_posix(): file_hash(p) for p in sources}
        snapshots = run / "source_snapshot"
        snapshots.mkdir()
        for path in sources:
            (snapshots / path.name).write_bytes(path.read_bytes())
        git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True)
        git_status = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True)
        write_json(run / "provenance.json", {
            "image": str(image), "image_sha256": image_hash,
            "source_sha256": source_hashes,
            "source_snapshots": {p.relative_to(ROOT).as_posix(): f"source_snapshot/{p.name}" for p in sources},
            "git_head": git.stdout.strip(),
            "git_worktree_dirty": bool(git_status.stdout), "python": sys.version,
            "platform": platform.platform(), "processor": platform.processor(),
            "packages": {p: importlib.metadata.version(p) for p in
                         ("numpy", "scipy", "scikit-image", "pillow", "matplotlib", "gvd-uav")},
            "random_sampling": False, "hand_marked_seeds": False,
            "resized": False, "gsd_is_assumed": True,
            "coordinate_convention": "upper-left pixel array; x=col, y=row"})
        with Image.open(image) as im:
            if im.mode != "RGB":
                raise ValueError("Experiment requires an RGB image; no implicit mode conversion")
            rgb_u8 = np.asarray(im).copy()
        Image.fromarray(rgb_u8).save(run / "input_rgb.png")
        rgb = rgb_u8.astype(np.float64) / 255
        progress(f"Segmenting {rgb.shape[1]}x{rgb.shape[0]} RGB without resizing")
        arrays, summary = segment_scene(rgb, config)
        progress(f"Segmentation complete: {summary['random_walker']}")
        np.savez_compressed(run / "arrays.npz", **arrays)
        from .figures import export_figures
        export_figures(run, rgb, arrays)
        for method in ("baseline", "random_walker"):
            water, trees = arrays[f"{method}_water"], arrays[f"{method}_tree"]
            if water.shape != rgb.shape[:2] or np.any(water & trees) or not np.all(water | trees):
                raise RuntimeError("Two-class mask coverage invariant failed")
            for label in ("water", "tree"):
                with Image.open(run / "masks" / f"{method}_{label}.png") as saved:
                    if not np.array_equal(np.asarray(saved) > 0, arrays[f"{method}_{label}"]):
                        raise RuntimeError("Saved PNG differs from computed mask")
        if file_hash(image) != image_hash or any(file_hash(ROOT / p) != h for p, h in source_hashes.items()):
            raise RuntimeError("Input or execution source changed during the run")
        summary.update(complete=True, status="computed_not_selected",
                       elapsed_total_seconds=time.perf_counter() - started,
                       input_and_source_hashes_unchanged=True, png_roundtrip_verified=True)
        write_json(run / "summary.json", summary)
        lines = ["# River / tree segmentation comparison", "",
                 "Status: computed successfully; visual review and method selection remain separate.", "",
                 "Blue = river; green = tree. All pixels are forced into these two labels.", "",
                 "| Method | River pixels | Tree pixels | River % |", "|---|---:|---:|---:|"]
        for name in ("baseline", "random_walker"):
            m = summary[name]
            lines.append(f"| {name} | {m['river_pixels']} | {m['tree_pixels']} | {m['river_percent']:.3f} |")
        lines += ["", "- [Comparison](figures/comparison.png)",
                  "- [Detail crops](figures/detail_comparison.png)",
                  "- [Seeds, diffusion score and uncertainty](figures/seeds_probability_uncertainty.png)", "",
                  "## Limits", "",
                  "Lab/Otsu's complement means non-canopy, not validated water. The legacy water mask is a separate diagnostic.",
                  "Automatic seeds are color heuristics, not ground truth. Random Walker scores are not calibrated semantic confidence.",
                  "Mud, boats, dead trees, shadows and wakes have no separate class; inspect their forced labels.",
                  "No labeled ground truth: no IoU, accuracy or flight-position claim. No descriptor/candidate filtering is applied.",
                  "GSD 0.1 m/pixel is only an assumed production-baseline setting; areas are reported in pixels.",
                  "A numerically complete run does not establish a selected method or approve pipeline integration."]
        (run / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        progress("PNG roundtrips, mask coverage, input and source hashes verified")
        write_json(run / "manifest.json", {"complete": True, "files": hashes_under(run, excluded=("manifest.json",))})
        return run
    except Exception as error:
        (run / "failure.log").write_text(traceback.format_exc(), encoding="utf-8")
        write_json(run / "failure.json", {"complete": False, "error_type": type(error).__name__, "error": str(error)})
        progress(f"FAILED: {error}")
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=STUDY / "configs/default.json")
    args = parser.parse_args()
    config = ResearchConfig(**json.loads(args.config.read_text(encoding="utf-8-sig")))
    run_experiment(config)


if __name__ == "__main__":
    main()
