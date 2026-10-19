"""Reproducible Algorithm 1 line-1 audit only; no downstream pipeline calls."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.colors import hsv_to_rgb
import numpy as np
from PIL import Image
import shapely
from skimage import measure

from gvd_uav.image_io import load_rgb, segment_rgb, SegmentationParams
from gvd_uav.canopy_regions import find_canopy_regions

ROOT = Path(__file__).resolve().parents[4]
RUNS = ROOT / "experiments/algorithm_1/testing/phase_03_compact_sets/runs/trials"
IMAGE = ROOT / "examples/rung-ngap-man-can-gio-viviu-14.jpg"
GSD = 0.10
DOMAIN_TOL_M = 1e-10
SAIGON = timezone(timedelta(hours=7), "Asia/Saigon")


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def ids(labels):
    return sorted(map(int, np.unique(labels[labels > 0])))


def input_metadata(image=IMAGE):
    with Image.open(image) as im:
        raw = np.asarray(im)
        mode = im.mode
    rgb = load_rgb(str(image), scale=1.0)
    if mode != "RGB" or raw.dtype != np.uint8 or raw.ndim != 3 or raw.shape[2] != 3:
        raise ValueError("This experiment requires an existing 8-bit RGB image")
    if rgb.shape != raw.shape or not np.isfinite(rgb).all() or rgb.min() < 0 or rgb.max() > 1:
        raise ValueError("Invalid loaded RGB")
    np.testing.assert_array_equal(rgb, raw.astype(np.float64) / 255.0)
    h, w, channels = rgb.shape
    metadata = dict(image=image.relative_to(ROOT).as_posix(),
                    sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                    width=w, height=h, channels=channels, source_mode=mode,
                    source_dtype=str(raw.dtype), source_range=[int(raw.min()), int(raw.max())],
                    loaded_dtype=str(rgb.dtype), loaded_range=[float(rgb.min()), float(rgb.max())],
                    gsd_m_per_pixel=GSD, gsd_status="assumption, not measured ground truth",
                    omega_xyxy_m=[0., 0., w * GSD, h * GSD],
                    omega_area_m2=w * h * GSD ** 2, pixel_area_m2=GSD ** 2,
                    coordinate_convention="local metres; lower-left origin (0,0); x right, y up; "
                    "pixel centre (row r,col c) -> ((c+0.5)*0.10,(H-r-0.5)*0.10); "
                    "no geographic CRS or proven east/north alignment",
                    resizing=False, load_scale=1.0, status="PASS")
    return rgb, metadata


def segmentation_metrics(seg, params):
    lab, phi, g = seg.raster.labels, seg.raster.Phi, seg.raster.G
    shape = seg.rgb.shape[:2]
    checks = dict(dimensions_match=all(a.shape == shape for a in (seg.canopy, lab, phi, g, seg.exg))
                  and (seg.water is None or seg.water.shape == shape),
                  phi_finite=bool(np.isfinite(phi).all()), phi_in_unit_interval=bool(((phi >= 0) & (phi <= 1)).all()),
                  g_finite=bool(np.isfinite(g).all()), g_nonnegative=bool((g >= 0).all()),
                  labels_integer_nonnegative=bool(np.issubdtype(lab.dtype, np.integer) and (lab >= 0).all()),
                  canopy_equals_positive_labels=bool(np.array_equal(seg.canopy, lab > 0)),
                  nonempty=bool(seg.canopy.any() and ids(lab)))
    components = measure.label(seg.canopy, connectivity=2)
    missing = seg.canopy & (lab == 0)
    missing_ids = ids(components[missing])
    return dict(status="PASS" if all(checks.values()) else "FAIL", checks=checks,
                parameters=asdict(params), otsu_threshold=float(seg.veg_threshold),
                canopy_pixels=int(seg.canopy.sum()), labelled_pixels=int((lab > 0).sum()),
                unlabelled_canopy_pixels=int((seg.canopy & (lab == 0)).sum()),
                canopy_components_with_missing_labels=missing_ids,
                completely_unlabelled_canopy_components=[k for k in missing_ids if not (lab[components == k] > 0).any()],
                labelled_background_pixels=int(((lab > 0) & ~seg.canopy).sum()),
                canopy_fraction=float(seg.canopy.mean()), label_count=len(ids(lab)),
                phi_range=[float(phi.min()), float(phi.max())], g_range=[float(g.min()), float(g.max())])


def compact_metrics(raster, family):
    """Independent full pair audit, exact intersection test including boundary touches."""
    original, used = raster.labels, family.labels
    geoms = family.geoms
    keys = sorted(geoms)
    x0, x1, y0, y1 = family.domain
    omega = shapely.box(x0, y0, x1, y1)
    pairs, gaps = [], []
    for i, k in enumerate(keys):
        for other in keys[i + 1:]:
            a, b = geoms[k], geoms[other]
            gaps.append(float(a.distance(b)))
            if a.intersects(b):
                pairs.append(dict(ids=[k, other], intersection_area_m2=float(a.intersection(b).area)))
    rows = []
    # Isolated original masks avoid separation: same contour method, original footprint.
    for k in keys:
        binary = (original == k).astype(np.int32)
        before_family = find_canopy_regions(raster, labels=binary, min_pixels=4, check_pairs=False)
        before = before_family.geoms[1]
        geom = geoms[k]
        polys = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
        rr, cc = np.nonzero(used == k)
        xy = raster.pixel_to_world(rr, cc)
        covered = int(shapely.contains_xy(geom, xy[:, 0], xy[:, 1]).sum())
        before_px, after_px = int((original == k).sum()), len(rr)
        rows.append(dict(region_id=k, pixels_before=before_px, pixels_after=after_px,
                         separation_pixels_removed=before_px-after_px,
                         separation_pixel_area_loss_m2=(before_px-after_px)*raster.pixel_area,
                         polygon_area_before_m2=float(before.area), polygon_area_after_m2=float(geom.area),
                         polygon_area_loss_m2=float(before.area-geom.area),
                         contour_minus_retained_pixel_area_m2=float(geom.area-after_px*raster.pixel_area),
                         components=len(polys), holes=sum(len(p.interiors) for p in polys),
                         pixel_centres_covered=covered,
                         hausdorff_change_m=float(before.hausdorff_distance(geom)),
                         rings_closed=all(r.is_ring and np.array_equal(r.coords[0], r.coords[-1])
                                          for p in polys for r in [p.exterior, *p.interiors])))
    checks = dict(K_at_least_3=family.K >= 3,
                  all_nonempty=bool(geoms) and all(not g.is_empty and g.area > 0 for g in geoms.values()),
                  all_valid=all(g.is_valid for g in geoms.values()),
                  all_polygonal=all(g.geom_type in ("Polygon", "MultiPolygon") for g in geoms.values()),
                  all_rings_closed=all(r["rings_closed"] for r in rows),
                  pairwise_disjoint=len(pairs) == 0,
                  original_ids_preserved=keys == ids(original) == ids(used),
                  within_omega=all(omega.buffer(DOMAIN_TOL_M).covers(g) for g in geoms.values()),
                  all_retained_centres_covered=all(r["pixels_after"] == r["pixel_centres_covered"] for r in rows))
    return dict(status="PASS" if all(checks.values()) else "FAIL", checks=checks, K=family.K,
                original_ids=ids(original), exported_ids=keys, discarded_ids=sorted(set(ids(original))-set(keys)),
                pair_count=len(gaps), intersecting_pairs=pairs, min_pair_gap_m=min(gaps) if gaps else None,
                domain_tolerance_m=DOMAIN_TOL_M, intersection_test="exact Shapely intersects; boundary contact fails",
                n_regions_with_holes=sum(r["holes"] > 0 for r in rows),
                total_holes=sum(r["holes"] for r in rows),
                n_multi_component=sum(r["components"] > 1 for r in rows),
                total_components=sum(r["components"] for r in rows),
                separation_pixels_removed=sum(r["separation_pixels_removed"] for r in rows),
                separation_pixel_area_loss_m2=sum(r["separation_pixel_area_loss_m2"] for r in rows),
                polygon_area_before_m2=sum(r["polygon_area_before_m2"] for r in rows),
                polygon_area_after_m2=sum(r["polygon_area_after_m2"] for r in rows),
                polygon_area_loss_m2=sum(r["polygon_area_loss_m2"] for r in rows),
                max_hausdorff_change_m=max((r["hausdorff_change_m"] for r in rows), default=0.),
                production_report=family.report, regions=rows)


def overlay(ax, rgb, labels, family, compact=False):
    hues = np.mod(np.arange(int(labels.max())+1)*0.618033988749895+.10, 1.)
    colors = hsv_to_rgb(np.c_[hues, np.full(len(hues), .8), np.ones(len(hues))])
    tinted = rgb.copy()
    active = labels > 0
    tinted[active] = .6*rgb[active]+.4*colors[labels[active]]
    ax.imshow(tinted, interpolation="nearest")
    h = labels.shape[0]
    def pixel(ring):
        xy = np.asarray(ring)
        return np.c_[xy[:, 0]/GSD-.5, h-xy[:, 1]/GSD-.5]
    if compact:
        for geom in family.geoms.values():
            polys = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
            for p in polys:
                for ring, color in [(p.exterior, "white"), *[(r, "#ff75dc") for r in p.interiors]]:
                    xy = pixel(ring.coords)
                    ax.plot(xy[:, 0], xy[:, 1], color=color, lw=.5)
    else:
        for k in ids(labels):
            for rc in measure.find_contours(np.pad((labels == k).astype(np.uint8), 1), .5):
                ax.plot(rc[:, 1]-1, rc[:, 0]-1, color="white", lw=.5)
    for k, geom in family.geoms.items():
        p = geom.representative_point()
        x, y = pixel([[p.x, p.y]])[0]
        t = ax.text(x, y, str(k), fontsize=5, ha="center", va="center", color="white")
        t.set_path_effects([pe.withStroke(linewidth=1.4, foreground="black")])
    ax.set_xlim(-.5, rgb.shape[1]-.5)
    ax.set_ylim(h-.5, -.5)
    ax.axis("off")


def render_comparison(path, rgb, outputs, compact):
    fig, axes = plt.subplots(1, 3, figsize=(16, 7), constrained_layout=True)
    axes[0].imshow(rgb)
    axes[0].set_title("Original RGB | no resizing")
    axes[0].axis("off")
    for ax, (mode, seg, family) in zip(axes[1:], outputs):
        overlay(ax, rgb, family.labels if compact else seg.raster.labels, family, compact)
        ax.set_title(f"Lab/Otsu {mode} | K={family.K}")
    fig.suptitle("Compact sets C_k after separation | holes pink; original IDs" if compact
                 else "Instance segmentation before separation | white boundaries; original IDs")
    fig.savefig(path, dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="New directory inside algorithm_1/testing/phase_03_compact_sets/runs/trials")
    args = parser.parse_args()
    now = datetime.now(SAIGON)
    run = args.out.resolve() if args.out else RUNS/("run_"+now.strftime("%Y%m%d_%H%M%S_%f"))
    if not run.resolve().is_relative_to(RUNS.resolve()):
        parser.error("--out must be inside algorithm_1/testing/phase_03_compact_sets/runs/trials")
    run.mkdir(parents=True, exist_ok=False)
    def note(message):
        print(message, flush=True)
        with (run/"run_log.txt").open("a", encoding="utf-8") as f:
            f.write(message+"\n")
    start = time.perf_counter()
    command = subprocess.list2cmdline([sys.executable, "-B", *sys.argv])
    note("COMMAND: "+command)
    source = ROOT.parent/"Feature4_leaf_tree_non_GPS-2026100615h.pdf"
    evidence = dict(started_at=now.isoformat(), command=command, python=sys.version,
                    executable=sys.executable, platform=platform.platform(),
                    git_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                    runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    manuscript_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    versions={m:importlib.metadata.version(m) for m in
                              ["numpy", "scipy", "scikit-image", "shapely", "Pillow", "matplotlib", "pytest"]})
    write_json(run/"execution.json", evidence)
    rgb, metadata = input_metadata()
    write_json(run/"input_metadata.json", metadata)
    note("PHASE 01 PASS: "+json.dumps(metadata))
    sm, cm, outputs = {}, {}, []
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        for mode in ("crowns", "components"):
            params = SegmentationParams(veg_feature="lab", region_mode=mode)
            seg = segment_rgb(rgb, GSD, params)
            family = find_canopy_regions(seg.raster, min_pixels=4, check_pairs=True)
            sm[mode] = segmentation_metrics(seg, params)
            cm[mode] = compact_metrics(seg.raster, family)
            folder = run/mode
            folder.mkdir()
            np.savez_compressed(folder/"fields_and_labels.npz", canopy_mask=seg.canopy,
                                Phi=seg.raster.Phi, g=seg.raster.G, labels=seg.raster.labels,
                                labels_after_separation=family.labels)
            Image.fromarray(seg.canopy.astype(np.uint8)*255).save(folder/"canopy_mask.png")
            for name, value in (("Phi", seg.raster.Phi), ("g", seg.raster.G), ("labels", seg.raster.labels)):
                fig, ax = plt.subplots(figsize=(5, 6))
                im = ax.imshow(value, cmap="tab20" if name == "labels" else "viridis")
                ax.set_title(f"{mode}: {name}")
                fig.colorbar(im, ax=ax)
                fig.savefig(folder/(name+".png"), dpi=120, bbox_inches="tight")
                plt.close(fig)
            fig, ax = plt.subplots(figsize=(7, 8))
            overlay(ax, rgb, seg.raster.labels, family)
            ax.set_title(f"Lab/Otsu {mode}: original instance IDs")
            fig.savefig(folder/"segmentation_overlay.png", dpi=160, bbox_inches="tight")
            plt.close(fig)
            family.to_geojson(str(run/f"C_k_{mode}.geojson"))
            # Round-trip verifies exported IDs, topology and area, without geographic CRS claims.
            features = json.loads((run/f"C_k_{mode}.geojson").read_text())["features"]
            cm[mode]["checks"]["geojson_roundtrip"] = len(features) == family.K and all(
                shapely.geometry.shape(f["geometry"]).equals(family.geoms[f["properties"]["region_id"]])
                for f in features)
            cm[mode]["status"] = "PASS" if all(cm[mode]["checks"].values()) else "FAIL"
            outputs.append((mode, seg, family))
            note(f"{mode}: Phase02={sm[mode]['status']} Phase03={cm[mode]['status']} "
                 f"labels={sm[mode]['label_count']} K={family.K} removed_px={cm[mode]['separation_pixels_removed']}")
        render_comparison(run/"segmentation_comparison.png", rgb, outputs, False)
        render_comparison(run/"compact_sets_comparison.png", rgb, outputs, True)
    write_json(run/"segmentation_metrics.json", sm)
    write_json(run/"compact_sets_metrics.json", cm)
    warning_messages = sorted(set(str(w.message) for w in captured))
    write_json(run/"warnings.json", warning_messages)
    regression_command = [sys.executable, "-B", "experiments/run_tests.py", "tests/test_query_generation.py",
                          "experiments/algorithm_1/testing/code/test_phase_01_03.py"]
    note("REGRESSION COMMAND: "+subprocess.list2cmdline(regression_command))
    existing = set((ROOT/"experiments/regression/runs").glob("run_*"))
    result = subprocess.run(regression_command, cwd=ROOT, capture_output=True, text=True)
    note(result.stdout.strip())
    if result.stderr:
        note(result.stderr.strip())
    new = set((ROOT/"experiments/regression/runs").glob("run_*"))-existing
    regression = dict(exit_code=result.returncode, command=regression_command,
                      runs=[p.relative_to(ROOT).as_posix() for p in sorted(new)])
    for directory in new:
        regression["evidence"] = json.loads((directory/"metrics/execution.json").read_text())
    write_json(run/"regression_results.json", regression)
    readiness = {mode: sm[mode]["status"] == "PASS" and cm[mode]["status"] == "PASS" and result.returncode == 0 for mode in sm}
    ready = metadata["status"] == "PASS" and all(readiness.values())
    evidence.update(elapsed_seconds=time.perf_counter()-start, ready_for_phase_04=ready,
                    mode_ready_for_phase_04=readiness,
                    finished_at=datetime.now(SAIGON).isoformat())
    write_json(run/"execution.json", evidence)
    lines = ["# Algorithm 1 line 1: Phase 01-03 validation", "", f"Run: `{run.relative_to(ROOT).as_posix()}`",
             "", "Mathematical authority: NEW manuscript, Section 2 physical pp. 3-4 and Section 3 p. 8 (Algorithm 1 line 1).",
             "Fields are interpreted as piecewise constant on pixel footprints in bounded closed rectangle Omega; bounded finite arrays imply measurable fields and finite integrals. Finite unions of closed bounded polygons are compact; neither convexity nor connectedness is required.",
             "", f"Input: {metadata['width']} x {metadata['height']} x 3; uint8 {metadata['source_range']} -> float64 {metadata['loaded_range']}; no resizing.",
             f"GSD = 0.10 m/pixel ASSUMED, not measured ground truth; Omega = {metadata['omega_xyxy_m']} m; pixel area = 0.01 m2.",
             metadata["coordinate_convention"], "", "## Commands", "", f"`{command}`", "",
             f"`{subprocess.list2cmdline(regression_command)}`", "", "## Actual measurements", "",
             "| Mode | Labels / K | Canopy pixels | Phi range | g range | Removed pixels / m2 | Polygon area before / after m2 | Holes / multi-set regions | Min gap m | Phase02 / 03 |",
             "|---|---:|---:|---|---|---:|---:|---:|---:|---|"]
    for mode in sm:
        s, c = sm[mode], cm[mode]
        lines.append(f"| {mode} | {s['label_count']} / {c['K']} | {s['canopy_pixels']} | {s['phi_range']} | {s['g_range']} | "
                     f"{c['separation_pixels_removed']} / {c['separation_pixel_area_loss_m2']:.4f} | "
                     f"{c['polygon_area_before_m2']:.4f} / {c['polygon_area_after_m2']:.4f} | "
                     f"{c['total_holes']} / {c['n_multi_component']} | {c['min_pair_gap_m']:.6f} | {s['status']} / {c['status']} |")
    lines += ["", "Phase 01: PASS. Every per-mode acceptance check and per-region measurement is saved in the metrics JSON.",
              f"Regression: `{regression.get('evidence', {}).get('regression', {})}`; exit code {result.returncode}; logs/JUnit in `{regression['runs']}`.",
              "", "## Exact formulas and parameters", "",
              "RGB channels normalized to [0,1]. Chromatic r=R/(R+G+B+1e-6), green=G/(R+G+B+1e-6), b=B/(R+G+B+1e-6). ExG=Gaussian_sigma=1px(2*green-r-b); g=clip(ExG,0,1.5)/1.5.",
              "v=Gaussian_sigma=1px(-a*(RGB)); t=Otsu(v), default 256 bins; Phi=1/(1+exp(-(v-t)/2)). Gaussian defaults: reflect boundaries, truncate=4. Canopy initially v>t; opening disk radius 2px; remove 8-connected foreground components <150px; fill 8-connected background components <150px (including small border-connected components).",
              "Watershed: EDT(canopy)*0.10m, Gaussian sigma=2px, h-maxima height=0.10m, peaks labelled with skimage default full connectivity, markers sorted by decreasing peak then centroid, minimum spacing=30px; rounded marker centroids; watershed(-smoothed_distance,markers,mask=canopy) with default 4-connectivity. Components: 8-connected labels of cleaned canopy. All dataclass parameters, including unused water detection settings, are in segmentation_metrics.json.",
              f"Measured Otsu t: {sm['crowns']['otsu_threshold']:.12g} (both modes).",
              "Compact conversion: symmetric deletion of pixels 4-adjacent to a different positive label; min_pixels=4; zero-padded level-0.5 marching squares, remove collinear vertices only (cross tolerance 1e-12); rings combined by even-odd symmetric difference. Production make_valid fallback retained; validity of exported geometry and raw rings tested. GeoJSON coordinates are local Cartesian metres, NOT longitude/latitude.",
              "Separation loss is measured both as removed pixel area and by comparing the same contour extraction on isolated original labels. Contour area can differ from pixel footprint area; those differences are reported per ID. No universal one-pixel Hausdorff guarantee is assumed.",
              "", "## Differences, warnings and limitations", "",
              "Section 4.2 uses a different 2048x1536 photo, ten manually selected closed disks, raw E=2G-R-B, Phi=clip((E-5)/87,0,1), and g=(0.299R+0.587G+0.114B)/255, with pixel area 1. This experiment reuses automatic polygon segmentation and Lab/ExG fields; it validates Algorithm 1 line-1 assumptions, not reproduction of Section 4.2 or complete Algorithm 1 compliance.",
              f"Historical counts: crowns 106 vs observed {cm['crowns']['K']}; components 39 vs observed {cm['components']['K']}. Counts are comparisons, not acceptance thresholds.",
              "No independent segmentation labels, GSD calibration, georeference, or flight accuracy ground truth. IDs identify regions within each mode; they are not cross-mode correspondences. Topology fixtures exercise holes, disconnected sets, border closure and diagonal adjacency independently of their presence in this image.",
              f"Unlabelled canopy pixels: crowns={sm['crowns']['unlabelled_canopy_pixels']}; components={sm['components']['unlabelled_canopy_pixels']}. Any missing coverage fails Phase 02; the explicit strict xfail test records the known crown acceptance defect and does not change phase status.",
              f"Captured execution warnings: {warning_messages or 'none'}. First development launch failed before output creation because Windows lacks tzdata; experiment-only timestamp uses fixed UTC+07:00. No production fixes applied. Later-phase tests were excluded to keep this run limited to Phase 01-03; no GVD, candidates, descriptors, matching or localization computed.",
              "", "## Outputs and handoff", "",
              "`segmentation_comparison.png`, `compact_sets_comparison.png`; each mode folder contains binary mask PNG, Phi/g/labels figures, RGB instance overlay and lossless fields_and_labels.npz. `C_k_crowns.geojson` and `C_k_components.geojson` retain original IDs and holes/components.",
              f"Ready for Phase 04 input handoff: {readiness}; both modes accepted: {'YES' if ready else 'NO'} (line-1 contract only; no GVD execution or downstream acceptance claimed).",
              "Runs are ignored generated artifacts, preserved locally. Versioned script/tests/docs reproduce them; no forced staging of outputs."]
    (run/"summary.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    note("READY_FOR_PHASE_04="+str(ready))
    note("OUTPUT_RUN="+str(run))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
