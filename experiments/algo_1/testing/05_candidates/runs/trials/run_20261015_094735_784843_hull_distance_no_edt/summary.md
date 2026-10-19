# Convex hull candidates without EDT

106 original convex hulls retained unchanged, including overlap; no EDT/inset/merge.
Raw numerically validated candidates: **171**. No tau_s, NMS or CC selection applied.

Backend: float64 continuous polygon-distance evaluation with sampled junction seeds and bounded numerical refinement.
CGAL cannot directly accept these intersecting hull boundaries; this output is not CGAL-certified.

| Sampling step px | Seeds | Valid distinct candidates | New in accumulated union | Time seconds |
|---|---|---|---|---|
| 2 | 174 | 171 | 171 | 1.701 |
| 1 | 176 | 171 | 0 | 5.781 |
| 0.5 | 175 | 171 | 0 | 21.916 |

All retained numerical points pass distances to all 106 original hulls: outside union, three distinct nearest IDs,
triple residual <=0.001 px and fourth-site gap >0.001 px. Nonisolated/numerically singular ties are excluded (Jacobian sigma_min <=1e-8).
Roots are merged only for equal active-region triples within 0.001 px. Final raw output is the union of validated roots from all sampling passes.
Sampled ownership is a diagnostic raster; it does not cut polygons or assign overlapping geometry to a single site for distance evaluation.

Candidate indices are new and local to this run; original region IDs and hull geometry are preserved.
Grid refinement is a sensitivity check, not a proof of completeness. Thin Voronoi cells, near-degeneracies or missed seeds can cause omissions.
No full continuous GVD edges/cells, boundary Gamma candidates, Phase 06 descriptors, weights or localization are constructed.
GSD 0.1 m/px is assumed. Source segmentation limitations remain. Source hashes verified unchanged.

![Raw no-EDT candidates](figures/candidates_no_edt.png)
