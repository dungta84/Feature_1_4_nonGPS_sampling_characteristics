"""Width-based main-river exclusion preview; never filter actual descriptors.

The largest component of a *wide core* is selected before a single bounded
dilation. Full binary reconstruction would also flood connected narrow marsh
channels, which is precisely what this experiment is intended to avoid.
"""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import sys
import time
import traceback

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from .artifacts import ROOT, STUDY, file_hash, fresh_directory, hashes_under, write_json


def extract_main_river(water: np.ndarray, radius_px: float, shore_margin_px: float = 10):
    """Return a conservative exclusion mask, selected core and pixel statistics.

    Boolean HxW input uses upper-left image array coordinates. The exterior
    of the image is treated as non-water (a conservative artificial boundary).
    radius_px is a clearance threshold, not an exact hydrological river width.
    No wide core means exclude nothing. No hole filling is performed.
    """
    if not isinstance(water, np.ndarray) or water.ndim != 2 or water.dtype != bool or not water.size:
        raise ValueError("water must be a nonempty boolean HxW array")
    for name, value, positive in (("radius_px", radius_px, True), ("shore_margin_px", shore_margin_px, False)):
        if isinstance(value, bool) or not np.isfinite(value) or value < 0 or (positive and value == 0):
            raise ValueError(f"{name} must be finite and {'positive' if positive else 'nonnegative'}")
    distance = ndi.distance_transform_edt(np.pad(water, 1, constant_values=False))[1:-1, 1:-1]
    cores, count = ndi.label(distance > radius_px, structure=ndi.generate_binary_structure(2, 1))
    selected = np.zeros_like(water)
    if count:
        sizes = np.bincount(cores.ravel())
        sizes[0] = 0
        selected = cores == int(np.argmax(sizes))  # equal areas -> first row-major label
        # One radius-limited dilation, NOT repeated growth/reconstruction.
        expanded = water & (ndi.distance_transform_edt(~selected) <= radius_px)
    else:
        expanded = np.zeros_like(water)
    excluded = expanded & (distance > shore_margin_px)
    kept_water = water & ~excluded
    arrays = {"input_water": water, "distance_to_nonwater_px": distance,
              "selected_wide_core": selected, "main_river_expanded": expanded,
              "excluded_main_river": excluded, "kept_water": kept_water}
    stats = {"status": "wide_core_found" if count else "no_wide_core_keep_all",
             "radius_px": float(radius_px), "shore_margin_px": float(shore_margin_px),
             "wide_core_components": int(count), "selected_core_pixels": int(selected.sum()),
             "input_water_pixels": int(water.sum()), "excluded_pixels": int(excluded.sum()),
             "kept_water_pixels": int(kept_water.sum()),
             "excluded_percent_of_image": float(100 * excluded.mean()),
             "excluded_percent_of_input_water": float(100 * excluded.sum() / max(1, water.sum())),
             "semantic_marsh_ground_truth_available": False, "descriptor_filter_applied": False}
    return arrays, stats


def exclusion_overlay(rgb, arrays):
    """Red = excluded main river; cyan = water kept; RGB = other retained pixels."""
    view = rgb.copy()
    for name, color in (("kept_water", [0, .9, 1]), ("excluded_main_river", [1, .12, .1])):
        mask = arrays[name]
        view[mask] = .42 * view[mask] + .58 * np.array(color)
    return view


def run_comparison(config):
    source = (STUDY / config["source_run"]).resolve()
    if not source.is_relative_to((STUDY / "outputs").resolve()):
        raise ValueError("source_run must be inside research outputs")
    radii = config["core_radii_px"]
    if not isinstance(radii, list) or not radii or len(set(radii)) != len(radii):
        raise ValueError("core_radii_px must contain distinct radii")
    run = fresh_directory(STUDY / "outputs/main_river", "run")
    print(f"OUTPUT_RUN={run}", flush=True)
    started = time.perf_counter()
    try:
        write_json(run / "config.json", config)
        source_manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
        if not source_manifest.get("complete") or hashes_under(source, excluded=("manifest.json",)) != source_manifest["files"]:
            raise ValueError("Source segmentation bundle failed completion/hash checks")
        source_hashes = hashes_under(source)
        paths = [Path(__file__), Path(__file__).with_name("artifacts.py")]
        snapshot = run / "source_snapshot"
        snapshot.mkdir()
        for path in paths:
            (snapshot / path.name).write_bytes(path.read_bytes())
        write_json(run / "provenance.json", {
            "source_run": source.relative_to(ROOT).as_posix(), "source_files_sha256": source_hashes,
            "source_image_provenance": json.loads((source / "provenance.json").read_text(encoding="utf-8")),
            "execution_source_sha256": {p.name: file_hash(p) for p in paths},
            "python": sys.version, "packages": {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "pillow", "matplotlib")},
            "coordinate_units": "pixels; upper-left origin; x=col, y=row",
            "border_policy": "false exterior padded by one pixel; unknown off-image water is not inferred",
            "core_connectivity": 4, "expansion": "single Euclidean dilation bounded by radius_px and input water",
            "random_sampling": False, "production_geometry_modified": False})
        with Image.open(source / "input_rgb.png") as im:
            rgb = np.asarray(im).astype(float) / 255
        with np.load(source / "arrays.npz", allow_pickle=False) as saved:
            inputs = {"legacy_without_canopy": saved["legacy_water"] & ~saved["baseline_tree"],
                      "random_walker": saved["random_walker_water"].copy()}
        cache = run / "cache/matplotlib"
        cache.mkdir(parents=True)
        os.environ["MPLCONFIGDIR"] = str(cache)
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Patch
        fig, axes = plt.subplots(len(inputs), len(radii), figsize=(5 * len(radii), 12),
                                 squeeze=False, constrained_layout=True)
        rows = []
        for row, (name, water) in enumerate(inputs.items()):
            if water.shape != rgb.shape[:2]:
                raise ValueError("Input mask and RGB shape mismatch")
            for col, radius in enumerate(radii):
                arrays, stats = extract_main_river(water, radius, config["shore_margin_px"])
                folder = run / f"{name}_r{radius:g}"
                folder.mkdir()
                np.savez_compressed(folder / "arrays.npz", **arrays)
                for key in ("excluded_main_river", "kept_water", "selected_wide_core"):
                    Image.fromarray(arrays[key].astype(np.uint8) * 255).save(folder / f"{key}.png")
                view = exclusion_overlay(rgb, arrays)
                Image.fromarray(np.rint(view * 255).astype(np.uint8)).save(folder / "overlay.png")
                if np.any(arrays["excluded_main_river"] & ~water) or np.any(arrays["kept_water"] & arrays["excluded_main_river"]):
                    raise RuntimeError("Main-river subset invariant failed")
                stats["input_method"] = name
                write_json(folder / "summary.json", stats)
                rows.append(stats)
                axes[row, col].imshow(view)
                axes[row, col].set_title(f"{name} | radius={radius:g}px\nExclude {stats['excluded_pixels']:,}; keep water {stats['kept_water_pixels']:,}", fontsize=10)
                axes[row, col].axis("off")
        fig.legend(handles=[Patch(color=(1, .12, .1), label="Proposed exclusion: large river"),
                            Patch(color=(0, .9, 1), label="Water kept (not proven marsh)")], loc="lower center", ncol=2)
        fig.savefig(run / "comparison.png", dpi=130)
        plt.close(fig)
        if hashes_under(source) != source_hashes or any(file_hash(p) != file_hash(snapshot / p.name) for p in paths):
            raise RuntimeError("Source bundle or execution source changed during comparison")
        write_json(run / "summary.json", {"complete": True, "selected_radius_px": None,
                   "source_unchanged": True, "elapsed_seconds": time.perf_counter() - started, "comparisons": rows})
        lines = ["# Main river exclusion preview", "", "Red: proposed exclusion. Cyan: water retained. Other pixels: unchanged RGB and retained.",
                 "", "This is geometric width filtering, not ecological marsh classification. No actual descriptor is discarded.",
                 "", "[Comparison](comparison.png)", "", "| Input | Core radius px | Excluded pixels | Water pixels kept |", "|---|---:|---:|---:|"]
        lines += [f"| {s['input_method']} | {s['radius_px']:g} | {s['excluded_pixels']} | {s['kept_water_pixels']} |" for s in rows]
        lines += ["", "Only the largest 4-connected eroded core is expanded once by its radius, clipped to input water. A shore margin is retained.",
                  "Do not replace this with unrestricted binary reconstruction: it would flood connected narrow channels.",
                  "A wide swamp may still be excluded, a main river with a narrow bottleneck may split, and wrong input water remains wrong.",
                  "Thresholds are exploratory pixels, not measured metres. No algorithm/radius is finalized."]
        (run / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        write_json(run / "manifest.json", {"complete": True, "files": hashes_under(run)})
        return run
    except Exception as error:
        (run / "failure.log").write_text(traceback.format_exc(), encoding="utf-8")
        write_json(run / "failure.json", {"complete": False, "error": str(error)})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=STUDY / "configs/main_river.json")
    args = parser.parse_args()
    run_comparison(json.loads(args.config.read_text(encoding="utf-8-sig")))


if __name__ == "__main__":
    main()
