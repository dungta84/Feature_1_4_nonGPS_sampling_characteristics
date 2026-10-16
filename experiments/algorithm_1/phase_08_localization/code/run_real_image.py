"""Test of the full pipeline on a real aerial image (Can Gio mangrove forest).

Only ONE image is available, without GPS / georeference, so the protocol is a
self-localization study on that image:

  * Reference map  : the image is segmented once (G, Phi, C_k, R); candidates
                     x* (CGAL Voronoi vertices + canopy-river interface) are
                     computed on the whole map and assigned to a 3x3 grid of
                     reference tiles; p_j = tile centre (Sec. 12).
  * UAV queries E0 : paper protocol -- each query covers one reference tile's
                     footprint shifted by <= 2 m (8 perturbed repetitions/tile).
  * UAV queries E1-3: 100 deterministic 30 m x 30 m crops at random positions,
                     photometrically perturbed (brightness, gamma, noise, blur,
                     JPEG), RE-SEGMENTED independently, in their own local
                     frame (origin 0, no position information).
  * Estimator      : p_hat = p_{j*} (paper).  Also reported, as an extension
                     NOT in the paper: x*-refined position
                     p_hat' = x*_ref - Rot(-m dtheta) (x*_q - c_q).

Assumptions: GSD = 0.10 m/px (estimated from the ~8 m boat, ~80 px long);
R = 6 m, N_r x N_theta = 4 x 16.

Usage:  python experiments/algorithm_1/phase_08_localization/code/run_real_image.py [path/to/image.jpg] [--gsd 0.10]
"""
from __future__ import annotations

import argparse
import csv
import io as _io
import json
import time
from pathlib import Path
from datetime import datetime

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

import gvd_uav
from gvd_uav import FilterConfig, ReferenceEntry, SABDConfig
from gvd_uav.image_io import load_rgb, segment_rgb
from gvd_uav.uav_localization import extract_candidates, localize

ROOT = Path(__file__).resolve().parents[4]
EXPERIMENT = ROOT / "experiments/algorithm_1/testing/phase_08_localization"
RUN_ID = datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
HERE = ROOT / "examples"
OUT = EXPERIMENT / "runs/trials/real_image" / RUN_ID
SEED = 0


def perturb_rgb(rgb: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Illumination / camera perturbation of a UAV frame (Remark 8.8)."""
    x = np.clip(rgb * rng.uniform(0.85, 1.20), 0, 1) ** rng.uniform(0.9, 1.1)
    x = ndi.gaussian_filter(x, sigma=(0.7, 0.7, 0))
    x = np.clip(x + rng.normal(0, 0.015, x.shape), 0, 1)
    buf = _io.BytesIO()
    Image.fromarray((x * 255).astype(np.uint8)).save(buf, format="JPEG", quality=75)
    return np.asarray(Image.open(buf)).astype(np.float64) / 255.0


def rot(v, ang):
    c, s = np.cos(ang), np.sin(ang)
    return np.array([c * v[0] - s * v[1], s * v[0] + c * v[1]])


def run(image: str, gsd: float, cfg: SABDConfig, fcfg: FilterConfig, n_queries: int = 40,
        tile_grid=(3, 3), q_size_m: float = 30.0, rotate90: bool = False, heading_search=False,
        query_mode: str = "random", reps_per_tile: int = 8, max_shift_m: float = 2.0,
        verbose=False):
    rgb = load_rgb(image)
    H, W = rgb.shape[:2]
    Wm, Hm = W * gsd, H * gsd
    # ---------------------------------------------------------------- reference map
    ref = segment_rgb(rgb, gsd)
    ref.raster.water = ref.water
    fcfg_ref = FilterConfig(**{**fcfg.__dict__, "top_L": 10 ** 6})   # keep all for the map
    cands, st = extract_candidates(ref.raster, cfg, fcfg_ref)
    nx, ny = tile_grid
    tw, th = Wm / nx, Hm / ny
    db = []
    for c in cands:
        i = min(int(c.x[0] // tw), nx - 1); j = min(int(c.x[1] // th), ny - 1)
        p = np.array([(i + 0.5) * tw, (j + 0.5) * th])
        db.append(ReferenceEntry(f"T{j}{i}", p, c.x, c.W_hat, c.kind))
    # ---------------------------------------------------------------- queries
    rng = np.random.default_rng(SEED)
    qn = int(round(q_size_m / gsd))
    windows = []                                   # (r0, c0, h, w) in pixels
    if query_mode == "tiles":
        # paper protocol: query footprint = reference tile, shifted by <= max_shift_m
        tpw, tph = int(W // nx), int(H // ny)
        sp = int(round(max_shift_m / gsd))
        for j in range(ny):
            for i in range(nx):
                for _ in range(reps_per_tile):
                    dr, dc = rng.integers(-sp, sp + 1, 2)
                    r0 = int(np.clip((ny - 1 - j) * tph + dr, 0, H - tph))
                    c0 = int(np.clip(i * tpw + dc, 0, W - tpw))
                    windows.append((r0, c0, tph, tpw))
    else:
        for _ in range(n_queries):
            windows.append((int(rng.integers(0, H - qn + 1)), int(rng.integers(0, W - qn + 1)), qn, qn))
    rows = []
    for q, (r0, c0, hq, wq) in enumerate(windows):
        crop = rgb[r0:r0 + hq, c0:c0 + wq]
        crop = perturb_rgb(crop, rng)
        if rotate90:
            crop = np.rot90(crop).copy()                       # +90 deg (CCW) heading change
        qs = segment_rgb(crop, gsd)                            # independent re-segmentation
        qs.raster.water = qs.water
        gt = np.array([(c0 + wq / 2) * gsd, Hm - (r0 + hq / 2) * gsd])
        i = min(int(gt[0] // tw), nx - 1); j = min(int(gt[1] // th), ny - 1)
        true_tile = f"T{j}{i}"
        t0 = time.perf_counter()
        try:
            m, qc = localize(qs.raster, db, cfg, fcfg, heading_search=heading_search)
        except RuntimeError:
            rows.append({"query": q, "gt_x": gt[0], "gt_y": gt[1], "true_tile": true_tile,
                         "match": "none", "correct": False, "D_min": np.nan, "err_paper_m": np.nan,
                         "err_xstar_m": np.nan, "heading_deg": np.nan, "n_cand": 0,
                         "ref_kind": "", "time_s": time.perf_counter() - t0})
            continue
        dt = time.perf_counter() - t0
        e_paper = float(np.linalg.norm(m.position - gt))
        ang = m.heading_steps * 2 * np.pi / cfg.n_theta
        hh, ww = qs.raster.shape
        c_q = np.array([ww * gsd / 2, hh * gsd / 2])
        p_ref = m.ref_x_star - rot(m.query_x_star - c_q, -ang)
        e_x = float(np.linalg.norm(p_ref - gt))
        rows.append({"query": q, "gt_x": gt[0], "gt_y": gt[1], "true_tile": true_tile,
                     "match": m.image_id, "correct": m.image_id == true_tile, "D_min": m.distance,
                     "err_paper_m": e_paper, "err_xstar_m": e_x,
                     "heading_deg": float(np.degrees(ang)), "n_cand": len(qc),
                     "ref_kind": m.ref_kind, "time_s": dt})
        if verbose:
            r = rows[-1]
            print(f"{q:3d} gt=({gt[0]:5.1f},{gt[1]:5.1f}) {true_tile}->{m.image_id} "
                  f"D={m.distance:.4f} e_p={e_paper:5.2f} e_x*={e_x:6.2f} "
                  f"hdg={r['heading_deg']:5.1f} {m.ref_kind}")
    ok = [r for r in rows if r["match"] != "none"]
    ex = np.array([r["err_xstar_m"] for r in ok])
    summary = {
        "tile_accuracy": float(np.mean([r["correct"] for r in rows])),
        "MedErr_paper_m": float(np.nanmedian([r["err_paper_m"] for r in rows])),
        "P90Err_paper_m": float(np.nanquantile([r["err_paper_m"] for r in rows], 0.9)),
        "MedErr_xstar_m": float(np.median(ex)) if len(ex) else np.nan,
        "P90Err_xstar_m": float(np.quantile(ex, 0.9)) if len(ex) else np.nan,
        "recall_xstar_2m": float(np.mean(ex <= 2.0)) if len(ex) else 0.0,
        "no_candidate": len(rows) - len(ok),
        "median_time_s": float(np.median([r["time_s"] for r in rows])),
        "db_size": len(db), "db_voronoi": sum(e.kind == "voronoi" for e in db),
        "db_interface": sum(e.kind == "interface" for e in db),
    }
    return summary, rows, ref, st, cands


def figure(ref, st, cands, cfg, gsd, rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle
    from skimage.segmentation import find_boundaries
    H, W = ref.rgb.shape[:2]
    ext = (0, W * gsd, 0, H * gsd)
    fig, ax = plt.subplots(1, 3, figsize=(18, 8))
    ax[0].imshow(ref.rgb, extent=ext)
    b = find_boundaries(ref.raster.labels)
    ov = np.zeros((H, W, 4)); ov[b] = (1, 0.1, 0.1, 1)
    if ref.water is not None:
        ov[ref.water & ~b] = (0.1, 0.5, 1.0, 0.35)
    ax[0].imshow(ov, extent=ext)
    ax[0].set_title(f"Segmentation: {int(ref.raster.labels.max())} canopy regions C_k (red), river R (blue)")
    ax[1].imshow(ref.rgb, extent=ext, alpha=0.55)
    for s in st["gvd"].bisectors:          # edges of Vor{C_k} (exact, sampled)
        ax[1].plot([s[0], s[2]], [s[1], s[3]], c="tab:blue", lw=0.5)
    vor = np.array([c.x for c in cands if c.kind == "voronoi"])
    itf = np.array([c.x for c in cands if c.kind == "interface"])
    gv = st["gvd"].vertices
    ax[1].scatter(gv[:, 0], gv[:, 1], s=10, c="grey", label="all order-3 vertices")
    if len(vor):
        ax[1].scatter(vor[:, 0], vor[:, 1], s=36, c="red", label=f"X*_Vor retained ({len(vor)})")
    if len(itf):
        ax[1].scatter(itf[:, 0], itf[:, 1], s=36, c="cyan", edgecolors="k", lw=0.4,
                      label=f"X*_CR interface ({len(itf)})")
    for k in range(1, 3):
        ax[1].axvline(k * W * gsd / 3, c="w", lw=1, ls="--"); ax[1].axhline(k * H * gsd / 3, c="w", lw=1, ls="--")
    ax[1].set_xlim(ext[:2]); ax[1].set_ylim(ext[2:]); ax[1].legend(loc="lower left", fontsize=8)
    ax[1].set_title("CGAL generalized canopy-region Voronoi + candidates (3x3 reference tiles)")
    ax[2].imshow(ref.rgb, extent=ext, alpha=0.55)
    for r in rows:
        if r["match"] == "none":
            continue
        col = "lime" if r["err_xstar_m"] <= 2.0 else "red"
        ax[2].plot(r["gt_x"], r["gt_y"], "o", c=col, ms=5)
    ax[2].set_title("E2 query centres: green = x*-refined error <= 2 m, red = > 2 m")
    ax[2].set_xlim(ext[:2]); ax[2].set_ylim(ext[2:])
    for a in ax:
        a.set_xlabel("x (m)"); a.set_ylabel("y (m)")
    fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image", nargs="?", default=str(HERE / "rung-ngap-man-can-gio-viviu-14.jpg"))
    ap.add_argument("--gsd", type=float, default=0.10)
    ap.add_argument("--queries", type=int, default=100)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    cfg = SABDConfig(R=6.0, n_r=4, n_theta=16)
    print(f"gvd_uav {gvd_uav.__version__}, CGAL {gvd_uav.CGAL_VERSION}; image {Path(args.image).name}, "
          f"GSD {args.gsd} m/px (assumed); R={cfg.R} m, N={cfg.n_r}x{cfg.n_theta}")
    experiments = {
        "E0_paper_protocol_tiles":    dict(fcfg=FilterConfig(use_interface=False), query_mode="tiles"),
        "E0b_tiles_plus_interface":   dict(fcfg=FilterConfig(use_interface=True), query_mode="tiles"),
        "E1_voronoi_only":            dict(fcfg=FilterConfig(use_interface=False)),
        "E2_voronoi_plus_interface":  dict(fcfg=FilterConfig(use_interface=True)),
        "E3_rot90_heading_search":    dict(fcfg=FilterConfig(use_interface=False), rotate90=True,
                                           heading_search=True),
    }
    results = {}
    for name, kw in experiments.items():
        t0 = time.perf_counter()
        summ, rows, ref, st, cands = run(args.image, args.gsd, cfg, n_queries=args.queries, **kw)
        summ["wall_s"] = time.perf_counter() - t0
        results[name] = {"summary": summ}
        with open(OUT / f"{name}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        if name == "E2_voronoi_plus_interface":
            results["map_stats"] = {k: v for k, v in st.items() if isinstance(v, (int, float))}
            figure(ref, st, cands, cfg, args.gsd, rows, OUT / "figure_real_image.png")
        print(f"\n[{name}] db={summ['db_size']} (Vor {summ['db_voronoi']}, CR {summ['db_interface']})")
        print(f"  tile accuracy {summ['tile_accuracy']*100:.1f}%  | paper p_hat=p_j*: "
              f"MedErr {summ['MedErr_paper_m']:.2f} m, P90 {summ['P90Err_paper_m']:.2f} m")
        print(f"  x*-refined (extension): MedErr {summ['MedErr_xstar_m']:.2f} m, "
              f"P90 {summ['P90Err_xstar_m']:.2f} m, recall@2m {summ['recall_xstar_2m']*100:.1f}%"
              f"  | no-candidate {summ['no_candidate']} | {summ['median_time_s']*1e3:.0f} ms/query")
    print("\nReference map:", results["map_stats"])
    with open(OUT / "results_real.json", "w") as f:
        json.dump(results, f, indent=2, default=float)
    print(f"Outputs in {OUT}")


if __name__ == "__main__":
    main()
