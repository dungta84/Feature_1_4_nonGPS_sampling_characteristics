"""End-to-end example: CGAL generalized canopy-region Voronoi -> SABD -> matching.

Part A reproduces the worked example of Sec. 11.4 of the SABD paper.
Part B runs the full pipeline (Sec. 12) on a deterministic synthetic forest:
16 georeferenced 30 m x 30 m reference tiles and 16 perturbed UAV queries.

Outputs (experiments/algorithm_1/testing/phase_08_localization/results/trials/output/): results.json, candidates_T11.csv,
localization.csv, figure_pipeline.png (if matplotlib is installed).
"""
from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from datetime import datetime

import numpy as np

import gvd_uav
from gvd_uav import FilterConfig, ReferenceEntry, SABDConfig, synthetic as S
from gvd_uav.uav_localization import (build_reference_database, extract_candidates, localize,
                                      match_descriptors, normalize)

ROOT = Path(__file__).resolve().parents[4]
EXPERIMENT = ROOT / "experiments/algorithm_1/testing/phase_08_localization"
RUN_ID = datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
OUT = EXPERIMENT / "runs/trials/synthetic_localization" / RUN_ID
SEED = 0


def part_a() -> dict:
    """Sec. 11.4: R = 5 m, four quadrant sectors, one ring, g = 0.8."""
    c = np.array([1.0, 0.8, 0.4, 0.6])
    W = 0.8 * (np.pi / 2) * 12.5 * c                  # = 5*pi*c_i
    W_hat = normalize(W)
    db = [ReferenceEntry("p1", np.array([100.0, 200.0]), np.zeros(2), W_hat),
          ReferenceEntry("p2", np.array([140.0, 200.0]), np.zeros(2), np.array([.25, .25, .30, .20]))]
    q = np.array([0.350, 0.290, 0.150, 0.210])
    m = match_descriptors([q], db)
    D = {e.image_id: float(np.linalg.norm(q - e.W_hat)) for e in db}
    print("=== Part A: worked example of Sec. 11.4 ===")
    print(f"W      = {np.round(W, 3)}")
    print(f"W_hat  = {np.round(W_hat, 6)}")
    print(f"D1     = {D['p1']:.5f}   D2 = {D['p2']:.5f}")
    print(f"p_hat  = ({m.position[0]:.1f}, {m.position[1]:.1f}) m\n")
    return {"W": W.tolist(), "W_hat": W_hat.tolist(), "D": D, "p_hat": m.position.tolist()}


def part_b() -> dict:
    cfg, fcfg = SABDConfig(R=5.0, n_r=4, n_theta=16), FilterConfig()
    world, tile = 120.0, 30.0
    t0 = time.perf_counter()
    scene = S.make_forest(size_m=world, gsd=0.25, seed=SEED)
    tiles = S.tile_grid(world, tile)
    refs = [(tid, S.crop(scene, x, y, tile), (x + tile / 2, y + tile / 2)) for tid, x, y in tiles]
    db = build_reference_database(refs, cfg, fcfg)
    t_db = time.perf_counter() - t0

    print("=== Part B: synthetic forest, CGAL", gvd_uav.CGAL_VERSION, "===")
    print(f"world {world:.0f} m x {world:.0f} m, GSD 0.25 m, {int(scene.labels.max())} crowns, "
          f"{len(tiles)} reference tiles, {len(db)} database descriptors "
          f"(N = {cfg.n_r}x{cfg.n_theta} = {cfg.N}), built in {t_db:.2f} s")

    # detailed candidate report for one reference tile
    tid_demo, xd, yd = tiles[5]
    cands, st = extract_candidates(S.crop(scene, xd, yd, tile), cfg, fcfg)
    print(f"\nTile {tid_demo}: {st['num_regions']} regions, {st['num_sites']} CGAL segment sites, "
          f"{st['num_sdg_faces']} SDG faces -> {st['num_order3_vertices']} order-3 vertices -> "
          f"{st['num_stable']} pass (kappa>{fcfg.tau_kappa}, m>{fcfg.tau_m} m) -> "
          f"{st['num_stable_in_domain']} with B(x*,R) in image -> top {st['num_retained']}")
    print(f"{'rank':>4} {'x* (m)':>18} {'regions':>16} {'rho*':>6} {'kappa':>6} {'m':>6} {'U':>7}")
    for r, c in enumerate(cands, 1):
        print(f"{r:>4} ({c.x[0]:7.2f},{c.x[1]:7.2f}) {str(c.regions):>16} {c.rho:6.2f} "
              f"{c.kappa:6.3f} {c.margin:6.2f} {c.U:7.4f}")

    # queries
    rng = np.random.default_rng(SEED)
    rows, errs = [], []
    print(f"\n{'query':>5} {'true pos (m)':>16} {'match':>6} {'D_min':>7} {'2nd (D)':>15} "
          f"{'p_hat (m)':>14} {'err(m)':>6}")
    for n, (tid, x, y) in enumerate(tiles):
        off = rng.integers(-8, 9, 2) * 0.25                  # UAV offset of up to 2 m
        xq, yq = float(np.clip(x + off[0], 0, world - tile)), float(np.clip(y + off[1], 0, world - tile))
        q = S.perturb_query(S.crop(scene, xq, yq, tile), seed=SEED + n)
        t1 = time.perf_counter()
        m, qc = localize(q, db, cfg, fcfg)
        dt = time.perf_counter() - t1
        gt = np.array([xq + tile / 2, yq + tile / 2])
        e = float(np.linalg.norm(m.position - gt)); errs.append(e)
        second = m.ranking[1]
        print(f"{tid:>5} ({gt[0]:6.2f},{gt[1]:6.2f}) {m.image_id:>6} {m.distance:7.4f} "
              f"{second[0]:>6} ({second[1]:.4f}) ({m.position[0]:5.1f},{m.position[1]:5.1f}) {e:6.2f}")
        rows.append({"query": tid, "gt_x": gt[0], "gt_y": gt[1], "match": m.image_id,
                     "correct": m.image_id == tid, "D_min": m.distance, "second": second[0],
                     "D_second": second[1], "p_hat_x": m.position[0], "p_hat_y": m.position[1],
                     "error_m": e, "n_query_candidates": len(qc), "time_s": dt})
    acc = np.mean([r["correct"] for r in rows])
    med, p90 = float(np.median(errs)), float(np.quantile(errs, 0.9))
    print(f"\nTile-level accuracy {acc*100:.1f}%  |  MedErr {med:.2f} m  |  P90Err {p90:.2f} m "
          f"(error = UAV offset from tile centre, since p_hat = p_j*)")

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "localization.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    with open(OUT / f"candidates_{tid_demo}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rank", "x", "y", "i", "j", "l", "rho", "kappa", "margin", "U"] +
                   [f"W_hat_{i}" for i in range(cfg.N)])
        for r, c in enumerate(cands, 1):
            w.writerow([r, c.x[0], c.x[1], *c.regions, c.rho, c.kappa, c.margin, c.U, *c.W_hat])
    _figure(scene, S.crop(scene, xd, yd, tile), st, cands, cfg)
    return {"accuracy": acc, "MedErr": med, "P90Err": p90, "db_size": len(db), "queries": rows,
            "demo_tile": tid_demo,
            "demo_stats": {k: v for k, v in st.items() if k not in ("gvd", "regions")}}


def _figure(scene, img, st, cands, cfg) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Circle
    except ImportError:
        print("(matplotlib not installed: figure skipped)")
        return
    x0, x1, y0, y1 = img.extent()
    fig, ax = plt.subplots(1, 3, figsize=(16, 5.6))
    ax[0].imshow(img.G * img.Phi, cmap="Greens", extent=(x0, x1, y0, y1))
    ax[0].set_title("G ⊙ Φ with CGAL region boundaries")
    for reg in st["regions"]:
        for ring in reg.rings:
            rr = np.vstack([ring, ring[:1]]); ax[0].plot(rr[:, 0], rr[:, 1], lw=0.6, c="k")
    ax[1].imshow(img.Phi, cmap="Greys", extent=(x0, x1, y0, y1), alpha=0.5)
    for b in st["gvd"].bisectors:
        ax[1].plot([b[0], b[2]], [b[1], b[3]], c="tab:blue", lw=0.5)
    gv = st["gvd"]
    ax[1].scatter(gv.vertices[:, 0], gv.vertices[:, 1], s=14, c="red", label="order-3 vertices")
    xs = np.array([c.x for c in cands])
    ax[1].scatter(xs[:, 0], xs[:, 1], s=60, facecolors="none", edgecolors="gold", lw=1.6,
                  label="retained x*")
    ax[1].set_xlim(x0, x1); ax[1].set_ylim(y0, y1); ax[1].legend(loc="lower right", fontsize=7)
    ax[1].set_title("Generalized canopy-region Voronoi (CGAL SDG)")
    c = cands[0]
    ax[0].add_patch(Circle(c.x, cfg.R, fill=False, ec="gold", lw=1.5))
    ax[2].bar(np.arange(cfg.N), c.W_hat, color="tab:green")
    for k in range(1, cfg.n_r):
        ax[2].axvline(k * cfg.n_theta - 0.5, c="grey", lw=0.6)
    ax[2].set_title(f"Ŵ(x*) at rank-1 candidate ({c.x[0]:.1f}, {c.x[1]:.1f}) m, N={cfg.N}")
    ax[2].set_xlabel("cell index i = k·Nθ + j (ring-major)")
    fig.tight_layout(); fig.savefig(OUT / "figure_pipeline.png", dpi=130); plt.close(fig)


if __name__ == "__main__":
    res = {"part_a": part_a(), "part_b": part_b(), "cgal_version": gvd_uav.CGAL_VERSION}
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "results.json", "w") as f:
        json.dump(res, f, indent=2, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    print(f"\nResults written to {OUT}")
