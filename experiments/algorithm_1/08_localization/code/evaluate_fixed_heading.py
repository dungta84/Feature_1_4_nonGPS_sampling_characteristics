"""Reproduce the fixed-heading RGB crop milestone (GSD is assumed, not measured).

Run with a fresh output directory:
  python experiments/algorithm_1/phase_08_localization/code/evaluate_fixed_heading.py
Or evaluate an existing crop:
  python experiments/algorithm_1/phase_08_localization/code/evaluate_fixed_heading.py --query query.png --gt query.json
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
from PIL import Image

from gvd_uav.data_types import SABDConfig
from gvd_uav.image_io import generate_query, load_rgb, segment_rgb, SegmentationParams
from gvd_uav.reference_map import (DroneParams, ReferenceMap, default_map_filter,
                                    default_query_filter)
from gvd_uav.uav_localization import extract_candidates

ROOT = Path(__file__).resolve().parents[4]
EXPERIMENT = ROOT / "experiments/algorithm_1/testing/phase_08_localization"
RUN_ID = datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
HERE = ROOT / "examples"
WINDOWS = {
    "non_square": (100, 400, 360, 240),
    "river_crop": (500, 350, 300, 300),
    "matching_failure": (300, 250, 300, 300),
    "no_candidates": (700, 300, 176, 240),
}


def evaluate(result, gt, map_shape, gsd, query_shape):
    """Evaluate an already computed result; all pixel centres here use edges."""
    if (gt["height"], gt["width"]) != tuple(query_shape):
        raise ValueError("ground-truth dimensions do not match query image")
    x0, y0, w, h = (gt[k] for k in ("x0", "y0", "width", "height"))
    if x0 < 0 or y0 < 0 or x0 + w > map_shape[1] or y0 + h > map_shape[0]:
        raise ValueError("ground-truth footprint is outside the reference")
    centre = np.array([x0 + w / 2, y0 + h / 2])
    if not np.allclose(centre, [gt["center_x"], gt["center_y"]], rtol=0, atol=1e-9):
        raise ValueError("inconsistent ground-truth centre")
    world = np.array([centre[0] * gsd, (map_shape[0] - centre[1]) * gsd])
    predicted = None if result.position_px is None else (np.array(result.position_px) + 0.5)
    error = None if predicted is None else float(np.linalg.norm(predicted - centre))
    return {"ground_truth": gt, "gt_centre_m": world.tolist(),
            "predicted_centre_px_edge": None if predicted is None else predicted.tolist(),
            "error_px": error, "error_m": None if error is None else error * gsd}


def localize_and_evaluate(ref, query, gt_path):
    result = ref.localize(query, DroneParams(gsd_m=ref.gsd, fixed_heading_zero=True),
                          fcfg=default_query_filter())
    # First GT read occurs after localization; only RGB and GSD enter the estimator.
    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    return result, evaluate(result, gt, ref.shape, ref.gsd, query.shape[:2])


def diagnostics(rgb, gsd, params, cfg, fcfg, folder):
    """Re-run the independent RGB front end to export inspectable diagnostics."""
    folder.mkdir()
    seg = segment_rgb(rgb, gsd, params)
    candidates, stats = extract_candidates(seg.raster, cfg, fcfg)
    water = np.zeros(seg.canopy.shape, bool) if seg.water is None else seg.water
    for name, mask in (("canopy", seg.canopy), ("river", water)):
        Image.fromarray(mask.astype(np.uint8) * 255).save(folder / f"{name}_mask.png")
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    axes[0].imshow(rgb); axes[0].set_title("RGB and retained candidates")
    for c in candidates:
        x, y = c.x / gsd
        axes[0].plot(x - .5, rgb.shape[0] - y - .5, "r." if c.kind == "voronoi" else "c.")
    axes[1].imshow(seg.raster.labels, cmap="nipy_spectral", interpolation="nearest")
    axes[1].set_title("Watershed canopy instances")
    axes[2].imshow(water, cmap="Blues"); axes[2].set_title("River mask")
    for ax in axes:
        ax.set_axis_off()
    fig.tight_layout(); fig.savefig(folder / "segmentation.png", dpi=140); plt.close(fig)
    report = {k: v for k, v in stats.items() if isinstance(v, (int, float))}
    report.update(otsu_threshold=seg.veg_threshold, canopy_fraction=float(seg.canopy.mean()),
                  river_fraction=float(water.mean()), query_frame_origin=list(seg.raster.origin))
    (folder / "diagnostics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def plot_result(reference, query, result, evaluation, path):
    fig, (ax, qax) = plt.subplots(1, 2, figsize=(13, 7), gridspec_kw={"width_ratios": [1.4, 1]})
    H, W = reference.shape[:2]
    h, w = query.shape[:2]
    # Edge-coordinate extents align exactly with crop sidecars.
    ax.imshow(reference, extent=(0, W, H, 0))
    gt = evaluation["ground_truth"]
    ax.add_patch(Rectangle((gt["x0"], gt["y0"]), w, h, fill=False,
                           edgecolor="lime", linewidth=2, label="GT footprint"))
    ax.plot(gt["center_x"], gt["center_y"], "g+", ms=12, label="GT centre")
    predicted = evaluation["predicted_centre_px_edge"]
    if predicted is not None:
        ax.add_patch(Rectangle((predicted[0] - w / 2, predicted[1] - h / 2), w, h,
                               fill=False, edgecolor="magenta", linestyle="--", linewidth=2,
                               label="Predicted footprint"))
        ax.plot(*predicted, "m*", ms=12, label="Predicted centre")
    for rank, match in enumerate(result.top_reference_matches, 1):
        x, y = match.position_m
        px, py = x / result.gsd_used_m, H - y / result.gsd_used_m
        ax.plot(px, py, "o", color="yellow" if rank == 1 else "cyan", mec="black")
        ax.annotate(str(rank), (px, py), xytext=(5, 5), textcoords="offset points", color="black",
                    bbox=dict(facecolor="white", alpha=.8, edgecolor="none", pad=1))
    ax.set_xlim(0, W); ax.set_ylim(H, 0)
    ax.set_title("Reference: Top-5 points numbered by L2 distance")
    ax.legend(loc="upper right", fontsize=8)
    qax.imshow(query, extent=(0, w, h, 0))
    selected = result.selected_query_candidate
    if selected is not None:
        x, y = selected.position_m
        qax.plot(x / result.gsd_used_m, h - y / result.gsd_used_m, "y*", mec="black", ms=15)
        qax.set_title(f"Selected query point {selected.candidate_id}\n{selected.candidate_type}")
    else:
        qax.set_title("No usable query candidate")
    for a in (ax, qax):
        a.set_xlabel("x (pixels, edge coordinates)"); a.set_ylabel("y (pixels)")
    err = evaluation["error_m"]
    title = "No localization estimate" if err is None else f"Centre error: {err:.4f} m / {evaluation['error_px']:.4f} px"
    fig.suptitle(title + " | heading fixed at 0 degrees | GSD assumed 0.10 m/px")
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reference", type=Path, default=HERE / "rung-ngap-man-can-gio-viviu-14.jpg")
    ap.add_argument("--query", type=Path)
    ap.add_argument("--gt", type=Path, help="evaluation-only crop sidecar")
    ap.add_argument("--out", type=Path, default=EXPERIMENT / "runs/trials/fixed_heading" / RUN_ID)
    a = ap.parse_args(argv)
    if bool(a.query) != bool(a.gt):
        ap.error("--query and --gt must be supplied together")
    a.out.mkdir(parents=True, exist_ok=False)
    params = SegmentationParams(veg_feature="lab", region_mode="crowns", veg_threshold=None)
    cfg = SABDConfig(R=6, n_r=4, n_theta=16)
    gsd = 0.10
    rgb = load_rgb(str(a.reference))
    ref = ReferenceMap.build(a.reference, gsd, seg=params, sabd=cfg, fcfg=default_map_filter())
    ref.save(a.out / "map")
    ref_stats = diagnostics(rgb, gsd, params, cfg, default_map_filter(), a.out / "reference")
    jobs = []
    if a.query:
        jobs.append((a.query.stem, a.query, a.gt))
    else:
        for name, window in WINDOWS.items():
            query_path = a.out / "queries" / f"{name}.png"
            generate_query(a.reference, *window, query_path)
            jobs.append((name, query_path, query_path.with_suffix(".json")))
    records = []
    for name, query_path, gt_path in jobs:
        query = load_rgb(str(query_path))
        result, evaluation = localize_and_evaluate(ref, query, gt_path)
        folder = a.out / name
        stats = diagnostics(query, gsd, params, cfg, default_query_filter(), folder)
        record = {"query": name, "localization": asdict(result), "evaluation": evaluation,
                  "segmentation": stats}
        (folder / "result.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        plot_result(rgb, query, result, evaluation, folder / "localization.png")
        records.append(record)
        print(f"{name}: error_m={evaluation['error_m']}, success={result.success}, {result.message}")
    report = {"gsd_assumed_m": gsd, "segmentation": asdict(params), "sabd": asdict(cfg),
              "reference": ref_stats, "queries": records}
    (a.out / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
