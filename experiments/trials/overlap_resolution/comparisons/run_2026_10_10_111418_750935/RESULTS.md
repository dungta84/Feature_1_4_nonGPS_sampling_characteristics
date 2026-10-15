# Measured overlap-resolution comparison

Five warmups and 31 samples by default; actual counts are recorded in each timing file. Times include distance computation and label assignment on prepared grids. Policy sensitivity rows reuse these same distance candidates and resolution timings.

| Case | Algorithm | Median / P90 (ms) | Hull union retained | Original loss (m²) | Overlap pairs |
|---|---|---:|---:|---:|---:|
| real_106 | multi_source_bfs | 436.035 / 438.295 | 99.25% | 3.17521e-15 | 0 |
| real_106 | exact_edt | 36.527 / 37.718 | 99.26% | 3.17521e-15 | 0 |
| size_64_k4_dense | multi_source_bfs | 4.855 / 5.079 | 64.56% | 0 | 0 |
| size_64_k4_dense | exact_edt | 0.257 / 0.281 | 55.40% | 0 | 0 |
| size_128_k4_dense | multi_source_bfs | 19.011 / 19.272 | 86.17% | 0 | 0 |
| size_128_k4_dense | exact_edt | 0.610 / 0.646 | 71.45% | 0 | 0 |
| size_256_k4_dense | multi_source_bfs | 70.140 / 71.358 | 92.32% | 0 | 0 |
| size_256_k4_dense | exact_edt | 1.830 / 2.030 | 83.32% | 0 | 0 |
| size_192_k3_dense | multi_source_bfs | 29.944 / 30.662 | 85.98% | 0 | 0 |
| size_192_k3_dense | exact_edt | 0.871 / 0.891 | 85.91% | 0 | 0 |
| size_192_k8_dense | multi_source_bfs | 79.513 / 80.620 | 82.56% | 0 | 0 |
| size_192_k8_dense | exact_edt | 2.195 / 2.414 | 51.67% | 0 | 0 |
| size_192_k16_dense | multi_source_bfs | 157.388 / 158.776 | 70.49% | 0 | 0 |
| size_192_k16_dense | exact_edt | 4.539 / 4.682 | 22.66% | 0 | 0 |
| size_128_k4_none | multi_source_bfs | 0.121 / 0.130 | 100.00% | 0 | 0 |
| size_128_k4_none | exact_edt | 0.106 / 0.164 | 100.00% | 0 | 0 |
| size_128_k4_moderate | multi_source_bfs | 8.943 / 9.150 | 84.85% | 0 | 0 |
| size_128_k4_moderate | exact_edt | 0.350 / 0.390 | 76.49% | 0 | 0 |

The primary policy leaves overlap expansion pixels unassigned when the two eligible region distances differ by at most two pixels. Originals are inserted unchanged into vector outputs.

Hull area reduction includes removal of duplicated overlap multiplicity, deliberate ambiguity loss, rasterization loss, and assignment-boundary clipping loss. Only loss of original canopy geometry counts as original information loss.

Junction diagnostics are approximate. Shared boundaries are allowed; the current CGAL production wrapper rejects them. No certified paper candidate or flight-localization claim is made.

## Real-data policy sensitivity

| Algorithm | Policy | Unassigned (m²) | Ambiguity loss (m²) | Rasterization loss (m²) | Boundary loss (m²) | Verified exterior witnesses / matched baseline |
|---|---|---:|---:|---:|---:|---:|
| multi_source_bfs | ambiguity_2px | 41.0221 | 18.4538 | 13.6997 | 8.8686 | 165 / 129 |
| multi_source_bfs | exact_ties | 24.4157 | 0.5700 | 13.6997 | 10.1460 | 165 / 129 |
| multi_source_bfs | ambiguity_1px | 39.5766 | 16.8462 | 13.6997 | 9.0306 | 165 / 129 |
| multi_source_bfs | full_assignment | 23.8553 | 0.0000 | 13.6997 | 10.1556 | 165 / 129 |
| exact_edt | ambiguity_2px | 40.5969 | 18.0025 | 13.6997 | 8.8946 | 165 / 129 |
| exact_edt | exact_ties | 24.0507 | 0.2000 | 13.6997 | 10.1510 | 165 / 129 |
| exact_edt | ambiguity_1px | 39.1315 | 16.3862 | 13.6997 | 9.0455 | 165 / 129 |
| exact_edt | full_assignment | 23.8575 | 0.0000 | 13.6997 | 10.1578 | 165 / 129 |
