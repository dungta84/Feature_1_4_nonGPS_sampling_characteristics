# Candidate clustering comparison

Source: `experiments/algorithm_1/testing/phase_05_candidates/runs/run_20261014_222936_729740_lab_hull_edt`.
173 source candidates, 173 valid after independent geometry recheck.

| Threshold px | Retained | Reduction % | Largest cluster | Chained clusters | Max diameter px |
|---:|---:|---:|---:|---:|---:|
| 20 | 122 | 29.48 | 3 | 4 | 31.97 |
| 40 | 88 | 49.13 | 7 | 14 | 79.26 |
| 60 | 40 | 76.88 | 35 | 14 | 356.09 |
| 120 | 7 | 95.95 | 152 | 2 | 1275.69 |

Strict distance < threshold; connected components; original medoid per component.
Medoid ties: lower tie residual, larger fourth-site margin, smaller original index.
Paper Section 3 p.10 motivates spatial clustering; 120 px is specific to Section 4.2 p.12.
The connected-component and medoid rules are explicit implementation choices.
Tie tolerance: 0.001 px. Assumed GSD: 0.1 m/px.
Chaining can produce clusters whose diameter exceeds the threshold. No threshold is selected as best.
No geometry, segmentation, descriptor or matching changes; source hashes verified unchanged.
No claim of localization accuracy or candidate repeatability.

![Comparison](figures/candidate_filter_comparison.png)
