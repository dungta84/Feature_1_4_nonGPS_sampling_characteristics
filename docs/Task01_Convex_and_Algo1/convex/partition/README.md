# Step B — Convex partition

Implemented and executed **2026-10-09** after the approved plan. This folder
belongs to Task02 Deliverable 1 alongside [check_convex](../check_convex/).
Algorithm 1 remains the separate second deliverable in the
[combined roadmap](../../IMPLEMENTATION_PLAN.md).

Read [TECHNICAL_REPORT.md](TECHNICAL_REPORT.md) for algorithms, exact and
independent validation, complexity, measured scaling, fragmentation and limits.
Use [CLI_DEMO.md](CLI_DEMO.md) for tested PowerShell and the 3–5 minute demo.
Read [DATA_PIPELINE.md](DATA_PIPELINE.md) for source datasets, working copies,
validation/test flow and the current output folder layout. These are the same
three guide roles as Step A; this README is only their navigation index.

- Greene primary: **106/106** accepted parents → **4,115 convex pieces**.
- HM comparison: **106/106** accepted parents → **4,417 pieces**.
- Convex controls: **20/20** remain one piece, with both backends.
- Full regression: **306 passed**, including 146 Step B tests.
- Scaling: 3 families × 8 sizes × 2 backends, all 48 verified; Greene's
  documented O(n log n) bound and measured scaling satisfy the partition
  complexity gate. HM's adverse-family timings approach quadratic growth
  and it is not selected as primary.

[Open the full before/after image](../../../../results/convex_partition/partition/step_b_2026_10_09/crowns_all/greene/figures/04_before_after_comparison.png)
or [region 97 zoom](../../../../results/convex_partition/partition/step_b_2026_10_09/crowns_all/greene/figures/zoom_region_097.png).
The [fresh execution root](../../../../results/convex_partition/partition/step_b_2026_10_09/)
contains CSV/JSON, grouped-piece GeoJSON, figures, scaling data and test/build
logs. The outputs are Git-ignored; retain/copy this root when sharing the demo.

Important: piece IDs retain their source parent; pieces are not independent
Voronoi sites. Tiny pieces remain in the output and are reported, not dropped.
This does not establish descriptor quality, flight accuracy or an end-to-end
O(n log n) pipeline. See the technical report for the explicit output-edge
subdivision on region 47 and unsupported topology.

