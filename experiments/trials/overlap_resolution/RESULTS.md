# Delivered results — 2026-10-10

Run: `run_2026_10_10_111418_750935`, Asia/Saigon (+07:00).

[Full comparison and sensitivity tables](comparisons/run_2026_10_10_111418_750935/RESULTS.md)
· [Machine-readable comparison](comparisons/run_2026_10_10_111418_750935/comparison.csv)
· [Runtime/area chart](comparisons/run_2026_10_10_111418_750935/runtime_area_comparison.png)

## Real canopy scene

106 original regions; grid 1095×876 at an estimated 0.10 m/pixel; 755,237 total
ROI pixels across the 106 hull bounding rectangles. Five warmups and 31 measured
samples per algorithm, on Windows/Python 3.12.13, NumPy 2.5.3, SciPy 1.18.1,
Shapely 2.1.2 and Matplotlib 3.11.2.

| Metric, primary two-pixel policy | Multi-source BFS | Exact EDT |
|---|---:|---:|
| Resolution median | 436.035 ms | 36.527 ms |
| Resolution P90 | 438.295 ms | 37.718 ms |
| Original pixels changed | 0 | 0 |
| Retained original IDs / valid outputs | 106 / 106 | 106 / 106 |
| Positive-area overlap pairs before → after | 64 → 0 | 64 → 0 |
| Original polygon area lost | 3.18×10⁻¹⁵ m² | 3.18×10⁻¹⁵ m² |
| Hull-union area retained | 99.2494% | 99.2572% |
| Unassigned hull-union area | 41.0221 m² | 40.5969 m² |
| Deliberate ambiguity loss | 18.4538 m² | 18.0025 m² |
| Rasterization loss | 13.6997 m² | 13.6997 m² |
| Assignment-boundary clipping loss | 8.8686 m² | 8.8946 m² |
| Ambiguous expansion pixels | 1,875 | 1,830 |

Original canopy union is 4,988.270 m². Raw hull union is 5,465.379 m²; summed
hull area is 5,662.575 m², including 197.196 m² of duplicated multiplicity.
Removing that duplication is separate from discarding expansion area, and neither
is loss of protected original canopy geometry. Original-area loss above is GEOS
floating-point noise, far below the reported acceptance tolerance.

The shipped EDT resolver is approximately **11.94× faster** on this real scene.
This compares compiled SciPy EDT with Python FIFO BFS, including candidate-array
allocation and ownership assignment. Preparation, geometry export, validation,
junction diagnostics and plotting are separate, slower stages; this speedup is
not an end-to-end benchmark claim.

[BFS overview](multi_source_bfs/runs/run_2026_10_10_111418_750935/real_106/figures/ambiguity_2px/before_after.png)
· [EDT overview](exact_edt/runs/run_2026_10_10_111418_750935/real_106/figures/ambiguity_2px/before_after.png)
· [EDT overlap close-up](exact_edt/runs/run_2026_10_10_111418_750935/real_106/figures/ambiguity_2px/overlap_closeup.png)
· [EDT ambiguity mask](exact_edt/runs/run_2026_10_10_111418_750935/real_106/figures/ambiguity_2px/overlap_ambiguity.png)

## Junction observations

The already separated original scene has zero local three-region junction clusters
under the 3×3-neighborhood definition. Both resolved primary-policy outputs have
three local triple clusters. No baseline local-junction retention percentage is
claimed when the baseline is empty.

Baseline exterior diagnostics found 169 sampled tie-witness clusters, of which
168 passed continuous-polygon checks. Each primary-policy output has 166 sampled
clusters, of which 165 pass those checks. Of the 168 verified baseline witnesses,
**129 match** by the same region-ID triple within 0.20 m: **76.79% retention**.
There are 39 unmatched baseline and 36 newly located verified witnesses.

These measurements expose a real tradeoff: exact original-canopy preservation
does not imply preservation of exterior nearest-set geometry after hull expansion.
The real-data policies have the same verified match counts; wider unassigned seams
do not guarantee candidate preservation. They are approximate witnesses, not exact
paper order-three vertices. See [junction figures](exact_edt/runs/run_2026_10_10_111418_750935/real_106/figures/ambiguity_2px/junctions.png).

## Synthetic scaling and validation

Eight deterministic cases vary image size (64, 128, 256), region count (3, 4, 8,
16), and none/moderate/dense overlap. All **72 policy outputs** across the nine
cases and two algorithms pass canopy preservation, ownership, validity and
positive-area-overlap checks.

For four dense regions, increasing ROI pixels from 8,256 to 30,912 to 119,460
increases median BFS time from 4.855 to 19.011 to 70.140 ms, and EDT time from
0.257 to 0.610 to 1.830 ms. This is consistent with the grid-work analysis but
does not prove a worst-case complexity bound.

The two-pixel ambiguity band can discard substantial **expansion** in dense scenes:
the 16-region case retains 70.49% of the hull union with BFS and 22.66% with EDT,
while both retain all original canopy geometry. Manhattan and Euclidean distance
gaps differ; these retention figures should not be treated as equivalent metrics
or evidence that the more filled partition is more geometrically accurate. Full
assignment and narrower-band results are included for comparison.

**117 tests passed**, including independent shortest-path/Euclidean-distance
oracles, brute-force candidate ranking, threshold/ID determinism, holes/multipart
and subpixel originals, corrupt-output detection, junction matching, guarded
output locations, and each algorithm's full smoke benchmark pipeline.

The run includes 280 algorithm-specific PNGs plus the combined runtime/area chart.
Figures were visually inspected. Original source hashes are recorded in manifests.
[Artifact verification](comparisons/run_2026_10_10_111418_750935/artifact_verification.json)
and [outside-folder audit](scope_audit.json) record the final checks.

Run the artifact check again from the project root:

```powershell
.venv312/Scripts/python.exe -B -m experiments.overlap_resolution.verify_artifacts experiments/overlap_resolution/comparisons/run_2026_10_10_111418_750935
```

No native backend, production Voronoi code, manuscript, historical experiment,
dataset or dependency environment was changed. Shared output boundaries remain
incompatible with the current CGAL wrapper's strict input-separation check.
