"""Generate LaTeX tables and number macros from the experiment outputs.

Reads   ../examples/output/        (synthetic forest, Sec. 11.4 check)
        ../examples/output_real/   (Can Gio image, protocols E0-E3)
        ../examples/output_crops/  (crop / rotate / resize test)
Writes  tables/*.tex, macros.tex, and copies the figures to figures/.

Every number quoted in sections/*.tex comes from macros.tex or tables/*.tex,
so re-running the experiments and then this script keeps the text in sync.
Usage:  python make_tex_tables.py
"""
from __future__ import annotations

import csv
import itertools
import json
import shutil
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EX = HERE.parents[1] / "testing/phase_08_localization/results"
TAB = HERE / "tables"
FIG = HERE / "figures"


def rd_csv(p):
    with open(p) as f:
        return list(csv.DictReader(f))


def pct(x, d=1):
    return f"{100 * x:.{d}f}"


def f2(x, d=2):
    return f"{x:.{d}f}"


macros: dict[str, str] = {}


def M(name, value):
    macros[name] = str(value)


def write(name, body):
    (TAB / name).write_text(body)


# =========================================================== synthetic (Part A, B)
def synthetic():
    r = json.load(open(EX / "output" / "results.json"))
    a, b = r["part_a"], r["part_b"]
    M("CGALversion", r["cgal_version"])
    W, Wh = np.array(a["W"]), np.array(a["W_hat"])
    rows = "\n".join(f"$C_{i+1}$ & {W[i]:.3f} & {Wh[i]:.6f} \\\\" for i in range(len(W)))
    write("tab_worked_example.tex", rf"""\begin{{tabular}}{{lrr}}
\toprule
Cell & $W_i$ & $\widehat W_i$ \\
\midrule
{rows}
\midrule
\multicolumn{{3}}{{l}}{{$D_1 = {a['D']['p1']:.5f}$, \quad $D_2 = {a['D']['p2']:.5f}$, \quad $\hat p_q = ({a['p_hat'][0]:.1f}, {a['p_hat'][1]:.1f})$\,m}} \\
\bottomrule
\end{{tabular}}
""")
    q = b["queries"]
    body = "\n".join(
        f"{x['query']} & ({x['gt_x']:.2f}, {x['gt_y']:.2f}) & {x['match']} & {x['D_min']:.4f} & "
        f"{x['second']} ({x['D_second']:.4f}) & {x['error_m']:.2f} \\\\" for x in q)
    write("tab_synthetic_queries.tex", rf"""\begin{{tabular}}{{lcccccr}}
\toprule
Query & True centre (m) & Match & $D_{{\min}}$ & Second (D) & Error (m) \\
\midrule
{body}
\bottomrule
\end{{tabular}}
""".replace("{lcccccr}", "{lccccr}"))
    st = b["demo_stats"]
    M("SynAcc", pct(b["accuracy"]))
    M("SynMedErr", f2(b["MedErr"]))
    M("SynPninety", f2(b["P90Err"]))
    M("SynDB", b["db_size"])
    M("SynNq", len(q))
    M("SynDminMax", f"{max(x['D_min'] for x in q):.4f}")
    M("SynDsecondMin", f"{min(x['D_second'] for x in q):.4f}")
    for k, v in {"Regions": "num_regions", "Sites": "num_sites", "Faces": "num_sdg_faces",
                 "Ordthree": "num_order3_vertices", "Stable": "num_stable",
                 "InDomain": "num_stable_in_domain", "Retained": "num_retained"}.items():
        M("SynT" + k, st[v])
    # candidate table of the demo tile
    c = rd_csv(EX / "output" / f"candidates_{b['demo_tile']}.csv")
    M("SynDemoTile", b["demo_tile"])
    body = "\n".join(
        f"{x['rank']} & ({float(x['x']):.2f}, {float(x['y']):.2f}) & ({x['i']}, {x['j']}, {x['l']}) & "
        f"{float(x['rho']):.2f} & {float(x['kappa']):.3f} & {float(x['margin']):.2f} & {float(x['U']):.4f} \\\\"
        for x in c)
    write("tab_candidates_demo.tex", rf"""\begin{{tabular}}{{rcccccc}}
\toprule
Rank & $x^*$ (m) & $(i,j,\ell)$ & $\rho^*$ (m) & $\kappa(x^*)$ & $m(x^*)$ (m) & $U(x^*)$ \\
\midrule
{body}
\bottomrule
\end{{tabular}}
""")


# =========================================================== real image E0-E3
def real_image():
    r = json.load(open(EX / "output_real" / "results_real.json"))
    ms = r["map_stats"]
    M("RealRegions", ms["num_regions"]); M("RealSites", ms["num_sites"])
    M("RealFaces", ms["num_sdg_faces"]); M("RealOrdthree", ms["num_order3_vertices"])
    M("RealStable", ms["num_stable"]); M("RealInDomain", ms["num_stable_in_domain"])
    M("RealInterface", ms["num_interface"])
    names = [("E0_paper_protocol_tiles", "E0", "tiles", "Vor."),
             ("E0b_tiles_plus_interface", "E0b", "tiles", "Vor.+CR"),
             ("E1_voronoi_only", "E1", "random", "Vor."),
             ("E2_voronoi_plus_interface", "E2", "random", "Vor.+CR"),
             ("E3_rot90_heading_search", "E3", "random, $90^\\circ$", "Vor.")]
    lines = []
    for key, lab, qm, cand in names:
        s = r[key]["summary"]
        n = len(rd_csv(EX / "output_real" / f"{key}.csv"))
        tile = pct(s["tile_accuracy"]) if qm == "tiles" else "--"
        pe = f"{s['MedErr_paper_m']:.2f} / {s['P90Err_paper_m']:.2f}" if qm == "tiles" else "--"
        lines.append(f"{lab} & {qm} & {cand} & {n} & {s['db_size']} & {tile} & "
                     + (f"{s['MedErr_paper_m']:.2f} & {s['P90Err_paper_m']:.2f}" if qm == "tiles" else "-- & --")
                     + f" & {s['MedErr_xstar_m']:.2f} & {s['P90Err_xstar_m']:.2f} & "
                     f"{pct(s['recall_xstar_2m'])} & {s['no_candidate']} \\\\")
        tag = lab.replace("0b", "Zb").replace("0", "Z").replace("1", "A").replace("2", "B").replace("3", "C")
        M(f"Real{tag}Tile", tile); M(f"Real{tag}Recall", pct(s["recall_xstar_2m"]))
        M(f"Real{tag}MedX", f2(s["MedErr_xstar_m"])); M(f"Real{tag}N", n)
        M(f"Real{tag}MedP", f2(s["MedErr_paper_m"])); M(f"Real{tag}PninetyP", f2(s["P90Err_paper_m"]))
    write("tab_real_image.tex", r"""\begin{tabular}{lllrrrrrrrrr}
\toprule
 & & & & & \multicolumn{3}{c}{tile rule $\hat p_q=p_{j^*}$} & \multicolumn{3}{c}{$x^*$-refined, eq.~\eqref{eq:xstar-refined}} & \\
\cmidrule(lr){6-8}\cmidrule(lr){9-11}
Exp. & Queries & Cand. & $n$ & $|\mathcal D|$ & acc.\,(\%) & Med & P90 & Med & P90 & $\le2$\,m (\%) & none \\
\midrule
""" + "\n".join(lines) + r"""
\bottomrule
\end{tabular}
""")
    # per-tile breakdown for E0 / E0b
    per = {}
    for key in ("E0_paper_protocol_tiles", "E0b_tiles_plus_interface"):
        d = defaultdict(list)
        for x in rd_csv(EX / "output_real" / f"{key}.csv"):
            d[x["true_tile"]].append(x["correct"] == "True")
        per[key] = d
    tiles = sorted(per["E0_paper_protocol_tiles"])
    head = " & ".join(t for t in tiles)
    row = lambda k: " & ".join(f"{sum(per[k][t])}/{len(per[k][t])}" for t in tiles)
    write("tab_real_per_tile.tex", rf"""\begin{{tabular}}{{l{'c' * len(tiles)}}}
\toprule
Tile & {head} \\
\midrule
E0 (Vor.) & {row('E0_paper_protocol_tiles')} \\
E0b (Vor.+CR) & {row('E0b_tiles_plus_interface')} \\
\bottomrule
\end{{tabular}}
""")
    worst = min(tiles, key=lambda t: sum(per["E0b_tiles_plus_interface"][t]))
    M("RealWorstTile", worst)
    M("RealWorstTileScore", f"{sum(per['E0b_tiles_plus_interface'][worst])}/{len(per['E0b_tiles_plus_interface'][worst])}")
    e3 = rd_csv(EX / "output_real" / "E3_rot90_heading_search.csv")
    M("RealCHeadingNinety", sum(1 for x in e3 if x["heading_deg"] and x["heading_deg"] != "nan"
                                and abs(float(x["heading_deg"]) - 90) < 1e-6))


# =========================================================== crop / rotate / resize
def crops():
    S = json.load(open(EX / "output_crops" / "summary_crops.json"))
    variants = [k for k in S["paper"] if k.startswith("A_alpha")]
    lines = []
    for k in variants:
        a, s = k[len("A_alpha"):].split("_s")
        p, e = S["paper"][k], S["entropy0.3"][k]
        lines.append(f"${a}^\\circ$ & {s} & {p['n']} & {pct(p['success_rate'])} & {p['MedErr_m']:.2f} & "
                     f"{p['P90Err_m']:.2f} & {pct(e['success_rate'])} & {e['MedErr_m']:.2f} & "
                     f"{e['P90Err_m']:.2f} & {e['median_heading_err_deg']:.1f} \\\\")
    write("tab_crops_variants.tex", r"""\begin{tabular}{rrrrrrrrrr}
\toprule
 & & & \multicolumn{3}{c}{all candidates} & \multicolumn{4}{c}{entropy filter $H\ge 0.3$} \\
\cmidrule(lr){4-6}\cmidrule(lr){7-10}
$\alpha$ & $s$ & $n$ & succ.\,(\%) & Med (m) & P90 (m) & succ.\,(\%) & Med (m) & P90 (m) & $|\Delta\alpha|$ ($^\circ$) \\
\midrule
""" + "\n".join(lines) + r"""
\bottomrule
\end{tabular}
""")
    groups = [("A_all", "GSD known, all variants"), ("A_rotation_only", "GSD known, rotation only"),
              ("A_scale_changed", "GSD known, $s\\neq 1$"), ("A_same_queries_as_B", "GSD known, same queries as B"),
              ("B_unknown_scale", "GSD unknown (13 hypotheses)")]
    lines = []
    for k, lab in groups:
        p, e = S["paper"][k], S["entropy0.3"][k]
        lines.append(f"{lab} & {p['n']} & {pct(p['success_rate'])} & {p['MedErr_m']:.2f} & {p['P90Err_m']:.2f} & "
                     f"{pct(e['success_rate'])} & {e['MedErr_m']:.2f} & {e['P90Err_m']:.2f} \\\\")
    write("tab_crops_summary.tex", r"""\begin{tabular}{lrrrrrrr}
\toprule
 & & \multicolumn{3}{c}{all candidates} & \multicolumn{3}{c}{entropy filter $H\ge 0.3$} \\
\cmidrule(lr){3-5}\cmidrule(lr){6-8}
Group & $n$ & succ.\,(\%) & Med (m) & P90 (m) & succ.\,(\%) & Med (m) & P90 (m) \\
\midrule
""" + "\n".join(lines) + r"""
\bottomrule
\end{tabular}
""")
    for cfg, tag in (("paper", "P"), ("entropy0.3", "E")):
        for k, t in (("A_all", "Aall"), ("A_rotation_only", "Arot"), ("A_scale_changed", "Ascale"),
                     ("B_unknown_scale", "B")):
            s = S[cfg][k]
            M(f"Crop{tag}{t}Succ", pct(s["success_rate"])); M(f"Crop{tag}{t}Med", f2(s["MedErr_m"]))
            M(f"Crop{tag}{t}Pninety", f2(s["P90Err_m"])); M(f"Crop{tag}{t}N", s["n"])
            M(f"Crop{tag}{t}Hdg", f"{s['median_heading_err_deg']:.1f}")
        M(f"Crop{tag}BScaleErr", f"{100 * S[cfg]['B_unknown_scale']['median_abs_scale_err']:.1f}")
        M(f"Crop{tag}Time", f"{S[cfg]['A_all']['median_time_s']:.2f}")
    # failures of the entropy configuration
    rows = rd_csv(EX / "output_crops" / "results_crops_entropy0.3.csv")
    fails = [x for x in rows if x["success"] != "True"]
    M("CropEFails", len(fails))
    M("CropEFailHdg", ", ".join(f"{float(x['err_heading_deg']):.0f}" for x in fails) or "--")
    log = (EX / "output_crops" / "run_log.txt").read_text()
    import re
    dbs = re.findall(r"database (\d+) x\* \((\d+) Voronoi, (\d+) interface\)", log)
    if len(dbs) >= 2:
        M("CropDBPaper", dbs[0][0]); M("CropDBPaperVor", dbs[0][1])
        M("CropDBEntropy", dbs[1][0]); M("CropDBEntropyVor", dbs[1][1]); M("CropDBInterface", dbs[1][2])
        M("CropEntropyRemoved", int(dbs[0][1]) - int(dbs[1][1]))


def crops_prototype():
    """Three configurations x two segmentations (prototype HSV+components, Lab+crowns)."""
    segs = [("output_crops_hsv_components", "HSV, components"), ("output_crops", "Lab, crowns")]
    cfgs = [("paper", "paper"), ("entropy0.3", "$H\\ge0.3$"), ("entropy0.3+core1m", "$H\\ge0.3$ + core 1\\,m")]
    lines = []
    for d, seg in segs:
        f = EX / d / "summary_crops.json"
        if not f.exists():
            continue
        S = json.load(open(f))
        for c, lab in cfgs:
            if c not in S:
                continue
            row = [seg, lab]
            for k in ("A_all", "A_rotation_only", "A_scale_changed", "B_unknown_scale"):
                x = S[c][k]
                row.append(f"{pct(x['success_rate'])} / {x['MedErr_m']:.2f} / {x['P90Err_m']:.2f}")
            lines.append(" & ".join(row) + r" \\")
            seg = ""
        lines.append(r"\midrule")
    if lines and lines[-1] == r"\midrule":
        lines.pop()
    write("tab_crops_prototype.tex", r"""\begin{tabular}{llcccc}
\toprule
Segmentation & Filter & all (A) & rotation only (A) & $s\neq1$ (A) & GSD unknown (B) \\
\midrule
""" + "\n".join(lines) + r"""
\bottomrule
\end{tabular}
""")
    S = json.load(open(EX / "output_crops_hsv_components" / "summary_crops.json"))
    x = S["entropy0.3+core1m"]
    M("ProtoAallSucc", pct(x["A_all"]["success_rate"])); M("ProtoAallMed", f2(x["A_all"]["MedErr_m"]))
    M("ProtoAallPninety", f2(x["A_all"]["P90Err_m"])); M("ProtoBSucc", pct(x["B_unknown_scale"]["success_rate"]))
    M("ProtoBPninety", f2(x["B_unknown_scale"]["P90Err_m"]))


# =========================================================== pipeline steps (C_k first, then Vor{C_k})
def steps():
    p = EX / "output_steps" / "steps_report.json"
    if not p.exists():
        return
    R = json.load(open(p))["results"]
    rows = [
        ("$K$ (regions $C_k$)", lambda r: r["step1_regions"]["K"]),
        ("median area of $C_k$ (m$^2$)", lambda r: f"{r['step1_regions']['area_median_m2']:.1f}"),
        ("all $C_k$ valid, pairwise disjoint", lambda r: "yes" if r["step1_regions"]["all_valid"] and r["step1_regions"]["pairwise_disjoint"] else "no"),
        ("cells $V_k$", lambda r: r["step2_voronoi"]["n_cells"]),
        ("edges (bisector pieces)", lambda r: r["step2_voronoi"]["n_edges"]),
        ("order-3 vertices", lambda r: r["step2_voronoi"]["n_order3_vertices"]),
        ("area balance $|\\sum_k|V_k|-|\\Omega||/|\\Omega|$", lambda r: f"{r['step2_voronoi']['area_balance_rel_err']:.1e}"),
        ("$\\min_k |C_k\\cap V_k|/|C_k|$", lambda r: f"{r['step2_voronoi']['C_k_in_V_k_min_fraction']:.6f}"),
        ("max distance of a vertex to $\\partial V_i,\\partial V_j,\\partial V_\\ell$ (m)", lambda r: f"{r['step2_voronoi']['vertex_on_3_cell_boundaries_max_dist_m']:.1e}"),
        ("vertices / edge ends recomputed exactly", lambda r: f"{r['step2_voronoi']['n_exact_recomputed_vertices']} / {r['step2_voronoi']['n_exact_recomputed_edge_endpoints']}"),
        ("independent check: misassigned points", lambda r: f"{r['step2_voronoi']['misassigned']} / {r['step2_voronoi']['points_checked']}"),
        ("stable $x^*$ with $B(x^*,R)\\subset\\Omega$", lambda r: r["step3_candidates"]["num_stable_in_domain"]),
    ]
    body = "\n".join(f"{lab} & {f(R['crowns'])} & {f(R['components'])} \\\\" for lab, f in rows)
    write("tab_steps.tex", r"""\begin{tabular}{lrr}
\toprule
 & \texttt{crowns} & \texttt{components} \\
\midrule
""" + body + r"""
\bottomrule
\end{tabular}
""")
    for mode, tag in (("crowns", "Cr"), ("components", "Co")):
        r = R[mode]
        M(f"Step{tag}K", r["step1_regions"]["K"])
        M(f"Step{tag}Cells", r["step2_voronoi"]["n_cells"])
        M(f"Step{tag}Verts", r["step2_voronoi"]["n_order3_vertices"])
        M(f"Step{tag}Checked", r["step2_voronoi"]["points_checked"])
        M(f"Step{tag}Bad", r["step2_voronoi"]["misassigned"])
        M(f"Step{tag}Stable", r["step3_candidates"]["num_stable_in_domain"])
        M(f"Step{tag}ExactV", r["step2_voronoi"]["n_exact_recomputed_vertices"])
        M(f"Step{tag}ExactE", r["step2_voronoi"]["n_exact_recomputed_edge_endpoints"])


# =========================================================== window lemma (test image vs map)
def consistency():
    p = EX / "output_consistency" / "summary.json"
    if not p.exists():
        return
    S = json.load(open(p))
    A, B = S["part_a"], S["part_b"]
    for k, v in A.items():
        M("WinA" + "".join(w.capitalize() for w in k.replace("0.5", "half").replace("1m", "onem").split("_")
                        ).replace("3", "Three"), v)
    M("WinRefK", S["reference"]["K"]); M("WinRefV", S["reference"]["vertices"])
    M("WinBRefCore", B["ref_core_vertices"]); M("WinBRecHalf", B["recovered_within_0.5m"])
    M("WinBRecOne", B["recovered_within_1m"])
    M("WinBRecOnePct", pct(B["recovered_within_1m"] / B["ref_core_vertices"]))
    M("WinBRecHalfPct", pct(B["recovered_within_0.5m"] / B["ref_core_vertices"]))
    M("WinBQCore", B["query_core_vertices"]); M("WinBQCoreM", B["query_core_matched_1m"])
    M("WinBQCorePct", pct(B["query_core_matched_1m"] / B["query_core_vertices"]))
    M("WinBQBorder", B["query_border_vertices"]); M("WinBQBorderM", B["query_border_matched_1m"])
    M("WinBQBorderPct", pct(B["query_border_matched_1m"] / B["query_border_vertices"]))
    lines = []
    for k, v in S["part_b_per_variant"].items():
        a, sc = k[1:].split("_s")
        lines.append(f"${a}^\\circ$ & {sc} & {v['core']} & {v['rec05']} & {v['rec1']} & "
                     f"{v['qcore']} & {v['qcore_m']} & {v['qb']} & {v['qb_m']} \\\\")
    write("tab_window_images.tex", r"""\begin{tabular}{rrrrrrrrr}
\toprule
 & & \multicolumn{3}{c}{map vertices, disk $+1$\,m in $W$} & \multicolumn{2}{c}{image vertices, core} & \multicolumn{2}{c}{image vertices, border} \\
\cmidrule(lr){3-5}\cmidrule(lr){6-7}\cmidrule(lr){8-9}
$\alpha$ & $s$ & $n$ & found $\le0.5$\,m & $\le1$\,m & $n$ & matched & $n$ & matched \\
\midrule
""" + "\n".join(lines) + r"""
\bottomrule
\end{tabular}
""")


# =========================================================== kappa ordering
def kappa_ordering():
    try:
        from gvd_uav import kappa_from_units
    except ImportError:
        return
    rng = np.random.default_rng(0)
    worst = 1.0
    for _ in range(2000):
        a = rng.uniform(0, 2 * np.pi, 3)
        u = [np.array([np.cos(t), np.sin(t)]) for t in a]
        v = [kappa_from_units(*[u[p] for p in q]) for q in itertools.permutations(range(3))]
        worst = max(worst, max(v) / min(v))
    M("KappaRatioMax", f"{worst:.4f}")


def main():
    TAB.mkdir(exist_ok=True); FIG.mkdir(exist_ok=True)
    for src in ["output/figure_pipeline.png", "output_real/figure_real_image.png",
                "output_crops/figure_query_variants.png", "output_crops/figure_crop_localization.png",
                "output_steps/figure_steps.png"]:
        shutil.copy(EX / src, FIG / Path(src).name)
    synthetic(); real_image(); crops(); crops_prototype(); steps(); consistency(); kappa_ordering()
    body = "% Auto-generated by make_tex_tables.py -- do not edit by hand.\n" + "\n".join(
        f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in sorted(macros.items()))
    (HERE / "macros.tex").write_text(body + "\n")
    print(f"{len(macros)} macros, {len(list(TAB.glob('*.tex')))} tables, figures copied")


if __name__ == "__main__":
    main()
