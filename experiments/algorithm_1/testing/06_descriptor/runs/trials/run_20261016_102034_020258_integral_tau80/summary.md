# Phase 06: integral descriptor, tau_s=80 px

21 unchanged CC medoids; W_geom=64, W_app=64, S=128 float64; pixel_area=1 px^2.
No normalization, candidate generation or matching. Source hashes unchanged.

lower-left (0,0); pixel centers (col+.5,H-row-.5); +y up; CCW from +x
ring-major: ring*16+sector; half-open; center sector=0; outside image ignored

Phi = clip((2G-R-B-5)/87,0,1); g = (0.299R+0.587G+0.114B)/255.
These explicit manuscript-example fields differ from the Lab/ExG legacy fields used in segmentation.

| R px | Clipped / total | Zero S | Min / median positive bins | Median Phi integral px^2 | Median call ms |
|---|---|---|---|---|---|
| 40 | 3/21 | 1 | 0/53 | 1030.069 | 0.386 |
| 80 | 5/21 | 0 | 11/56 | 7794.448 | 1.139 |
| 120 | 10/21 | 0 | 27/54 | 17572.678 | 2.454 |
| 160 | 12/21 | 0 | 36/56 | 33577.287 | 4.778 |

Primary visualizations: R=80 px (initial engineering choice, not an accuracy optimum).
R is descriptor support; tau_s is a clustering graph threshold, not a prescription for R.
All vectors audited against full-image per-cell sums (rtol=1e-12, atol=1e-9). NPZ reloaded exactly.
Rows of every NPZ follow descriptors/candidate_ids.npy; JSON contains all per-cell values/counts.

![Primary radius](figures/overview_R80.png)

Limitations: clipped borders, fixed heading, assumed GSD, pixel-center sampling; no localization accuracy claim.
