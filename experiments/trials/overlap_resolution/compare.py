"""Run both algorithms on identical prepared cases and produce a comparison."""
from .benchmarking import parser, validate_args, cases, run_case, write_csv, write_json, timestamp
from .common import HERE, safe_output
from .multi_source_bfs.implementation import resolve as bfs
from .exact_edt.implementation import resolve as edt


def report(rows):
    primary = [r for r in rows if r["policy"] == "ambiguity_2px"]
    lines = ["# Measured overlap-resolution comparison", "",
             "Five warmups and 31 samples by default; actual counts are recorded in each timing file. "
             "Times include distance computation and label assignment on prepared grids. Policy sensitivity "
             "rows reuse these same distance candidates and resolution timings.", "",
             "| Case | Algorithm | Median / P90 (ms) | Hull union retained | Original loss (m²) | Overlap pairs |",
             "|---|---|---:|---:|---:|---:|"]
    for row in primary:
        lines.append(f"| {row['case']} | {row['algorithm']} | {row['median_ms']:.3f} / {row['p90_ms']:.3f} | "
                     f"{row['hull_union_retention']:.2%} | {row['original_canopy_loss_m2']:.6g} | {row['overlap_pairs']} |")
    lines += ["", "The primary policy leaves overlap expansion pixels unassigned when the two eligible "
              "region distances differ by at most two pixels. Originals are inserted unchanged into vector outputs.", "",
              "Hull area reduction includes removal of duplicated overlap multiplicity, deliberate ambiguity loss, "
              "rasterization loss, and assignment-boundary clipping loss. Only loss of original canopy geometry "
              "counts as original information loss.", "",
              "Junction diagnostics are approximate. Shared boundaries are allowed; the current CGAL production "
              "wrapper rejects them. No certified paper candidate or flight-localization claim is made.", "",
              "## Real-data policy sensitivity", "",
              "| Algorithm | Policy | Unassigned (m²) | Ambiguity loss (m²) | Rasterization loss (m²) | Boundary loss (m²) | Verified exterior witnesses / matched baseline |",
              "|---|---|---:|---:|---:|---:|---:|"]
    for row in rows:
        if row["case"] == "real_106":
            lines.append(f"| {row['algorithm']} | {row['policy']} | {row['unassigned_area_m2']:.4f} | "
                         f"{row['ambiguous_expansion_loss_m2']:.4f} | {row['rasterization_loss_m2']:.4f} | "
                         f"{row['assignment_boundary_loss_m2']:.4f} | {row['verified_exterior_ties']} / "
                         f"{row['matched_verified_exterior_ties']} |")
    return "\n".join(lines) + "\n"


def main():
    args = parser("both algorithms").parse_args()
    validate_args(args)
    run_id = timestamp()
    destination = safe_output(args.output or HERE / "comparisons" / f"run_{run_id}", create=True)
    roots = {name:safe_output(HERE / name / "runs" / f"run_{run_id}", create=True)
             for name in ("multi_source_bfs", "exact_edt")}
    rows = []
    for name, prepared, provenance in cases(args):
        baseline = None
        for algorithm, resolver in (("multi_source_bfs", bfs), ("exact_edt", edt)):
            result, baseline = run_case(algorithm, resolver, name, prepared, provenance, args, roots[algorithm], baseline=baseline)
            rows.extend(result)
    for algorithm, root in roots.items():
        write_csv(root / "comparison.csv", [r for r in rows if r["algorithm"] == algorithm])
    write_csv(destination / "comparison.csv", rows)
    write_json(destination / "runs.json", {name:str(root.relative_to(HERE)) for name,root in roots.items()})
    (destination / "RESULTS.md").write_text(report(rows), encoding="utf-8")
    if not args.no_figures:
        from .visualization import comparison_figure
        comparison_figure(rows, destination)
    print(f"Comparison: {destination}", flush=True)


if __name__ == "__main__":
    main()
