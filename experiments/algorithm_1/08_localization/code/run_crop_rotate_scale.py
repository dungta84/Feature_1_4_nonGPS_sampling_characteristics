"""Test case: crop small images from the reference image, create resized and
rotated variants, segment each variant independently, and recognise its
position (and heading) on the reference map.

Protocol (deterministic, seed 0)
--------------------------------
Reference map : the full Can Gio image, GSD 0.10 m/px (assumed), segmented once;
                database = all CGAL Voronoi + canopy-river interface candidates
                x* with their SABD vectors (R = 6 m, N = 4 x 16).
Crops         : N_CROPS squares of 30 m x 30 m at random positions.
Variants      : each crop is rotated by alpha (about its centre, no empty
                corners: a sqrt(2)-larger patch is rotated then centre-cropped),
                resized by factor s (s < 1 = higher altitude), and
                photometrically perturbed (brightness, gamma, blur, noise, JPEG).
Recognition   : independent segmentation (metric parameters; vegetation
                threshold calibrated on the map) -> CGAL candidates -> SABD with
                rotated partition theta_i + alpha, alpha searched on a 5 deg grid
                then refined to 0.5 deg -> nearest map descriptor -> pose.
Modes         : (A) GSD known (from altitude): gsd_q = 0.10 / s.
                (B) GSD unknown: search over 13 GSD hypotheses (extension).
Success       : position error <= 2 m (and heading error <= 10 deg).
Configurations: "paper" (all candidates) and "entropy0.3" (extension: drop x*
                whose l1-normalised SABD has normalised entropy < 0.3, i.e. almost
                all mass in a few cells -- such descriptors fit many headings).
"""
from __future__ import annotations

import csv
import io as _io
import json
import time
from pathlib import Path
from datetime import datetime

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import transform

import gvd_uav
from gvd_uav import FilterConfig, SABDConfig
from gvd_uav.image_io import SegmentationParams, load_rgb, segment_rgb
from gvd_uav.pose import build_map_database, localize_pose, localize_unknown_scale

ROOT = Path(__file__).resolve().parents[4]
EXPERIMENT = ROOT / "experiments/algorithm_1/testing/phase_08_localization"
RUN_ID = datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
HERE = ROOT / "examples"
OUT = EXPERIMENT / "runs/trials/crop_rotate_scale" / RUN_ID
IMAGE = HERE / "rung-ngap-man-can-gio-viviu-14.jpg"
GSD = 0.10
Q_M = 30.0
N_CROPS = 12
VARIANTS = [  # (alpha_deg, scale)
    (0, 1.0), (37, 1.0), (90, 1.0), (143, 1.0), (251, 1.0),
    (0, 0.6), (0, 1.5), (65, 0.75), (310, 1.3),
]
UNKNOWN_SCALE_CROPS = 6          # mode B is run on the scaled variants of the first crops
GSD_HYP = GSD / np.geomspace(0.5, 2.0, 13)
SEED = 0
SEG_BASE = dict(veg_feature="lab", region_mode="crowns")


def perturb(rgb, rng):
    x = np.clip(rgb * rng.uniform(0.85, 1.20), 0, 1) ** rng.uniform(0.9, 1.1)
    x = ndi.gaussian_filter(x, sigma=(0.7, 0.7, 0))
    x = np.clip(x + rng.normal(0, 0.015, x.shape), 0, 1)
    buf = _io.BytesIO()
    Image.fromarray((x * 255).astype(np.uint8)).save(buf, format="JPEG", quality=75)
    return np.asarray(Image.open(buf)).astype(np.float64) / 255.0


def make_query(rgb, r0, c0, L, q, alpha, s, rng):
    patch = rgb[r0:r0 + L, c0:c0 + L]
    rp = ndi.rotate(patch, alpha, axes=(1, 0), reshape=False, order=1, mode="nearest")
    o = (L - q) // 2
    crop = rp[o:o + q, o:o + q]
    if s != 1.0:
        crop = transform.rescale(crop, s, channel_axis=-1, anti_aliasing=True)
    return perturb(np.clip(crop, 0, 1), rng)


def ang_err(a, b):
    return float(abs((a - b + 180) % 360 - 180))


CONFIGS = {
    # paper behaviour: all candidates passing Cor. 9.9 (+ interface, Def. 9.2)
    "paper": FilterConfig(use_interface=True),
    # extension: also drop low-information descriptors (normalised entropy < 0.3)
    "entropy0.3": FilterConfig(use_interface=True, min_descriptor_entropy=0.3),
    # extension: + window-lemma core filter (empty disk + 1 m inside the image)
    "entropy0.3+core1m": FilterConfig(use_interface=True, min_descriptor_entropy=0.3,
                                      core_disk_margin_m=1.0),
}


def main():
    import argparse
    global OUT, SEG_BASE
    ap = argparse.ArgumentParser()
    ap.add_argument("--veg", choices=["lab", "hsv"], default="lab")
    ap.add_argument("--regions", choices=["crowns", "components"], default="crowns")
    ap.add_argument("--configs", default=",".join(CONFIGS))
    args = ap.parse_args()
    SEG_BASE = dict(veg_feature=args.veg, region_mode=args.regions)
    if (args.veg, args.regions) != ("lab", "crowns"):
        OUT = EXPERIMENT / f"runs/trials/crop_rotate_scale_{args.veg}_{args.regions}" / RUN_ID
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"segmentation: veg_feature={args.veg}, region_mode={args.regions}")
    allsum = {}
    for name in args.configs.split(","):
        fcfg = CONFIGS[name]
        print(f"\n################ configuration: {name} ################")
        allsum[name] = run_config(name, fcfg, make_figures=(name == "entropy0.3"),
                                  query_fcfg=fcfg, map_fcfg=FilterConfig(**{**fcfg.__dict__,
                                                                           "core_disk_margin_m": None}))
    print("\n=== Comparison (mode A = known GSD, mode B = unknown GSD) ===")
    keys = ["A_all", "A_rotation_only", "A_scale_changed", "B_unknown_scale"]
    print(f"{'config':<12}" + "".join(f"{k:>26}" for k in keys))
    for name, sm in allsum.items():
        print(f"{name:<12}" + "".join(
            f"{sm[k]['success_rate']*100:>9.1f}% / {sm[k]['MedErr_m']:.2f}m/{sm[k]['P90Err_m']:5.2f}m"
            for k in keys))
    with open(OUT / "summary_crops.json", "w") as f:
        json.dump(allsum, f, indent=2)
    print(f"\nOutputs in {OUT}")


def run_config(name, fcfg, make_figures=False, query_fcfg=None, map_fcfg=None):
    """map_fcfg builds the reference database, query_fcfg filters the query
    candidates (the core filter only makes sense on the cropped query)."""
    query_fcfg = query_fcfg or fcfg
    map_fcfg = map_fcfg or fcfg
    rgb = load_rgb(str(IMAGE))
    H, W = rgb.shape[:2]
    cfg = SABDConfig(R=6.0, n_r=4, n_theta=16)
    t0 = time.perf_counter()
    ref = segment_rgb(rgb, GSD, SegmentationParams(**SEG_BASE))
    db = build_map_database(ref.raster, cfg, map_fcfg)
    print(f"gvd_uav {gvd_uav.__version__} | CGAL {gvd_uav.CGAL_VERSION} | map {W}x{H} px = "
          f"{W*GSD:.1f} x {H*GSD:.1f} m | {int(ref.raster.labels.max())} canopy regions | "
          f"database {len(db)} x* ({sum(e.kind=='voronoi' for e in db)} Voronoi, "
          f"{sum(e.kind=='interface' for e in db)} interface) | {time.perf_counter()-t0:.1f} s")
    sp = SegmentationParams(**SEG_BASE, veg_threshold=(ref.veg_threshold if SEG_BASE["veg_feature"] == "lab"
                                                        else None))   # lab: calibrated on the map
    seg_fn = lambda im, g: segment_rgb(im, g, sp)

    rng = np.random.default_rng(SEED)
    q = int(round(Q_M / GSD))
    L = int(np.ceil(q * np.sqrt(2))) + 4
    crops = [(int(rng.integers(0, H - L + 1)), int(rng.integers(0, W - L + 1))) for _ in range(N_CROPS)]
    rows, samples = [], []
    print(f"\n{'id':>6} {'alpha':>5} {'s':>4} {'mode':>4} {'true (m)':>15} {'est (m)':>15} "
          f"{'e_pos':>6} {'hdg':>6} {'e_hdg':>5} {'D':>6} {'ratio':>5} {'n':>3} {'t(s)':>5}")
    for ci, (r0, c0) in enumerate(crops):
        gt = np.array([(c0 + L / 2) * GSD, (H - (r0 + L / 2)) * GSD])
        for vi, (alpha, s) in enumerate(VARIANTS):
            qim = make_query(rgb, r0, c0, L, q, alpha, s, rng)
            if ci == 0:
                samples.append((alpha, s, qim))
            modes = [("A", None)]
            if s != 1.0 and ci < UNKNOWN_SCALE_CROPS:
                modes.append(("B", GSD_HYP))
            for mode, hyp in modes:
                t1 = time.perf_counter()
                if mode == "A":
                    res = localize_pose(seg_fn(qim, GSD / s).raster, db, cfg, query_fcfg)
                else:
                    res = localize_unknown_scale(qim, hyp, seg_fn, db, cfg, query_fcfg)
                dt = time.perf_counter() - t1
                row = {"crop": ci, "variant": vi, "alpha_deg": alpha, "scale": s, "mode": mode,
                       "gt_x": gt[0], "gt_y": gt[1], "time_s": dt}
                if res is None:
                    row.update(est_x=np.nan, est_y=np.nan, err_pos_m=np.nan, heading_deg=np.nan,
                               err_heading_deg=np.nan, D=np.nan, ratio=np.nan, n_cand=0,
                               ref_kind="", est_scale=np.nan, success=False)
                else:
                    e = float(np.linalg.norm(res.position - gt))
                    eh = ang_err(res.heading_deg, alpha)
                    row.update(est_x=res.position[0], est_y=res.position[1], err_pos_m=e,
                               heading_deg=res.heading_deg, err_heading_deg=eh, D=res.distance,
                               ratio=res.ratio, n_cand=res.n_query_candidates, ref_kind=res.ref_kind,
                               est_scale=GSD / res.gsd, success=bool(e <= 2.0 and eh <= 10.0))
                rows.append(row)
                print(f"{ci:>3}.{vi:<2} {alpha:>5} {s:>4} {mode:>4} ({gt[0]:6.2f},{gt[1]:6.2f}) "
                      f"({row['est_x']:6.2f},{row['est_y']:6.2f}) {row['err_pos_m']:6.2f} "
                      f"{row['heading_deg']:6.1f} {row['err_heading_deg']:5.1f} {row['D']:6.3f} "
                      f"{row['ratio']:5.2f} {row['n_cand']:>3} {dt:5.2f}"
                      + (f"  s^={row['est_scale']:.2f}" if mode == "B" else ""))

    # ------------------------------------------------------------- summary
    def summarise(sel):
        e = np.array([r["err_pos_m"] for r in sel], float)
        h = np.array([r["err_heading_deg"] for r in sel], float)
        ok = np.array([r["success"] for r in sel])
        return {"n": len(sel), "success_rate": float(ok.mean()),
                "MedErr_m": float(np.nanmedian(e)), "P90Err_m": float(np.nanquantile(e, 0.9)),
                "median_heading_err_deg": float(np.nanmedian(h)),
                "median_time_s": float(np.median([r["time_s"] for r in sel]))}
    A = [r for r in rows if r["mode"] == "A"]
    summary = {"A_all": summarise(A)}
    for (alpha, s) in VARIANTS:
        summary[f"A_alpha{alpha}_s{s}"] = summarise([r for r in A if r["alpha_deg"] == alpha and r["scale"] == s])
    summary["A_rotation_only"] = summarise([r for r in A if r["scale"] == 1.0 and r["alpha_deg"] != 0])
    summary["A_scale_changed"] = summarise([r for r in A if r["scale"] != 1.0])
    B = [r for r in rows if r["mode"] == "B"]
    if B:
        summary["B_unknown_scale"] = summarise(B)
        summary["B_unknown_scale"]["median_abs_scale_err"] = float(np.nanmedian(
            [abs(r["est_scale"] - r["scale"]) / r["scale"] for r in B]))
        summary["A_same_queries_as_B"] = summarise(
            [r for r in A if r["crop"] < UNKNOWN_SCALE_CROPS and r["scale"] != 1.0])

    print("\n=== Summary (success = position error <= 2 m and heading error <= 10 deg) ===")
    print(f"{'group':<26} {'n':>4} {'success':>8} {'MedErr':>7} {'P90Err':>7} {'med e_hdg':>9}")
    for k, v in summary.items():
        print(f"{k:<26} {v['n']:>4} {v['success_rate']*100:7.1f}% {v['MedErr_m']:6.2f}m "
              f"{v['P90Err_m']:6.2f}m {v['median_heading_err_deg']:8.1f}°")
    if B:
        print(f"Mode B: median relative scale error {summary['B_unknown_scale']['median_abs_scale_err']*100:.1f}%")

    with open(OUT / f"results_crops_{name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    if make_figures:
        for alpha, s, im in samples:
            Image.fromarray((im * 255).astype(np.uint8)).save(OUT / f"query_crop0_rot{alpha}_s{s}.png")
        figures(rgb, ref, db, crops, L, rows, samples, sp, cfg, fcfg)
    return summary


def figures(rgb, ref, db, crops, L, rows, samples, sp, cfg, fcfg):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from skimage.segmentation import find_boundaries
    from gvd_uav.uav_localization import extract_candidates
    H, W = rgb.shape[:2]
    ext = (0, W * GSD, 0, H * GSD)
    # --- 1. sample queries: variants of crop 0, with their own segmentation + candidates
    n = len(samples)
    fig, ax = plt.subplots(2, n, figsize=(2.6 * n, 5.6))
    for i, (alpha, s, im) in enumerate(samples):
        seg = segment_rgb(im, GSD / s, sp)
        cands, _ = extract_candidates(seg.raster, cfg, fcfg)
        h, w = im.shape[:2]
        e = (0, w * GSD / s, 0, h * GSD / s)
        ax[0, i].imshow(im, extent=e); ax[0, i].set_title(f"rot {alpha}°, s={s}\n{w}x{h} px", fontsize=8)
        ov = np.zeros((h, w, 4)); ov[find_boundaries(seg.raster.labels)] = (1, 0, 0, 1)
        if seg.water is not None:
            ov[seg.water] = (0.1, 0.5, 1, 0.35)
        ax[1, i].imshow(im, extent=e); ax[1, i].imshow(ov, extent=e)
        for c in cands:
            ax[1, i].plot(*c.x, "o", ms=4, mfc="red" if c.kind == "voronoi" else "cyan", mec="k", mew=0.4)
        ax[1, i].set_title(f"{int(seg.raster.labels.max())} regions, {len(cands)} x*", fontsize=8)
        for a in ax[:, i]:
            a.set_xticks([]); a.set_yticks([])
    fig.suptitle("Crop 0: rotated / resized / perturbed queries (top) and their independent "
                 "segmentation + CGAL/interface candidates (bottom)", fontsize=10)
    fig.tight_layout(); fig.savefig(OUT / "figure_query_variants.png", dpi=110); plt.close(fig)
    # --- 2. map: ground truth vs estimated positions + headings (mode A)
    fig, ax = plt.subplots(1, 2, figsize=(13, 8))
    ax[0].imshow(rgb, extent=ext)
    for ci, (r0, c0) in enumerate(crops):
        cx, cy = (c0 + L / 2) * GSD, (H - (r0 + L / 2)) * GSD
        ax[0].add_patch(plt.Rectangle((cx - Q_M / 2, cy - Q_M / 2), Q_M, Q_M, fill=False,
                                      ec="yellow", lw=0.8, alpha=0.8))
        ax[0].text(cx, cy, str(ci), color="yellow", ha="center", va="center", fontsize=9)
    ax[0].set_title("Reference map and the 12 crop footprints (30 m x 30 m)")
    ax[1].imshow(rgb, extent=ext, alpha=0.6)
    for r in rows:
        if r["mode"] != "A" or np.isnan(r["est_x"]):
            continue
        col = "lime" if r["success"] else "red"
        ax[1].plot([r["gt_x"], r["est_x"]], [r["gt_y"], r["est_y"]], "-", c=col, lw=0.8)
        ax[1].plot(r["est_x"], r["est_y"], "o", c=col, ms=4)
        th = np.deg2rad(-r["heading_deg"])
        ax[1].arrow(r["est_x"], r["est_y"], 3 * np.cos(th), 3 * np.sin(th), color=col, width=0.08,
                    head_width=0.8, alpha=0.7)
    gts = np.array([[r["gt_x"], r["gt_y"]] for r in rows])
    ax[1].plot(gts[:, 0], gts[:, 1], "x", c="yellow", ms=8, mew=2, label="true centre")
    ax[1].set_xlim(ext[:2]); ax[1].set_ylim(ext[2:]); ax[1].legend(loc="lower left")
    ax[1].set_title("Mode A: estimates (green = success, red = fail)\narrows = estimated query x-axis (9 variants per crop)")
    for a in ax:
        a.set_xlabel("x (m)"); a.set_ylabel("y (m)")
    fig.tight_layout(); fig.savefig(OUT / "figure_crop_localization.png", dpi=110); plt.close(fig)


if __name__ == "__main__":
    main()
