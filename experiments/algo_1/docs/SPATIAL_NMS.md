# Quality-aware Spatial NMS — Phase 05 experiment, 2026-10-15

Spatial NMS is an **experimental alternative** to connected components + medoid,
not a replacement. Production, segmentation, compact sets, hulls, EDT, GVD and
Phase 06 remain unchanged. Retained points are original validated CGAL candidates;
no averaging, new Voronoi points, descriptor information or normalization is used.

## Files and execution

- [spatial_nms.py](../../../core/spatial_nms.py): deterministic ranking and greedy suppression.
- [run_spatial_nms.py](../code/run_spatial_nms.py): input audits, baseline comparison,
  repeated timing, export validation, figures and reports.
- [spatial_nms.json](../configs/spatial_nms.json): input paths, thresholds, tolerances,
  timing repetitions and coverage grid.
- [test_spatial_nms.py](../tests/test_spatial_nms.py): unit and source/history regression checks.

Navigation updated in the Phase 05 README, code README and testing RUN_INDEX.
Existing filtering and geometry-validation functions are imported without edits.

From repository root:

```powershell
.venv312/Scripts/python.exe -B experiments/run_tests.py experiments/algorithm_1/phase_05_candidates/tests
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_05_candidates.code.run_spatial_nms
.venv312/Scripts/python.exe -B experiments/run_tests.py tests experiments/algorithm_1/phase_05_candidates/tests
.venv312/Scripts/python.exe -B experiments/algorithm_1/testing/code/index_results.py
git diff --check
```

The runner accepts `--config <path>`. Every invocation creates a fresh timestamped
directory under `experiments/algorithm_1/testing/phase_05_candidates/runs/`.
Generated output is Git-ignored; source/config/tests/docs are committed.

## Inputs and geometric audit

Source: `testing/phase_05_candidates/runs/run_20261014_222936_729740_lab_hull_edt/`,
relative to `experiments/algorithm_1/`. All required files must exist:
`metrics/candidates.json`, `geometry/handoff.geojson`, `metrics/summary.json`.
The RGB comes from source metadata. Its hash, GSD and the three source files are
checked against provenance in the historical CC run
`run_20261014_224719_348455_candidate_clustering`.

All **173/173** points passed the unchanged `revalidate` / `validate_vertices`
logic: in-domain, outside union, three distinct active original regions, triple
distance residual <=0.001 px, fourth-site margin >0.001 px. GSD is the source's
**assumed 0.1 m/px**. All filtering distances use `(x_m,y_m)/gsd`.

The full source and historical CC run directories, image and NMS config are hashed
before and after the experiment. All hashes match. CC is rerun on exactly the
same validated records and reproduces **every historical assignment**, not just counts.

## Priority, suppression and complexity

Rank candidates by ascending residual. To make "effectively tied" deterministic,
sort residuals and form tiers anchored at the lowest unassigned residual. Include
successive residuals within an absolute **1e-6 px** of that anchor, converting
the tolerance to metres with GSD. Within each tier, prefer larger fourth-site
margin, then smaller original index. Tiers never extend by transitive tie chains.
Zero tie tolerance is also supported by the reusable function (exact ties only).

This is an **experimental geometric heuristic**, not a quality function prescribed
by the manuscript. Source residuals range from approximately **5.00e-9 to 6.84e-7 px**:
all fall within one tier at the configured tolerance. Therefore this particular
run orders primarily by fourth-site margin, then ID. This choice is disclosed
rather than treating tiny floating-point residual differences as meaningful quality.
It has not been calibrated against repeatability or localization ground truth.

Greedily retain the first remaining candidate and suppress every unprocessed
candidate at distance **strictly less than tau_s**. Equality remains eligible.
Only direct neighbors of retained points are suppressed; a suppressed point does
not propagate suppression. Each removed point records `suppressed_by_index` and
`suppression_distance_px`; the first retained suppressor owns that assignment.
Every original ID appears once in the assignment export.

Ordering costs O(N log N). Greedy suppression has O(N²) worst-case time and
O(N) working memory, excluding inputs/reports. It uses one-dimensional distance
vectors; it does not allocate an N×N distance matrix. The unchanged CC baseline
does allocate a dense matrix; no memory improvement is claimed for that baseline.

## Measured threshold comparison

All rows use 173 valid input candidates. Suppressed counts are `173 - retained`.

| tau_s px | CC retained | NMS retained | NMS suppressed | NMS reduction % | NMS min spacing px | NMS mean NN px |
|---|---|---|---|---|---|---|
| 20 | 122 | 126 | 47 | 27.17 | 20.143 | 45.503 |
| 40 | 88 | 102 | 71 | 41.04 | 40.072 | 57.643 |
| 60 | 40 | 70 | 103 | 59.54 | 60.558 | 83.811 |
| 120 | 7 | 34 | 139 | 80.35 | 120.309 | 144.856 |

## Primary comparison: 60 px

| Metric | CC + medoid | Spatial NMS |
|---|---|---|
| Original / valid candidates | 173 / 173 | 173 / 173 |
| Retained | 40 | 70 |
| Removed / suppressed | 133 | 103 |
| Reduction | 76.88% | 59.54% |
| Minimum pairwise distance | 67.261 px | 60.558 px |
| Mean nearest-neighbor distance | 107.721 px | 83.811 px |
| Filtering runtime, median | 1.421 ms | 1.066 ms |
| Occupied 4×4 image tiles | 16/16 | 16/16 |
| Mean raw-to-nearest-retained distance | 47.069 px | 20.450 px |
| P95 raw-to-nearest-retained distance | 118.005 px | 53.203 px |
| Maximum raw-to-nearest-retained distance | 181.318 px | 59.509 px |

Spatial coverage is defined descriptively: occupied equal image tiles and distances
from **every raw valid candidate**, including retained ones, to its nearest retained
point. This is not area coverage or localization accuracy. Raw-to-nearest-retained
distance is different from distance to the assigned CC medoid; a different medoid
can be nearer. The coarse grid alone cannot distinguish the methods at 60 px.

Fourteen CC components contain multiple NMS-retained points. For example, CC
cluster 10 has **35 members**, diameter **356.091 px**, and retains only medoid
**67**. NMS retains **11 original points** from that component:
`[35,41,51,57,58,64,69,80,89,91,102]`. They still satisfy pairwise spacing >=60 px.
CC joins nearby links transitively across the component; NMS keeps separated
points along that chain. The full per-component list is in the run report/JSON.

Timing uses **3 warmups + 31 repetitions** per method/threshold, alternating
method order across thresholds. Median/min/P95 and all samples are exported.
It includes filtering, priority ordering and each implementation's input checks;
it excludes geometric validation, metrics, plotting, imports and disk I/O.
These are machine-specific microbenchmarks on 173 points, not end-to-end runtimes
or evidence of general speed superiority. Input checks differ between methods.

## Output paths

Run root, relative to repository root:

`experiments/algorithm_1/testing/phase_05_candidates/runs/run_20261015_091928_189797_spatial_nms/`

Every link below resolves to the exact file within that run.

| tau_s | RGB figure | Retained original-coordinate GeoJSON | Full assignments / metrics |
|---|---|---|---|
| 20 px | [nms_tau_20px.png](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/figures/nms_tau_20px.png) | [nms_tau_20px.geojson](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/geometry/nms_tau_20px.geojson) | [nms_tau_20px.json](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/metrics/nms_tau_20px.json) |
| 40 px | [nms_tau_40px.png](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/figures/nms_tau_40px.png) | [nms_tau_40px.geojson](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/geometry/nms_tau_40px.geojson) | [nms_tau_40px.json](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/metrics/nms_tau_40px.json) |
| 60 px | [nms_tau_60px.png](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/figures/nms_tau_60px.png) | [nms_tau_60px.geojson](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/geometry/nms_tau_60px.geojson) | [nms_tau_60px.json](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/metrics/nms_tau_60px.json) |
| 120 px | [nms_tau_120px.png](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/figures/nms_tau_120px.png) | [nms_tau_120px.geojson](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/geometry/nms_tau_120px.geojson) | [nms_tau_120px.json](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/metrics/nms_tau_120px.json) |

- [Four-threshold comparison](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/figures/nms_comparison.png).
- [CC vs NMS at 60 px](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/figures/cc_medoid_vs_nms_60px.png).
- [Run report](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/summary.md).
- [Comparison CSV](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/metrics/comparison.csv),
  [summary and source/history hashes](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/metrics/summary.json),
  [reload/export audit](../../testing/phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/metrics/export_validation.json).

GeoJSON preserves metre coordinates, original `index`, original `active_region_ids`,
validity and geometry metadata. Each threshold's CSV/JSON includes every raw valid
candidate and its retain/suppress decision; no information is silently dropped.
The future Phase 06 consumer would need to explicitly select the NMS source;
this task does not modify or run Phase 06.

## Validation and limits

- Focused Phase 05 suite: **41 passed**, evidence `experiments/regression/runs/run_ecbd9568b0/`.
- Repository + Phase 05 suite: **347 passed, 8 warnings**, evidence `experiments/regression/runs/run_b5c05665d1/`.
- Tests cover strict threshold equality, pairwise separation, coordinates/IDs,
  deterministic order, empty/singleton/coincident cases, metre/pixel conversion,
  residual tiers and margin/ID ties, first retained suppression owners, complete
  accounting, invalid records/parameters and duplicate IDs. The 50–50–100 px
  chain retains both endpoints at tau_s=60 px while CC keeps its middle medoid.
- The source/history test revalidates real geometry and checks hashes; it skips
  explicitly when ignored local historical artifacts are unavailable.
- All saved GeoJSON files were reloaded: original coordinates/region IDs, counts,
  complete assignment IDs, separation and suppression ownership passed at all
  thresholds. Historical source and output hashes remain unchanged.
- Figures use identical lower-left (0,0), x-right/y-up pixel axes, original RGB,
  gray raw points, green/white retained points and red suppressed crosses.
  Four-threshold overview, 60 px individual panel and side-by-side figures were inspected.

The geometric priority and its tolerance need independent evaluation. NMS is
greedy, not globally optimal. The source has the documented **1158 unlabeled
canopy pixels** and assumed GSD; neither is repaired here. Retaining more points
or covering raw candidates more densely does **not** establish improved candidate
repeatability or localization accuracy. No W_geom, W_app, S, descriptor matching,
ground-truth evaluation or further Phase 06 work is performed.
