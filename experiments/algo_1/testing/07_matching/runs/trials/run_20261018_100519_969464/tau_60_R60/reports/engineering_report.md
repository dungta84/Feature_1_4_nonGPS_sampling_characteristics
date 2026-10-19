# Phase 07 executed result

Same-source synthetic query crop; no matching, localization or georeference.

Configuration: tau_s=60 px, R=60 px, 4 rings [0,15,30,45,60], 16 sectors, raw 128D.
Reference: examples/rung-ngap-man-can-gio-viviu-14.jpg, 876x1095; 41 cached database entries.
Crop: left=458, top=421, width=233, height=299. Exactly 3 retained centers; all full R60 disks fit.
Coordinates are lower-left/+y-up: x_crop=x_ref-458; y_crop=y_ref-375.

| ID | x_ref | y_ref | x_crop | y_crop |
|---|---|---|---|---|
| 96 | 538.775758714923 | 456.386092808144 | 80.775758714923 | 81.386092808144 |
| 105 | 576.089965397924 | 515.524221453287 | 118.089965397924 | 140.524221453287 |
| 115 | 609.662565816199 | 593.326347772167 | 151.662565816199 | 218.326347772167 |

78 tests passed, 0 failed. Full-image/crop and cached descriptor differences are exactly zero.
Two complete executions produced identical database/query arrays and crop/CSV bytes.
Database manifests and saved output hashes verified; reload validates configuration and mappings.
Final execution time: 1.089833 s.

Raw pixel-center quadrature approximates continuous integrals; no descriptor normalization.
No-EDT candidate cache is numerical rather than a certified complete CGAL GVD.
Query candidate locations are inherited from the reference, not independently redetected.

Commands from repository root:
```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_07_matching.code.run_single_crop
.venv312/Scripts/python.exe -B experiments/run_tests.py experiments/algorithm_1/phase_06_descriptor/tests experiments/algorithm_1/phase_07_matching/tests
.venv312/Scripts/python.exe -B experiments/algorithm_1/testing/code/index_results.py
```

Next step: choose scientifically justified positive block weights before evaluation, then call the weighted-distance interface; ranking is not executed here.
