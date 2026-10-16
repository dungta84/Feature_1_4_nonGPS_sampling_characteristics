"""Does a test image carry the same Voronoi structure as the reference map?

Lemma (window restriction).  Let W be the footprint of the test image,
C'_k = C_k n W, and x* an order-3 vertex of Vor{C_k} (triple i,j,l, radius
rho*, unique nearest points y_i, y_j, y_l, margin m).  If x* in W and
y_i, y_j, y_l in W -- in particular if the closed disk B(x*, rho*) is in W --
then x* is an order-3 vertex of Vor{C'_k} with the same rho*, the same
y_k (hence the same u_k and kappa), and m' >= m when each C'_k keeps its label.
Proof: C'_k is contained in C_k, so d'_k >= d_k; for k in {i,j,l},
y_k in C'_k gives d'_k <= rho*, hence d'_k = rho*; for the other k,
d'_k >= d_k >= rho* + m.
Converse: a vertex q of Vor{C'_k} with B(q, rho_q) in W whose three nearest
pieces come from three distinct regions C_k is a vertex of Vor{C_k} (the open
disk contains no point of C'_k, hence none of C_k).  Spurious vertices can thus
only appear near the border of W or where W splits one region into pieces.
Rotation and scaling are similarities: Vor{T C_k} = T Vor{C_k}, rho and m
scale with s, kappa is unchanged.

Part A checks the lemma exactly (geometric windows, no image resampling).
Part B measures what survives in real test images: crops of the reference
image that are rotated, resized, perturbed and segmented again.
Outputs: experiments/algorithm_1/testing/phase_08_localization/results/trials/output_consistency/.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from datetime import datetime

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import Polygon, box

from gvd_uav import Region
from gvd_uav.canopy_regions import find_canopy_regions
from gvd_uav.image_io import SegmentationParams, load_rgb, segment_rgb
from gvd_uav.region_voronoi import generalized_voronoi_of_regions
from gvd_uav.voronoi_wrapper import region_voronoi_vertices

ROOT = Path(__file__).resolve().parents[4]
EXPERIMENT = ROOT / "experiments/algorithm_1/testing/phase_08_localization"
RUN_ID = datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
HERE = ROOT / "examples"
OUT = EXPERIMENT / "runs/trials/voronoi_consistency" / RUN_ID
IMAGE = HERE / "rung-ngap-man-can-gio-viviu-14.jpg"
GSD = 0.10
Q_M = 30.0
N_WIN = 12          # test images in part B
N_WIN_A = 40        # geometric windows in part A
VARIANTS = [(0, 1.0), (37, 1.0), (90, 1.0), (143, 1.0), (251, 1.0),
            (0, 0.6), (0, 1.5), (65, 0.75), (310, 1.3)]
SEG = SegmentationParams(veg_feature="hsv", region_mode="components")
SEED = 0


def rot(v, a):
    c, s = np.cos(a), np.sin(a)
    return np.stack([c * v[..., 0] - s * v[..., 1], s * v[..., 0] + c * v[..., 1]], -1)


def pieces(geom):
    return [g for g in getattr(geom, "geoms", [geom]) if g.geom_type == "Polygon" and g.area > 1e-9]


def polygon_rings(p):
    rings = [np.asarray(p.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in p.interiors]
    return rings, [False] + [True] * len(p.interiors)


def window_regions(C, W, c_world, alpha, s, c_query):
    """C'_k = C_k n W, split into connected pieces (new labels, parent kept),
    mapped to the query frame by the similarity q = s Rot(alpha)(x - c) + c_q."""
    regs, parent = [], {}
    lab = 1
    for k, g in C.geoms.items():
        for p in pieces(g.intersection(W)):
            rings, holes = polygon_rings(p)
            q = [s * rot(r - c_world, alpha) + c_query for r in rings]
            regs.append(Region(lab, q, holes))
            parent[lab] = k
            lab += 1
    return regs, parent


def part_a(C, D, rng, H, W):
    """Exact check of the lemma on geometric windows (rotated squares)."""
    ref = D.gvd
    rows = []
    half = Q_M / 2
    for wi in range(N_WIN_A):
        cx = rng.uniform(half * np.sqrt(2), W * GSD - half * np.sqrt(2))
        cy = rng.uniform(half * np.sqrt(2), H * GSD - half * np.sqrt(2))
        c_world = np.array([cx, cy])
        for alpha_deg, s in VARIANTS:
            a = np.deg2rad(alpha_deg)
            # footprint of a query rotated by +alpha: world square rotated by -alpha
            Wq = affinity.rotate(box(cx - half, cy - half, cx + half, cy + half), -alpha_deg,
                                 origin=(cx, cy))
            c_query = np.array([half, half]) * s
            regs, parent = window_regions(C, Wq, c_world, a, s, c_query)
            if len({r.region_id for r in regs}) < 3:
                continue
            q = region_voronoi_vertices(regs, bbox=(0, 2 * half * s, 0, 2 * half * s))
            # query vertices back to the world frame
            qw = rot((q.vertices - c_query) / s, -a) + c_world if len(q) else np.zeros((0, 2))
            # reference vertices covered by the lemma: closed disk B(x*, rho*) inside W
            inside = np.array([Wq.contains(shapely.Point(x).buffer(r * (1 + 1e-9) + 1e-9))
                               for x, r in zip(ref.vertices, ref.rho)])
            idx = np.where(inside)[0]
            found = rho_ok = kappa_ok = margin_ok = 0
            for v in idx:
                if not len(qw):
                    continue
                d = np.linalg.norm(qw - ref.vertices[v], axis=1)
                j = int(np.argmin(d))
                if d[j] < 1e-6:
                    found += 1
                    rho_ok += abs(q.rho[j] / s - ref.rho[v]) < 1e-6
                    kappa_ok += abs(q.kappa[j] - ref.kappa[v]) < 1e-6
                    # lemma: m' >= m with the labels of C_k kept, i.e. the margin is
                    # measured against pieces whose parent is not in the triple
                    trip = {int(parent[int(t)]) for t in q.regions[j]}
                    P = shapely.Point(q.vertices[j])
                    others = [s_reg for s_reg in regs if parent[s_reg.region_id] not in trip]
                    if others:
                        dm = min(shapely.Polygon(r.rings[0], r.rings[1:]).distance(P) for r in others)
                        m_q = dm / s - ref.rho[v]
                    else:
                        m_q = np.inf
                    margin_ok += m_q >= min(ref.margin[v], 1e18) - 1e-6
            # converse: query vertices with B inside W and three distinct parents
            spurious_core = spurious_border = 0
            for j in range(len(q)):
                dmin = np.min(np.linalg.norm(ref.vertices - qw[j], axis=1)) if len(ref) else np.inf
                if dmin < 1e-6:
                    continue
                core = Wq.contains(shapely.Point(qw[j]).buffer(q.rho[j] / s * (1 + 1e-9) + 1e-9))
                par = {parent[int(t)] for t in q.regions[j]}
                if core and len(par) == 3:
                    spurious_core += 1                      # would contradict the converse
                elif core:
                    spurious_border += 0
                    spurious_core += 0
                else:
                    spurious_border += 1
            n_split_core = sum(
                1 for j in range(len(q))
                if np.min(np.linalg.norm(ref.vertices - qw[j], axis=1)) >= 1e-6
                and Wq.contains(shapely.Point(qw[j]).buffer(q.rho[j] / s + 1e-9))
                and len({parent[int(t)] for t in q.regions[j]}) < 3)
            rows.append({"window": wi, "alpha_deg": alpha_deg, "scale": s,
                         "ref_vertices_with_disk_in_W": len(idx), "recovered_exactly": found,
                         "rho_equal": rho_ok, "kappa_equal": kappa_ok, "margin_not_smaller": margin_ok,
                         "query_vertices": int(len(q)), "new_vertices_near_border": spurious_border,
                         "new_vertices_core_from_split_region": n_split_core,
                         "new_vertices_core_three_parents": spurious_core})
    return rows


def parent_split(triple, parent):
    return len({parent[int(t)] for t in triple}) < 3


def part_b(rgb, C, D, rng, H, W, make_query):
    """Real test images: rotated / resized / perturbed crops, segmented again."""
    ref = D.gvd
    q_px = int(round(Q_M / GSD))
    L = int(np.ceil(q_px * np.sqrt(2))) + 4
    rows = []
    for wi in range(N_WIN):
        r0 = int(rng.integers(0, H - L + 1)); c0 = int(rng.integers(0, W - L + 1))
        c_world = np.array([(c0 + L / 2) * GSD, (H - (r0 + L / 2)) * GSD])
        for alpha_deg, s in VARIANTS:
            a = np.deg2rad(alpha_deg)
            qim = make_query(rgb, r0, c0, L, q_px, alpha_deg, s, rng)
            gq = GSD / s
            seg = segment_rgb(qim, gq, SEG)
            Cq = find_canopy_regions(seg.raster, check_pairs=False)
            if Cq.K < 3:
                continue
            q = region_voronoi_vertices(Cq.regions, bbox=seg.raster.extent())
            hq, wq = seg.raster.shape
            c_query = np.array([wq * gq / 2, hq * gq / 2])
            qw = rot(q.vertices - c_query, -a) + c_world if len(q) else np.zeros((0, 2))
            half = Q_M / 2
            Wq = affinity.rotate(box(c_world[0] - half, c_world[1] - half, c_world[0] + half,
                                     c_world[1] + half), -alpha_deg, origin=tuple(c_world))
            for tol in (0.5, 1.0):
                pass
            core = np.array([Wq.contains(shapely.Point(x).buffer(r + 1.0))
                             for x, r in zip(ref.vertices, ref.rho)])   # 1 m safety for segmentation
            idx = np.where(core)[0]
            dists = [float(np.min(np.linalg.norm(qw - ref.vertices[v], axis=1))) if len(qw) else np.inf
                     for v in idx]
            q_core = np.array([Wq.contains(shapely.Point(x).buffer(r + 1.0))
                               for x, r in zip(qw, q.rho)]) if len(q) else np.zeros(0, bool)
            q_match = np.array([float(np.min(np.linalg.norm(ref.vertices - x, axis=1))) < 1.0
                                for x in qw]) if len(q) else np.zeros(0, bool)
            rows.append({"window": wi, "alpha_deg": alpha_deg, "scale": s,
                         "ref_core_vertices": len(idx),
                         "recovered_within_0.5m": int(sum(d <= 0.5 for d in dists)),
                         "recovered_within_1m": int(sum(d <= 1.0 for d in dists)),
                         "median_displacement_m": float(np.median(dists)) if dists else np.nan,
                         "query_vertices": len(q),
                         "query_core_vertices": int(q_core.sum()),
                         "query_core_matched_1m": int((q_core & q_match).sum()),
                         "query_border_vertices": int((~q_core).sum()),
                         "query_border_matched_1m": int((~q_core & q_match).sum())})
    return rows


def main():
    from run_crop_rotate_scale import make_query
    OUT.mkdir(parents=True, exist_ok=True)
    rgb = load_rgb(str(IMAGE))
    H, W = rgb.shape[:2]
    seg = segment_rgb(rgb, GSD, SEG)
    C = find_canopy_regions(seg.raster)
    D = generalized_voronoi_of_regions(C, compute_cells=False)
    print(f"Reference map: K = {C.K} regions (HSV + connected components), "
          f"{len(D.gvd)} order-3 vertices")

    A = part_a(C, D, np.random.default_rng(SEED), H, W)
    tot = {k: sum(r[k] for r in A) for k in A[0] if k not in ("window", "alpha_deg", "scale")}
    print("\n=== Part A: exact windows (lemma check) ===")
    print(json.dumps(tot, indent=1, default=int))
    B = part_b(rgb, C, D, np.random.default_rng(SEED), H, W, make_query)
    totB = {k: sum(r[k] for r in B) for k in B[0]
            if k not in ("window", "alpha_deg", "scale", "median_displacement_m")}
    print("\n=== Part B: rotated / resized / re-segmented test images ===")
    print(json.dumps(totB, indent=1, default=int))
    per = {}
    for r in B:
        key = f"a{r['alpha_deg']}_s{r['scale']}"
        p = per.setdefault(key, {"core": 0, "rec05": 0, "rec1": 0, "qcore": 0, "qcore_m": 0,
                                 "qb": 0, "qb_m": 0})
        p["core"] += r["ref_core_vertices"]; p["rec05"] += r["recovered_within_0.5m"]
        p["rec1"] += r["recovered_within_1m"]; p["qcore"] += r["query_core_vertices"]
        p["qcore_m"] += r["query_core_matched_1m"]; p["qb"] += r["query_border_vertices"]
        p["qb_m"] += r["query_border_matched_1m"]
    print(f"\n{'variant':<12}{'ref core':>9}{'<=0.5m':>8}{'<=1m':>8}{'q core':>8}{'matched':>8}"
          f"{'q border':>9}{'matched':>8}")
    for k, p in per.items():
        print(f"{k:<12}{p['core']:>9}{p['rec05']:>8}{p['rec1']:>8}{p['qcore']:>8}{p['qcore_m']:>8}"
              f"{p['qb']:>9}{p['qb_m']:>8}")
    for name, rows in (("part_a_exact.csv", A), ("part_b_images.csv", B)):
        with open(OUT / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    with open(OUT / "summary.json", "w") as f:
        json.dump({"reference": {"K": C.K, "vertices": len(D.gvd)}, "part_a": tot, "part_b": totB,
                   "part_b_per_variant": per}, f, indent=2, default=int)
    print(f"\nOutputs in {OUT}")


if __name__ == "__main__":
    main()
