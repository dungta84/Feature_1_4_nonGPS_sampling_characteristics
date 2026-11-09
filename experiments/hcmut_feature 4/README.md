# HCMUT Feature 4 — full-reference GVD, descriptors and evaluation

**2026-10-26 workspace cleanup:** the retired per-gallery experiment
`experiments/hcmut_v2_feature4/` has been removed. Its historical runs are
[archived here](../reorganization/runs/retired_hcmut_v2_feature4_20261026/historical_runs/).
The current query pipeline imports the byte-preserved preprocessing helpers
from `src/compat/`; their original source hashes remain in `src/compat/provenance.json`.

**2026-11-02:** [Feature 4 vs DenseUAV on the 112 queries, R/τs and drop-zero ablation](docs/comparison_denseuav_20261102/README.md).

**Reference candidate filtering:** [method, commands and verified result](docs/reference_filter.md).
Saved filter outputs are named `tau_010px`, `tau_020px`, `tau_040px` and
`tau_080px` under `outputs/reference_candidate_filter/`; historical test outputs
use `tests_tau_*`. See the [current-name index](docs/reference_filter.md#current-output-names--2026-10-26).
The added step selects original CC medoids from the complete M1 vertex set at
`tau_s=80px` (16m), before descriptor support. Code/config/tests stay in this
project; each execution has a fresh `outputs/reference_candidate_filter/run_<id>/`.
The existing M1/M2/M3 bundles remain unchanged; this step produces selection
counts and figures without rerunning descriptors, matching or query evaluation.
Verified 2026-10-25: **4,408 -> 6 candidates**, reduction **99.864%**; the largest
connected component contains 4,393 points. **350 tests passed**. See the linked
report for before/after images and the measured long-chain behavior.

Additional run, 2026-10-25: **tau_s=20px (4m): 4,408 -> 2,124 candidates**,
reduction **51.815%**, largest component **27 points**; **350 tests passed**.
Use `run --config 'experiments/hcmut_feature 4/configs/reference_filter_tau20.json'`;
the [filter report](docs/reference_filter.md#additional-run-tau_s20-px--2026-10-25)
compares both thresholds and links the new figures. The original 80px config
and all prior runs are preserved.

**2026-10-23:** [M3 completion and failure diagnosis](docs/milestone_3_completion.md):
112/112 predictions frozen; candidate-proxy Success@10/20/50 m = 1/112, 2/112,
9/112. M3 acceptance: 123 tests passed; repository regression: 595 passed.
Corrected query centers, DenseUAV comparison and M4 remain deferred.

Milestone 1 builds a **single global compact-set family and a numerical GVD
candidate set** over the 2025 reference extent. Milestone 2 constructs the
full-reference descriptor database and independent query predictions. Milestone
3 evaluates the matched candidate-position proxy on the existing 112 queries.
The reference does not use independent gallery GVDs. DenseUAV comparison and
Milestone 4 remain deferred. The original M1-only description below applies to
that frozen stage, not to the subsequent M2/M3 outputs.

Read [source audit](docs/source_audit.md), the five roadmap documents, and the
run's config/verification files before interpreting its geometry.

## Analysis domain and limits

Original R is 24,708 x 29,878 RGB pixels with native EPSG:4326 geotags. Its hash
and geotags are independently checked against the source inventory. Existing
lossless tiled RGB and reviewed native validity mask are read only.

The frozen analysis raster is **UTM EPSG:32648 at 0.20m/pixel**, 3,188 x 3,847
pixels, spanning the full projected R extent. Rasterio reads source windows onto
this one lattice. Output pixels need >=99% reviewed valid support. Invalid pixels
are white during unchanged Lab/Otsu segmentation; their watershed labels are
then zeroed. This is recorded because white invalid pixels can affect the Otsu
threshold. Segmentation is vegetation-oriented, not surveyed object semantics.

The entire analysis image is segmented once with existing Lab/Otsu crowns.
Original watershed labels are globally separated before bounded per-object
contour extraction; complete objects and parent IDs survive I/O boundaries.
Contours match the existing full-image extraction on tested controls. GVD sites
are their unchanged convex hulls; overlaps remain. Every nearest-site search and
vertex validation uses this **same complete global site universe**.

Grid steps are 2, 1 and 0.5 analysis pixels. Original nearest-set ownership,
junction seeding and continuous refinement are reused. No centroid replacement,
local-neighbor cutoff or independently computed tile diagram is used. Raw seed
attempts, invalid/singular/higher-order detections, duplicates and retained
strict order-three vertices are accounted for separately. Dedup tolerance is
0.001 analysis pixel for the same active triple. There is **no spatial tau_s
clustering** in this milestone.

This is full **spatial** analysis at a declared lower resolution, not native-R
segmentation or exhaustive mathematical vertex enumeration. Small/degenerate
cells can be missed by the sampled search. Mask edge support is conservatively
excluded. Higher-order ties are diagnostic ambiguities; prescribed-boundary
pairwise candidates are not implemented. Global GVD vertex completeness remains
unverified. Do not describe this as an exact/native-resolution GVD.

## Commands and isolation

Run from the repository root in PowerShell. `run.ps1` configures all process-local
temp, bytecode, pytest, matplotlib, GDAL and library caches inside this project
and restores the caller environment on exit. Python runs with `-B`; no
sys.path/PYTHONPATH modifications are used. Namespace packages are invoked by a
quoted `-m` string so the required directory name retains its space.

Two EXISTING interpreters are read-only dependencies:

- `.venv312/Scripts/python.exe`: existing Feature 4/CGAL, NumPy, SciPy, skimage.
- `../Dataset/.hcmut_eval_v2_cache/venv/Scripts/python.exe`: existing rasterio,
  pyproj and geographic preprocessing dependencies, called in a subprocess.

Nothing is installed and neither environment is modified. Dataset `prepare_dataset`
entrypoints are never invoked because they write dataset outputs. New JSON/NPY
exchange and every output live under `outputs/milestone_1/`.

```powershell
& '.\experiments\hcmut_feature 4\scripts\run.ps1' validate
& '.\experiments\hcmut_feature 4\scripts\run.ps1' test
```

Validation prints a fresh report path. Supply that path to preparation:

```powershell
& '.\experiments\hcmut_feature 4\scripts\run.ps1' prepare --validation 'experiments/hcmut_feature 4/outputs/milestone_1/metadata/validation_1f880f9ae2/reference_validation.json'
```

Preparation prints a fresh cache path. The already prepared reference is reusable:

```powershell
& '.\experiments\hcmut_feature 4\scripts\run.ps1' pilot --prepared 'experiments/hcmut_feature 4/outputs/milestone_1/cache/preparation_b005fdb415'
```

Inspect the pilot verification/figures before full processing. Full execution
requires a passed pilot with the same source and config:

```powershell
& '.\experiments\hcmut_feature 4\scripts\run.ps1' full --prepared 'experiments/hcmut_feature 4/outputs/milestone_1/cache/preparation_b005fdb415' --pilot-proof 'experiments/hcmut_feature 4/outputs/milestone_1/diagnostics/pilot_c41009d442/verification.json'
```

Every data/test command creates a fresh run ID. Existing paths are never
overwritten. To reproduce on another checkout, retain the sibling Dataset layout
or explicitly adapt path configuration in a separately reviewed version; do not
overwrite original datasets. Each analysis run freezes source-code hashes and
package versions. Deterministic IDs depend on source hash, analysis frame, ROI,
site triple and refined position; they do not depend on the run directory name.
Timings and compressed-archive metadata can vary across reruns.

## Output layout

Each category has fresh `<run_id>` subdirectories:

| Under `outputs/milestone_1/` | Contents |
|---|---|
| `metadata/` | Original validation, frozen config/frame, source hashes and artifact manifest |
| `cache/` | Prepared global RGB/validity NPY arrays; pytest/library caches |
| `segmentation/` | Complete watershed labels, analysis validity mask, Otsu policy |
| `compact_sets/` | Original separated regions, hull sites in local/UTM metres, site records |
| `gvd/` | Sampled nearest-set ownership grids and seed/refinement pass diagnostics |
| `vertices/` | All raw attempts, retained unique vertices, rejected/duplicate records |
| `geo/` | Retained vertices with native R pixel-edge, lon/lat and EPSG:32648 coordinates |
| `figures/` | RGB/segmentation/hull/cell/distance overviews, retained/rejected details |
| `diagnostics/` | Verification, row-batch seam checks, test JUnit XML |
| `logs/`, `tmp/` | Progress, test logs and isolated temporary files |

Geometry files named `*_analysis_m.geojson` use local lower-left metres, not
geographic GeoJSON. `hull_sites_utm.geojson` explicitly identifies EPSG:32648
projected coordinates; this is GeoJSON-style geometry, not RFC7946 lon/lat.
CSV vertex distances are in metres. `x_px,y_px` are native original-R continuous
upper-left pixel-edge coordinates. Array pixel centers are `(col+.5,row+.5)`.
Absent fourth sites use blank/null values, never a fabricated finite distance.

Geographic mapping is analysis pixel -> UTM affine -> pyproj lon/lat -> native
R inverse affine. Round trips and 393 known reference gallery centers are checked.
This is coordinate arithmetic verification, not proof of surveyed map accuracy.

## Validation scope

Tests cover an analytical three-set vertex, fourth-site margin, four-way ties,
nonconvex set distance versus centroid distance, deterministic IDs/dedup,
invalid-domain rejection, complete objects crossing I/O boundaries, direct
global nearest-site checks around row-batch seams, both coordinate axes and
native/UTM round trips, and output isolation. Existing numerical/CGAL regression
controls run with all temporary outputs redirected here.

The first test run exposed tiny floating point differences when composing ROI
offsets after metre conversion. The implementation now composes offsets on the
exact half-pixel contour lattice BEFORE scaling, matching whole-image hulls.
The corrected run `tests_ff0ac4af76` passed 17/17 checks in 6.21 seconds. The
failed run is preserved for audit; no tolerance was relaxed to hide it.

Pilot `pilot_c41009d442` passed with 111 sites, 579 raw seed attempts and 189
retained vertices. Of 390 non-retained records, 379 were repeated numerical
discoveries and 11 failed exact-hull-distance validation. Peak working set was
328,994,816 bytes and run time was 18.516s. Its 420 row-batch seam checks passed;
native/map round-trip max discrepancy was 3.38e-9m. Figures were visually
inspected before full execution. Pilot sites are ROI-specific and are not
substituted for globally segmented full-reference sites.

## Completed full-reference analysis

The original process completed `full_867dd819c5`, including the 0.5-pixel pass,
before continuation. Process/log inspection found no active extraction process;
the continuation reused all full-run outputs without repeating segmentation or
grid search. The analysis is global at **0.20 m/pixel**, not native-resolution or
mathematically exhaustive GVD enumeration.

| Measurement | Result |
|---|---:|
| Global compact hull sets | 2,347 |
| Raw seed/refinement attempts across 2 / 1 / 0.5 px grids | 14,138 |
| Unique retained strict order-three vertices | 4,408 |
| Repeated numerical discoveries | 8,907 |
| Other rejected attempts | 823 |
| Full run time / main-process peak working set | 521.398 s / 2.118 GiB |
| Valid analysis area | 272,786.96 m2 |
| Maximum retained equal-distance residual / tolerance | 1.508e-13 m / 2e-4 m |
| Maximum native-R/UTM round-trip discrepancy | 3.492e-9 m |

Continuation validation `tests_03ea8c183f` passed **26/26** tests in 32.03 s,
including independent all-site validation and coordinate checks for every
retained vertex. All 30 frozen artifact hashes and the original source hash
passed. The small coordinate round-trip error measures arithmetic consistency,
not surveyed geographic accuracy.

- [Completion report](outputs/milestone_1/diagnostics/completion_ebe6edcee1/completion_report.md)
- [Machine-readable completion checks](outputs/milestone_1/diagnostics/completion_ebe6edcee1/completion.json)
- [Frozen full-run manifest](outputs/milestone_1/metadata/full_867dd819c5/manifest.json)
- [Raw attempts](outputs/milestone_1/vertices/full_867dd819c5/raw_detections.csv),
  [rejected/duplicate records](outputs/milestone_1/vertices/full_867dd819c5/rejected_candidates.csv),
  [retained vertices](outputs/milestone_1/vertices/full_867dd819c5/retained_vertices.csv)
- [Retained UTM/native-R coordinates](outputs/milestone_1/geo/full_867dd819c5/retained_vertices_utm.csv)
- [Full-region vertex overview](outputs/milestone_1/figures/full_867dd819c5/reference_vertices_overview.png)
- [Nearest-set cells within the valid domain](outputs/milestone_1/figures/completion_ebe6edcee1/gvd_cells_valid_domain.png)
- [Full-region and zoomed figures](outputs/milestone_1/figures/full_867dd819c5/)
- [Test results](outputs/milestone_1/diagnostics/tests_03ea8c183f/pytest.xml)

Recheck the completed run without recomputing geometry, from the repository root:

```powershell
& '.\experiments\hcmut_feature 4\scripts\inspect_completed.ps1' -RunId full_867dd819c5 -TestRunId tests_03ea8c183f
& '.\experiments\hcmut_feature 4\scripts\run.ps1' test
```

Each audit creates a fresh report and masked overview from cached data. The
earlier `full --prepared ...` command is an optional fresh reproduction, not a
required continuation step.

Finite-grid discovery can miss small cells and degenerate vertices; grid
agreement is not a completeness certificate. Higher-order detections are
exported separately from retained strict order-three vertices. Conservative
validity resampling excludes edge pixels; global Otsu sees invalid white padding
before masking. Convex hulls can overlap, and boundary-constrained pairwise
vertices are not implemented. See the completion report for all limitations.

No Milestone 2 task is automatically started. No commit or push is performed.

## Milestone 2 — authorized 2026-10-21

The owner subsequently authorized M2. The M1 runs and extraction sources remain
unchanged. See [the frozen M2 specification](docs/milestone_2_specification.md)
and [configuration](configs/m2_descriptor.json). M3 remains outside this scope.

New adapters are `src/m2_io.py`, `m2_reference.py`, `m2_query.py` and
`m2_verification.py`. Query extraction calls the existing
`experiments.algo_1.run_pipeline.run_pipeline` directly, with all output paths
inside this project. Descriptor and weighted matching kernels are imported
unchanged from `experiments/algo_1/`. No original dataset/experiment is copied,
regenerated or modified, and no previous per-gallery database is substituted.

The full-R database is
`outputs/m2_reference_db/run_0bdfeb70d2/`: **3,483 descriptors** from all 4,408
M1 vertices, with 925 documented exclusions (908 invalid sampled support,
17 insufficient image support). R=80 working pixels =16m on the reference;
two raw 64D blocks, no normalization; weights 1 and .5. Reference spatial
clustering is not applied; the existing query pipeline uses tau_s=80px.

The dataset is used directly at the sibling
`Dataset/HCMUT_DenseUAV_Eval_V2/`. The first three sorted query paths were
reserved as development before decoding pixels: Map_1/DJI_0008.JPG,
Map_1/DJI_0041.JPG and Map_1/DJI_0048.JPG. No query metadata CSV, GPS, ground
truth or DenseUAV predictions are used. Without independent metric GSD and
grid-north heading, matches are **pixel-frame retrieval diagnostics only**;
`estimated_query_center_utm` remains null. Optional declared independent
calibration is supported and the conditional planar center model is tested.

Commands from repository root (each creates a fresh output directory):

```powershell
# Optional fresh reference extraction; the existing database is already complete.
& '.\experiments\hcmut_feature 4\scripts\run_m2.ps1' build

# One development image, using the existing reference database.
& '.\experiments\hcmut_feature 4\scripts\run_m2.ps1' pilot --database 'experiments/hcmut_feature 4/outputs/m2_reference_db/run_0bdfeb70d2' --limit 1

# Three-image development pilot, reusing the already completed first image.
& '.\experiments\hcmut_feature 4\scripts\run_m2.ps1' pilot --database 'experiments/hcmut_feature 4/outputs/m2_reference_db/run_0bdfeb70d2' --reuse 'experiments/hcmut_feature 4/outputs/m2_queries/run_65e0963602'
```

All M2 logs, pytest caches and temporary files use `outputs/m2_*` here. The
first batch attempt `m2_queries/run_346a3c7e75` stopped before recomputation
because a Windows extended-path prefix was rejected by the containment guard.
The adapter now uses the existing canonical-path helper before containment;
the incomplete attempt and all original valid artifacts are preserved.
Reuse records adapter source-hash changes explicitly. Descriptor/reference,
geometry, preprocessing kernels and config remain strict hash prerequisites;
changed artifact bytes are always rejected. No scientific tolerance was relaxed.

Completed three-query pilot:
[predictions](outputs/m2_queries/run_47fcaf6ed1/predictions.csv),
[verification](outputs/m2_verification/run_fd8fea1ddc/verification.json),
[108-test log](outputs/m2_tests/run_e61f27101d/pytest.log).
Read [the M2 completion report](docs/milestone_2_completion.md) for per-query
counts, timing/RAM, the preserved adapter failure, CC chaining behavior and
scientific limitations. Usable query descriptors were 1/3/2; all three outputs
are candidate retrieval only, with no real query-center estimate.

```powershell
& '.\experiments\hcmut_feature 4\scripts\run_m2.ps1' verify --database 'experiments/hcmut_feature 4/outputs/m2_reference_db/run_0bdfeb70d2' --pilot 'experiments/hcmut_feature 4/outputs/m2_queries/run_47fcaf6ed1'
& '.\experiments\hcmut_feature 4\scripts\run_m2.ps1' test --database 'experiments/hcmut_feature 4/outputs/m2_reference_db/run_0bdfeb70d2' --pilot 'experiments/hcmut_feature 4/outputs/m2_queries/run_47fcaf6ed1'
```

### Confirmed candidate-position output contract

The owner confirmed existing query ground truth is sufficient for later
evaluation and approved the three development queries. M2 now explicitly exports
`predicted_candidate_position` in EPSG:32648 and `estimated_query_center=null`
when geometry is unknown. Any later candidate-to-GT error is a **proxy
localization error**, not a corrected query-center error. GT is not read here.

Latest [prediction CSV](outputs/m2_queries/run_99b82bc2cd/predictions.csv),
[JSONL](outputs/m2_queries/run_99b82bc2cd/predictions.jsonl) and
[output schema](outputs/m2_queries/run_99b82bc2cd/prediction_schema.json) reuse all
three cached pipelines without repeating extraction. See
[the clarification/reproduction note](docs/milestone_2_proxy_contract.md).
Previous runs remain intact; M3 has not started.
The clarified schema passed [114 tests](outputs/m2_tests/run_f1e25cb788/pytest.log).

## Milestone 3 — completed proxy benchmark, 2026-10-23

The [completion report](docs/milestone_3_completion.md) supersedes the earlier
dated "M3 has not started" notes above. The new run preserves all M1/M2 and
interrupted M3 outputs, reuses 48 checked pipelines and extracts 64 missing
queries. No geometry/descriptor/matching kernel or parameter was changed.

- [Frozen predictions](outputs/m3_benchmark/run_372ec41a86/frozen_predictions/predictions.csv)
- [Evaluation report](outputs/m3_evaluation/run_4ccc0e4afe/report.md),
  [metrics](outputs/m3_evaluation/run_4ccc0e4afe/metrics.json),
  [per-query errors](outputs/m3_evaluation/run_4ccc0e4afe/per_query.csv)
- [Reference coverage](outputs/m3_evaluation/run_4ccc0e4afe/diagnostics/candidate_coverage.csv)
  and [query geometry](outputs/m3_evaluation/run_4ccc0e4afe/diagnostics/query_geometry.csv)
- [Reproduction, runtime and validation contract](docs/milestone_3_reproduction.md)

All-query median/P90 proxy error is 179.430/410.464 m. The 5/112 explicit
failures are four exact descriptor ambiguities and one query with no supported
descriptor; the all-query mean is infinity under the declared failure policy.
Conditional on 107 finite predictions, mean/median/P90 is
197.452/174.093/369.706 m. These are candidate-to-GT errors, not recovered
query-center accuracy. Nearby eligible reference positions exist within 20 m
for all 112 GT locations, so availability alone does not explain the poor
matching outcome.

```powershell
& '.\experiments\hcmut_feature 4\scripts\run_m3.ps1' infer --run 'experiments/hcmut_feature 4/outputs/m3_benchmark/run_372ec41a86'
& '.\experiments\hcmut_feature 4\scripts\run_m3.ps1' evaluate --run 'experiments/hcmut_feature 4/outputs/m3_benchmark/run_372ec41a86'
& '.\experiments\hcmut_feature 4\scripts\run_m3.ps1' test --run 'experiments/hcmut_feature 4/outputs/m3_benchmark/run_372ec41a86' --evaluation 'experiments/hcmut_feature 4/outputs/m3_evaluation/run_4ccc0e4afe'
```

The completed inference command audits the frozen bundle without extraction.
Evaluation/tests create fresh directories. M3 preserves inherited TEMP/TMP and
import paths, using explicit output/cache paths instead of M1's historical
launcher isolation requirement. Generated outputs remain ignored; source-byte
line endings are preserved by this project's `.gitattributes`.

## tau_s reference-filter ablation benchmark — 2026-10-25

A four-point tau_s ablation study connects the reference_candidate_filter step
to the localization pipeline. Each filtered M2 reference DB is built from the
corresponding filter run and fed to M3. All 112 queries are re-evaluated at each
threshold; benchmark results are aggregated in `outputs/benchmark_results/`.

| tau_s (px) | tau_s (m) | Ref. candidates (M1) | Descriptors | M2 DB run |
|---|---|---|---|---|
| 0 (no filter) | — | 4,408 | 3,483 | `run_0bdfeb70d2` |
| 10 | 2.0 | 3,341 | 2,649 | `run_32b48ba763` |
| 20 | 4.0 | 2,124 | 1,667 | `run_bd4485cab0` |
| 40 | 8.0 | 505 | 386 | `run_3a073f44ca` |

Each filtered DB is built with `milestone2.py build_filtered --filter-run <path>`.
M3 inference uses `--protocol configs/m3_protocol_tau{10,20,40}.json`; evaluation
is unchanged. Benchmark results (per_query.csv, summary.csv, tau_ablation.csv,
config.json, report.md, figures/) are written by `milestone_benchmark.py export`.

```powershell
# Reproduce a filtered M2 build (tau_s=20px example):
& '.\.venv312\Scripts\python.exe' -B -m 'experiments.hcmut_feature 4.scripts.milestone2' build_filtered `
    --filter-run 'experiments/hcmut_feature 4/outputs/reference_candidate_filter/tau_020px'

# Reproduce M3 inference for the filtered DB:
& '.\.venv312\Scripts\python.exe' -B -m 'experiments.hcmut_feature 4.scripts.milestone3' infer `
    --protocol 'experiments/hcmut_feature 4/configs/m3_protocol_tau20.json'
```

Outputs (filter runs, M2 filtered DBs, M3 benchmark/evaluation runs and
`benchmark_results/`) are gitignored. New source/config/test files are tracked.
See [docs/reference_filter.md](docs/reference_filter.md) for filter-run statistics.
