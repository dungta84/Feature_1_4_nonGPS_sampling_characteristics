"""The reference-point pipeline in its required order, on the Can Gio image:

    STEP 1  closed canopy regions C_1..C_K        (segmentation -> validated sets)
    STEP 2  generalized Voronoi diagram of {C_k}  (CGAL: cells V_k, edges, vertices)
    STEP 3  order-3 vertices -> stability filter (Cor. 9.9) -> SABD -> ranking

Two delineations of C_k are compared (SegmentationParams.region_mode):
    "crowns"     : one C_k per crown (marker-controlled watershed),
    "components" : one C_k per connected canopy patch (no splitting).

Outputs (experiments/algorithm_1/testing/phase_08_localization/results/trials/output_steps/): step reports (JSON), C_k and V_k as GeoJSON,
figure_steps.png.
"""
from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime

import numpy as np
import shapely
from shapely.geometry import mapping

import gvd_uav
from gvd_uav import FilterConfig, SABDConfig
from gvd_uav.canopy_regions import find_canopy_regions
from gvd_uav.image_io import SegmentationParams, load_rgb, segment_rgb
from gvd_uav.region_voronoi import generalized_voronoi_of_regions
from gvd_uav.uav_localization import extract_candidates

ROOT = Path(__file__).resolve().parents[4]
EXPERIMENT = ROOT / "experiments/algorithm_1/testing/phase_08_localization"
RUN_ID = datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
HERE = ROOT / "examples"
OUT = EXPERIMENT / "runs/trials/pipeline_steps" / RUN_ID
IMAGE = HERE / "rung-ngap-man-can-gio-viviu-14.jpg"
GSD = 0.10


def independent_check(C, D, n=3000, seed=0):
    """Nearest region by direct distance vs. the CGAL cell containing the point."""
    rng = np.random.default_rng(seed)
    x0, x1, y0, y1 = C.domain
    bad = checked = 0
    G = list(C.geoms.items())
    for p in np.c_[rng.uniform(x0, x1, n), rng.uniform(y0, y1, n)]:
        P = shapely.Point(p)
        d = sorted((g.distance(P), k) for k, g in G)
        if d[1][0] - d[0][0] < 0.01:
            continue
        checked += 1
        bad += not D.cells[d[0][1]].buffer(1e-6).contains(P)
    return {"points_checked": checked, "misassigned": bad}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rgb = load_rgb(str(IMAGE))
    cfg, fcfg = SABDConfig(R=6.0, n_r=4, n_theta=16), FilterConfig(use_interface=False, top_L=10 ** 6)
    results, panels = {}, []
    for mode in ("crowns", "components"):
        seg = segment_rgb(rgb, GSD, SegmentationParams(region_mode=mode))
        # ---------------- STEP 1
        C = find_canopy_regions(seg.raster)
        # ---------------- STEP 2
        D = generalized_voronoi_of_regions(C)
        chk = independent_check(C, D)
        # ---------------- STEP 3 (uses the same C_k)
        cands, st = extract_candidates(seg.raster, cfg, fcfg, regions=C.regions)
        results[mode] = {"step1_regions": C.report, "step2_voronoi": {**D.report, **chk},
                         "step3_candidates": {k: v for k, v in st.items()
                                              if isinstance(v, (int, float))}}
        C.to_geojson(str(OUT / f"C_k_{mode}.geojson"))
        with open(OUT / f"V_k_{mode}.geojson", "w") as f:
            json.dump({"type": "FeatureCollection", "features": [
                {"type": "Feature", "properties": {"region_id": k, "area_m2": g.area},
                 "geometry": mapping(g)} for k, g in D.cells.items()]}, f)
        panels.append((mode, seg, C, D, cands))
        print(f"\n=== region_mode = {mode} ===")
        print("STEP 1  C_k :", {k: C.report[k] for k in ("K", "all_valid", "pairwise_disjoint",
                                                          "area_median_m2", "canopy_fraction")})
        print("STEP 2  Vor :", {k: D.report[k] for k in ("n_cells", "n_edges", "n_order3_vertices",
                                                          "area_balance_rel_err",
                                                          "C_k_in_V_k_min_fraction",
                                                          "vertex_on_3_cell_boundaries_max_dist_m",
                                                          "n_exact_recomputed_vertices",
                                                          "n_exact_recomputed_edge_endpoints")},
              "| independent check:", chk)
        print("STEP 3  x*  :", {k: st[k] for k in ("num_order3_vertices", "num_stable",
                                                   "num_stable_in_domain")})
    with open(OUT / "steps_report.json", "w") as f:
        json.dump({"cgal_version": gvd_uav.CGAL_VERSION, "gsd_m": GSD, "results": results}, f,
                  indent=2, default=float)
    figure(rgb, panels)
    print(f"\nOutputs in {OUT}")


def figure(rgb, panels):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import hsv_to_rgb
    H, W = rgb.shape[:2]
    ext = (0, W * GSD, 0, H * GSD)
    fig, ax = plt.subplots(2, 3, figsize=(18, 16))
    for r, (mode, seg, C, D, cands) in enumerate(panels):
        rng = np.random.default_rng(3)
        col = {k: hsv_to_rgb([rng.uniform(), 0.55, 0.95]) for k in C.geoms}
        # STEP 1
        a = ax[r, 0]
        a.imshow(rgb, extent=ext, alpha=0.35)
        for k, g in C.geoms.items():
            for poly in getattr(g, "geoms", [g]):
                xs, ys = poly.exterior.xy
                a.fill(xs, ys, color=col[k], alpha=0.85, lw=0)
                a.plot(xs, ys, c="k", lw=0.4)
        a.set_title(f"STEP 1 ({mode}): K = {C.K} closed regions $C_k$")
        # STEP 2
        a = ax[r, 1]
        for k, g in D.cells.items():
            for poly in getattr(g, "geoms", [g]):
                xs, ys = poly.exterior.xy
                a.fill(xs, ys, color=col[k], alpha=0.35, lw=0)
        for pl in D.gvd.edge_polylines():
            a.plot(pl[:, 0], pl[:, 1], c="k", lw=0.6)
        for k, g in C.geoms.items():
            for poly in getattr(g, "geoms", [g]):
                xs, ys = poly.exterior.xy
                a.fill(xs, ys, color=col[k], alpha=0.95, lw=0)
        v = D.gvd.vertices
        a.plot(v[:, 0], v[:, 1], "o", ms=3.5, mfc="red", mec="k", mew=0.3)
        a.set_title(f"STEP 2: Vor$\\{{C_k\\}}$ (CGAL): {D.report['n_cells']} cells $V_k$, "
                    f"{D.report['n_order3_vertices']} order-3 vertices")
        # STEP 3
        a = ax[r, 2]
        a.imshow(rgb, extent=ext)
        for pl in D.gvd.edge_polylines():
            a.plot(pl[:, 0], pl[:, 1], c="w", lw=0.5, alpha=0.8)
        xs = np.array([c.x for c in cands]) if cands else np.zeros((0, 2))
        a.plot(v[:, 0], v[:, 1], "o", ms=3, c="grey")
        if len(xs):
            a.plot(xs[:, 0], xs[:, 1], "o", ms=6, mfc="red", mec="yellow", mew=0.8)
        a.set_title(f"STEP 3: {len(cands)} stable $x^*$ with $B(x^*,R)\\subset\\Omega$")
        for a in ax[r]:
            a.set_xlim(ext[:2]); a.set_ylim(ext[2:]); a.set_aspect("equal")
            a.set_xlabel("x (m)"); a.set_ylabel("y (m)")
    fig.tight_layout()
    fig.savefig(OUT / "figure_steps.png", dpi=100)
    plt.close(fig)


if __name__ == "__main__":
    main()
