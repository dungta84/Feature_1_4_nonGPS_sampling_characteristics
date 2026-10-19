# CC + Medoid + Convex Hull, no EDT

Source: `experiments/algorithm_1/testing/phase_05_candidates/runs/run_20261015_094735_784843_hull_distance_no_edt`; 171 raw / 171 valid candidates; 106 unchanged convex hulls.
Candidate generation is not rerun. No EDT, inward offset, NMS or Phase 06 is invoked.
Assumed GSD 0.1 m/px; hull-distance validation tolerance 0.001 px.

Paper p.10 describes grouping nearby candidates and retaining one representative; medoid is this implementation choice, not a mandatory paper rule.
Edges use strict distance < tau_s; equality remains separate unless connected by another chain.
Medoid minimizes total member distance. Exact score ties prefer lower residual, larger fourth-site margin, then smaller original ID.

| tau_s px | Retained | Removed | Reduction % | Largest cluster | Max diameter px | Max removed-to-medoid px | Median ms |
|---|---|---|---|---|---|---|---|
| 20 | 121 | 50 | 29.24 | 3 | 31.971 | 19.916 | 2.116 |
| 40 | 86 | 85 | 49.71 | 7 | 79.259 | 72.100 | 1.766 |
| 60 | 41 | 130 | 76.02 | 34 | 340.915 | 198.632 | 1.312 |
| 80 | 21 | 150 | 87.72 | 42 | 452.437 | 255.000 | 1.118 |
| 100 | 14 | 157 | 91.81 | 85 | 718.782 | 401.562 | 1.035 |
| 120 | 7 | 164 | 95.91 | 151 | 1275.693 | 718.332 | 1.048 |

Timing: 3 warmups and 31 repetitions; filtering only. Samples/min/P95 in JSON.
Every candidate is accounted for, one original medoid per component, source coordinates and region IDs preserved; GeoJSON reloaded and source hashes checked.
Connected chains can exceed tau_s in diameter and distance to their medoid. This is not a radius-limited filter.
Source candidates are numerically refined roots on overlapping hulls; sampling completeness is not certified. No localization-accuracy claim.

![Six thresholds](figures/cc_medoid_convex_hull_comparison.png)
