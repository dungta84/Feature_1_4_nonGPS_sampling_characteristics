# Phase 05: Quality-aware Spatial NMS

Command: `C:\TuanNghia\Work\IVS\Task04_UAVSeg\Task01_Convex_and_Algo1\Feature_1_4_nonGPS_sampling_characteristics\.venv312\Scripts\python.exe -B -m experiments.algorithm_1.phase_05_candidates.code.run_spatial_nms`

173 source candidates; 173 geometry-valid; GSD 0.1 m/px (assumed).
Geometry tolerance 0.001 px; residual priority tie tolerance 1e-06 px.
Priority is an experimental geometric heuristic, not a manuscript-prescribed quality score.
Residual tiers are anchored at their smallest residual; within a tier prefer larger fourth-site margin, then lower original ID.

| tau_s (px) | Method | Retained | Suppressed | Reduction % | Min spacing px | Mean NN px | Median ms | Occupied tiles |
|---|---|---|---|---|---|---|---|---|
| 20 | cc_medoid | 122 | 51 | 29.48 | 20.279 | 46.659 | 2.211 | 16/16 |
| 20 | spatial_nms | 126 | 47 | 27.17 | 20.143 | 45.503 | 1.467 | 16/16 |
| 40 | cc_medoid | 88 | 85 | 49.13 | 41.084 | 63.401 | 1.898 | 16/16 |
| 40 | spatial_nms | 102 | 71 | 41.04 | 40.072 | 57.643 | 1.327 | 16/16 |
| 60 | cc_medoid | 40 | 133 | 76.88 | 67.261 | 107.721 | 1.421 | 16/16 |
| 60 | spatial_nms | 70 | 103 | 59.54 | 60.558 | 83.811 | 1.066 | 16/16 |
| 120 | cc_medoid | 7 | 166 | 95.95 | 138.374 | 200.512 | 1.178 | 6/16 |
| 120 | spatial_nms | 34 | 139 | 80.35 | 120.309 | 144.856 | 0.897 | 16/16 |

## Primary comparison: 60 px

| Metric | CC + medoid | Spatial NMS |
|---|---|---|
| Input / valid | 173 / 173 | 173 / 173 |
| Retained | 40 | 70 |
| Minimum spacing (px) | 67.2607 | 60.5583 |
| Mean nearest-neighbor distance (px) | 107.721 | 83.8111 |
| Runtime median (ms) | 1.4211 | 1.0656 |
| Occupied image tiles | 16 | 16 |
| Raw-to-retained mean distance (px) | 47.0687 | 20.4501 |
| Raw-to-retained P95 distance (px) | 118.005 | 53.2031 |
| Raw-to-retained maximum distance (px) | 181.318 | 59.5088 |

14 CC clusters contain multiple NMS-retained points. These components span the spatial threshold through chains.
NMS only suppresses direct neighbors of retained points; it does not suppress a full connected component.

| CC cluster | Members | Diameter px | CC medoid ID | NMS retained original IDs |
|---|---|---|---|---|
| 0 | 7 | 134.222 | 5 | [6, 9, 18] |
| 7 | 11 | 194.431 | 23 | [19, 23, 27, 34] |
| 10 | 35 | 356.091 | 67 | [35, 41, 51, 57, 58, 64, 69, 80, 89, 91, 102] |
| 11 | 5 | 60.558 | 42 | [47, 54] |
| 12 | 4 | 81.106 | 56 | [44, 46] |
| 14 | 6 | 112.984 | 68 | [59, 84] |
| 17 | 3 | 60.839 | 81 | [71, 90] |
| 20 | 4 | 85.337 | 110 | [99, 121] |
| 24 | 5 | 97.569 | 114 | [108, 109] |
| 27 | 12 | 196.987 | 132 | [116, 126, 142] |
| 29 | 14 | 297.025 | 155 | [129, 156, 162, 164] |
| 30 | 7 | 113.780 | 146 | [130, 147, 151] |
| 31 | 5 | 67.632 | 141 | [134, 150] |
| 34 | 6 | 123.868 | 165 | [165, 175] |

## Evidence and limitations

All source candidates, geometry, RGB and historical CC outputs were SHA-256 checked before/after; unchanged.
CC reruns reproduce every historical assignment, not only counts. Every NMS output has passed geometry, separation, identity and suppression-owner checks.
Timing: 3 warmups and 31 repetitions per method/threshold; median reported, individual samples and P95 in JSON.
Filtering only, including priority/input checks; excludes geometry validation, metrics, plotting and I/O. Timings are machine-specific microbenchmarks, not end-to-end pipeline times.
Observed residual range in pixels: [4.995348579228676e-09, 6.83860257311153e-07]. Residuals within one anchored tier are treated as equally preferred.
Coverage uses coarse equal image tiles and raw-to-retained distances, not localization accuracy.
Greedy priority is heuristic and is not an optimal packing or a descriptor score. It can select different representatives than medoids.
NMS filtering uses O(N^2) worst-case time and O(N) working memory; the unchanged CC baseline allocates a dense distance matrix.
Source segmentation has the previously documented 1158 canopy pixels without labels; this experiment does not repair segmentation.
No Phase 06 descriptors, W_geom, W_app, S, matching or ground-truth localization are computed.

![Primary comparison](figures/cc_medoid_vs_nms_60px.png)

![All thresholds](figures/nms_comparison.png)
