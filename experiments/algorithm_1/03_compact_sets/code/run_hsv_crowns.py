"""Run HSV + watershed using existing segmentation and line-1 audit helpers."""
from datetime import datetime
import hashlib
import importlib.metadata
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import time
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from shapely.geometry import shape

from gvd_uav.image_io import SegmentationParams, segment_rgb
from gvd_uav.canopy_regions import find_canopy_regions

AUDIT = runpy.run_path(str(Path(__file__).with_name("validate_phase_01_03.py")))
ROOT, GSD = AUDIT["ROOT"], AUDIT["GSD"]


def main():
    started = datetime.now(AUDIT["SAIGON"])
    run = AUDIT["RUNS"] / ("run_" + started.strftime("%Y%m%d_%H%M%S_%f") + "_hsv_crowns")
    run.mkdir(parents=True, exist_ok=False)
    for name in ("figures", "metrics", "geometry", "logs"):
        (run/name).mkdir()
    def note(message):
        print(message, flush=True)
        with (run/"logs/run_log.txt").open("a", encoding="utf-8") as f:
            f.write(message+"\n")
    start = time.perf_counter()
    command = subprocess.list2cmdline([sys.executable, "-B", *sys.argv])
    note("COMMAND: "+command)
    rgb, metadata = AUDIT["input_metadata"]()
    # Byte-identical original JPEG and lossless decoded RGB beside all result figures.
    shutil.copy2(AUDIT["IMAGE"], run/"figures/input.jpg")
    Image.fromarray(np.rint(rgb*255).astype(np.uint8)).save(run/"figures/input_rgb.png")
    assert hashlib.sha256((run/"figures/input.jpg").read_bytes()).hexdigest() == metadata["sha256"]
    with Image.open(run/"figures/input_rgb.png") as im:
        np.testing.assert_array_equal(np.asarray(im), np.rint(rgb*255).astype(np.uint8))
    AUDIT["write_json"](run/"metrics/input_metadata.json", metadata)
    params = SegmentationParams(veg_feature="hsv", region_mode="crowns")
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        segmented = segment_rgb(rgb, GSD, params)
        family = find_canopy_regions(segmented.raster, min_pixels=4, check_pairs=True)
        segmentation = AUDIT["segmentation_metrics"](segmented, params)
        segmentation["vegetation_threshold"] = segmentation.pop("otsu_threshold")
        segmentation["threshold_kind"] = "HSV soft occupancy > 0.5; no Otsu"
        compact = AUDIT["compact_metrics"](segmented.raster, family)
        family.to_geojson(str(run/"geometry/C_k_hsv_crowns.geojson"))
        feats = json.loads((run/"geometry/C_k_hsv_crowns.geojson").read_text())["features"]
        compact["checks"]["geojson_roundtrip"] = len(feats) == family.K and all(
            shape(f["geometry"]).equals(family.geoms[f["properties"]["region_id"]]) for f in feats)
        compact["status"] = "PASS" if all(compact["checks"].values()) else "FAIL"
        np.savez_compressed(run/"geometry/fields_and_labels.npz", canopy_mask=segmented.canopy,
                            Phi=segmented.raster.Phi, g=segmented.raster.G, labels=segmented.raster.labels,
                            labels_after_separation=family.labels)
        Image.fromarray(segmented.canopy.astype(np.uint8)*255).save(run/"figures/canopy_mask.png")
        for compact_mode, filename in ((False, "hsv_crowns.png"), (True, "compact_sets_hsv_crowns.png")):
            fig, ax = plt.subplots(figsize=(8, 10))
            labels = family.labels if compact_mode else segmented.raster.labels
            AUDIT["overlay"](ax, rgb, labels, family, compact_mode)
            ax.set_title(f"HSV + crowns | {'compact sets' if compact_mode else 'instance labels'} | K={family.K}")
            fig.savefig(run/"figures"/filename, dpi=150, bbox_inches="tight")
            plt.close(fig)
        fig, axes = plt.subplots(1, 3, figsize=(16, 7), constrained_layout=True)
        axes[0].imshow(rgb); axes[0].set_title("Original RGB | no resizing"); axes[0].axis("off")
        for ax, is_compact in zip(axes[1:], (False, True)):
            AUDIT["overlay"](ax, rgb, family.labels if is_compact else segmented.raster.labels, family, is_compact)
            ax.set_title(f"HSV + crowns | {'compact sets' if is_compact else 'labels'} | K={family.K}")
        fig.savefig(run/"figures/hsv_crowns_comparison.png", dpi=180)
        plt.close(fig)
        fig, axes = plt.subplots(1, 3, figsize=(14, 6), constrained_layout=True)
        for ax, value, label in zip(axes, (segmented.raster.Phi, segmented.raster.G, segmented.raster.labels), ("Phi", "g", "Instance labels")):
            im = ax.imshow(value, cmap="tab20" if label == "Instance labels" else "viridis")
            ax.set_title(label); fig.colorbar(im, ax=ax)
        fig.savefig(run/"figures/fields_and_labels.png", dpi=150)
        plt.close(fig)
    AUDIT["write_json"](run/"metrics/segmentation_metrics.json", segmentation)
    AUDIT["write_json"](run/"metrics/compact_sets_metrics.json", compact)
    warning_messages = sorted(set(str(w.message) for w in captured))
    ready = segmentation["status"] == "PASS" and compact["status"] == "PASS"
    evidence = dict(command=command, started_at=started.isoformat(), elapsed_seconds=time.perf_counter()-start,
                    python=sys.version, source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    git_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                    versions={m:importlib.metadata.version(m) for m in ("numpy", "scipy", "scikit-image", "shapely", "Pillow", "matplotlib")},
                    warnings=warning_messages, ready_for_phase_04=ready)
    AUDIT["write_json"](run/"metrics/execution.json", evidence)
    lines = ["# HSV + crowns: Phase 01-03 experiment", "", f"Command: `{command}`", "",
             f"Input: {metadata['width']} x {metadata['height']} RGB; no resizing. GSD 0.10 m/pixel is an assumption, not measured ground truth.",
             "Original byte-identical JPEG and decoded RGB PNG are in figures/input.jpg and figures/input_rgb.png, beside result figures.", "",
             f"Phase 01 PASS; Phase 02 {segmentation['status']}; Phase 03 {compact['status']}; Phase 04 input ready: {ready}.",
             f"Labels={segmentation['label_count']}, exported K={compact['K']}; canopy pixels={segmentation['canopy_pixels']}; unlabelled canopy pixels={segmentation['unlabelled_canopy_pixels']}.",
             f"Phi range={segmentation['phi_range']}; g range={segmentation['g_range']}; separation removed {compact['separation_pixels_removed']} pixels / {compact['separation_pixel_area_loss_m2']:.4f} assumed m2.",
             f"Polygon area={compact['polygon_area_after_m2']:.4f} m2; min gap={compact['min_pair_gap_m']} m; holes={compact['total_holes']}; multi-component regions={compact['n_multi_component']}; discarded IDs={compact['discarded_ids']}.",
             f"Failed segmentation checks: {[k for k,v in segmentation['checks'].items() if not v]}; failed compact checks: {[k for k,v in compact['checks'].items() if not v]}.", "",
             "HSV=rgb2hsv(Gaussian(RGB,sigma=(1,1,0)px)). With sigmoid(z)=1/(1+exp(-z)), Phi=sigmoid((S-0.30)/0.03)*sigmoid((Hdeg-55)/4)*sigmoid((170-Hdeg)/4). Initial canopy=Phi>0.5; no Lab/Otsu threshold is used.",
             "g=clip(Gaussian(chromatic ExG,sigma=1px),0,1.5)/1.5. Cleaning, watershed and compact-set conversion use unchanged production defaults; all parameters are in segmentation_metrics.json. Audits are reused from validate_phase_01_03.py.",
             "The new manuscript's Algorithm 1 line-1 assumptions are the authority; these field choices differ from its Section 4.2 numerical example. No GVD/candidates/descriptors/matching/localization computed. No semantic ground truth or measured georeference available.",
             f"Warnings: {warning_messages}", "",
             "[Comparison](figures/hsv_crowns_comparison.png) | [Original input](figures/input.jpg) | [Segmentation](figures/hsv_crowns.png) | [Compact sets](figures/compact_sets_hsv_crowns.png)"]
    (run/"summary.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    note(f"K={compact['K']}; Phase02={segmentation['status']}; Phase03={compact['status']}; unlabelled canopy pixels={segmentation['unlabelled_canopy_pixels']}")
    note("OUTPUT_RUN="+str(run))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
