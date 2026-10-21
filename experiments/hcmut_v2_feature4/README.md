# Feature 4 HCMUT V2: executable exploratory localization benchmark

Implemented 2026-10-21. Phase 2 converts original gallery pixel coordinates
into EPSG:32648 metres. Phase 3 adds explicit query preprocessing geometry,
non-position metadata inspection, and offline reference descriptors. The
experiment uses the existing external dataset directly. Phase 4 now processes
all 112 original queries against the saved 393-gallery database, freezes
predictions before scoring, and reports the results below. Calibration remains
assumed; these are exploratory results, not validated flight accuracy.

## Files and interfaces

| File | Interface |
|---|---|
| `georeference.py` | `PixelUTMTransform`, `flip_vertical`; float64 point/batch conversion and inverse affine |
| `gallery_index.py` | `GalleryIndex.load`, `GalleryRecord`, ID-based candidate conversion, provenance and JSON-compatible sidecar export |
| `validate.py` | Validation of all 393 V2 records, centers/corners/round trips and overlapping frames; fresh run output |
| `tests/test_georeference.py` | Analytic coordinate, general affine, pixel-center and invalid-input tests |
| `tests/test_gallery_index.py` | Metadata rejection, source preservation, adjacent frames and mandatory real-data tests |
| `.gitignore` | Keeps generated `runs/` outputs out of Git |

The layout follows the requested small experiment structure. Pytest artifacts
use `experiments/regression/runs/` through the repository's required test runner;
the standalone validation writes under this experiment's `runs/`.
Existing Feature 4 code and both datasets remain unchanged. No new dependency
is needed: NumPy, Pillow and Shapely are already installed in `.venv312`.

## Coordinate contract

- Upper-left coordinates `(u,v)` are continuous pixel-edge coordinates:
  origin at the upper-left corner, u right, v down.
- Feature 4 coordinates `(x,y)` are continuous pixel-edge coordinates:
  origin at the lower-left corner, x right, y up.
- Conversion between frames is `(u,v)=(x,H-y)`, using H, not H-1.
- Array pixel `[row,col]` has center UL=`(col+.5,row+.5)` and
  LL=`(col+.5,H-row-.5)`. Image center is `(W/2,H/2)`.
- The conversion methods add no half-pixel offset, perform no rounding or
  clipping, and accept boundaries or out-of-image estimates.
- A point has shape `(2,)`; batches have shape `(...,2)`, including empty `(0,2)`.
  Output is float64 and preserves shape/order without changing input arrays.

The authoritative transform is `output_transform_json` from `gallery.csv`.
Coefficients use **Affine/Rasterio order** `[a,b,c,d,e,f]`, not GDAL's six-value
geotransform order:

```text
E = a*u + b*v + c
N = d*u + e*v + f
```

The general affine class supports rotation, shear and unequal scales. Inverse
conversion subtracts the map origin before applying the inverse linear matrix.
The inverse six coefficients are also available as `inverse_affine`.

Actual V2 metadata agrees with the nominal formula for 512x512, 100x100m crops:

```text
E = E_center + (u-256)*0.1953125
N = N_center - (v-256)*0.1953125
```

These constants are verification expectations, not a replacement for the loaded
affine. The index also accepts consistent non-V2 image sizes/affines when its
expected record count is explicitly changed. Its scalar `pixel_size_m` field
must agree with both axes. Supported orientation metadata is `UTM grid north-up`
or explicit `affine`; a claimed north-up frame must have positive east and
negative north pixel steps and zero off-diagonal coefficients.

Only already projected **EPSG:32648** gallery records are accepted. The native
orthomosaic's EPSG:4326 transform is a different frame and is not reprojected by
this phase. No geographic coordinates are derived from query GPS.

## Gallery index and future runner integration

Run from the repository root using the verified Python environment:

```python
import numpy as np
from experiments.hcmut_v2_feature4.gallery_index import GalleryIndex

index = GalleryIndex.load()  # default sibling Dataset/HCMUT_DenseUAV_Eval_V2
gallery_id = "g_E681320_N1191100"
record = index[gallery_id]

upper_left_utm = record.transform.upper_left_to_utm([256, 256])
upper_left_pixels = record.transform.utm_to_upper_left(upper_left_utm)

# centers_px from Feature 4 descriptors are LOWER-LEFT coordinates.
centers_px = np.array([[123.25, 456.75], [256, 256]], dtype=np.float64)
positions_utm = index.candidates_to_utm(gallery_id, centers_px)
restored_centers = index.utm_to_candidates(gallery_id, positions_utm)

# Equivalent single-gallery interfaces:
position = record.feature4_to_utm([123.25, 456.75])
restored = record.utm_to_feature4(position)
```

For another checkout or dataset location, pass `GalleryIndex.load(dataset_root)`.
Retain `(gallery_id, local_candidate_id)` with each transformed row. Row order
and distinct gallery IDs are preserved; this phase performs no candidate
deduplication or reference selection. There is no descriptor database here.

The future runner may convert a prediction's `reference_px_upper_left` with
`upper_left_to_utm`, or its `reference_px_lower_left` with `feature4_to_utm`.
Keep matched-candidate and predicted-image-center fields separate. This adapter
does not fix or validate the current center estimator's scale/heading assumptions.
Resized/cropped/rotated reference coordinates must first be mapped back into
the original gallery frame or accompanied by a correctly composed affine.

Each record retains dimensions, center, bounds, WKT footprint, CRS, forward and
inverse affines, CSV row number, and **every original CSV field**. Source raster,
native offsets, coverage, resampling and image hashes remain available through
`source_metadata`. `index.as_dict()` exports these to a separate sidecar without
changing the existing pixel descriptor database schema.

Loading checks every record, unique IDs, finite/invertible transforms, affine
center/corners against footprint/bounds, footprint dimensions, pixel scale,
orientation, contained existing image paths, and RGB PNG header dimensions.
Errors include the offending CSV row and gallery ID; records are never silently
skipped. The loader records and rechecks the CSV SHA-256. It preserves image
hash metadata but does not recompute every image hash or decode every PNG pixel.

## Tests and complete V2 validation

```powershell
.venv312/Scripts/python.exe -B experiments/run_tests.py experiments/hcmut_v2_feature4/tests
.venv312/Scripts/python.exe -B -m experiments.hcmut_v2_feature4.validate
```

The validation CLI accepts `--dataset-root <path>` and creates a new
`runs/run_phase2_<unique-id>/` with `gallery_index.json` and `validation.json`.
It never writes into the dataset and never overwrites a previous run.
For real-data tests at another location, set `HCMUT_V2_DATASET_ROOT` before
running the test command. Missing/malformed real data fails rather than skips.

Verification on 2026-10-21:

- **56 tests passed**, zero failures/errors/skips, pytest time 0.77s.
  [Execution record](../regression/runs/run_c05b28b97a/metrics/execution.json).
- **393/393 galleries passed**, including image headers, unique IDs, dimensions,
  finite/invertible affines, CRS, centers, corners, both origins and round trips.
- **731 adjacent 20m gallery pairs passed** shared-location consistency checks.
- Maximum observed center, sampled round-trip and overlap discrepancies: **0**.
  Absolute acceptance tolerances: `1e-8 m` and `1e-8 px`, with `rtol=0`.
  These tolerances measure coordinate arithmetic, not physical map accuracy.
- [Validation report](runs/run_phase2_b03c23d584/validation.json) and
  [georeferenced index](runs/run_phase2_b03c23d584/gallery_index.json) are local,
  ignored outputs. There were no metadata inconsistencies in the supplied V2 data.

For actual gallery `g_E681320_N1191100`:

| Input | EPSG:32648 (E,N) metres | Inverse |
|---|---|---|
| UL center `(256,256)` | `(681320,1191100)` | UL `(256,256)` |
| Feature 4 LL `(123.25,456.75)` | `(681294.072265625,1191139.208984375)` | LL `(123.25,456.75)` |

Overlap example: LL `(256,307.2)` in `g_E681320_N1191100` and LL `(256,204.8)`
in `g_E681320_N1191120` both map to `(681320,1191110)` metres. The 20m grid
shift is 102.4 gallery pixels, so local coordinates differ while global position agrees.

Phase 2 verifies supplied geographic transforms, not surveyed reference accuracy
or cross-date registration. Query GPS remains provisional ground truth for any
later benchmark. The Phase 2 results above are preserved; Phase 3 work follows.

## Phase 3 interfaces and extraction policy

| File | Interface |
|---|---|
| `preprocessing.py` | `estimate_nadir_gsd`, `QueryFrame`, `prepare_rgb`; explicit isotropic scale, centered valid crop, heading and forward/inverse pixel mappings |
| `query_metadata.py` | `inspect_metadata`; whitelist of scale/orientation fields and query image headers; calibration-gap report |
| `prepare_query.py` | CLI for one query requiring explicit source GSD, grid heading, and calibration provenance |
| `features.py` | `FeatureConfig`, `extract_features`; unchanged Feature 4 primitives with compact outputs and rejection accounting |
| `build_reference.py` | `build_reference`; all-gallery offline build, optional manifest-prefix smoke test, CPU workers, source hashes and per-gallery ledgers |
| `reference_database.py` | `load_reference_database`, deterministic `write_npz`; load features without source imagery or re-extraction |
| `verify_reference.py` | Artifact/coordinate validation, aggregate rejection report, optional repeat-run and original-pipeline equivalence checks |

The external `dataset_root` remains
`C:/TuanNghia/Work/IVS/UAVSeg/Dataset/HCMUT_DenseUAV_Eval_V2`.
No dataset copying, regeneration, source writes, training or DenseUAV changes occur.
All actual preprocessing/database/verification outputs go into fresh subdirectories
of `experiments/hcmut_v2_feature4/runs/`. Existing regression tests retain the
repository-mandated `experiments/regression/runs/` artifact location.

Reference parameters are fixed before extraction, retaining the current
`ref_query` defaults **tau_s=60px, R=60px**, 4 rings, 16 sectors, pixel area 1,
and raw unnormalized `S=[W_geom,W_app]` with dimension 128. At the actual gallery
GSD of 0.1953125m/px, both distances are **11.71875m**. This retains the existing
pixel parameters; it does not silently transfer the old example's assumed
0.1m/px or select parameters from HCMUT localization scores.

`extract_features` calls these existing functions directly:

1. `gvd_uav.image_io.segment_rgb`, `SegmentationParams(veg_feature='lab', region_mode='crowns')`.
2. `gvd_uav.canopy_regions.find_canopy_regions`; original parent IDs and each convex hull.
3. `05_candidates.code.hull_distance_candidates.union_candidates`, steps `(2,1,.5)` px;
   `filter_candidates.revalidate` at the existing `.001*GSD` metre tolerance.
4. `filter_candidates.cluster_candidates`, the existing strict-distance CC original-medoid rule.
5. `experiments.algo_1.common.paper_example_fields` on uint8 RGB;
   `06_descriptor.code.descriptor.compute_integral_descriptor` with equal ring edges.
6. Phase 2 `GalleryRecord.feature4_to_utm` for each retained local center.

This is the **existing numerical nearest-hull order-three candidate backend**,
not a certified-complete CGAL GVD. Hull overlaps are handled by that existing
backend; no new region merging or geometry correction is introduced. Watershed
still uses EDT internally; the candidate backend does not. The compact wrapper
omits figures, persisted ownership grids and full-image bin audits. Those are
diagnostic artifacts, not feature-definition changes. Original-pipeline feature
equivalence is checked independently on a real gallery.

Boundary policy remains **disk intersect image**: keep and flag boundary-limited
descriptors. Non-finite, negative or wrong-layout descriptors are rejected with
their source local IDs and error messages. Finite zero vectors are retained and
counted; they are not evidence of successful matching. Empty regions/candidates
and processing exceptions are recorded explicitly per gallery. Numerical seed
rejections are recorded per grid pass, separately from candidates removed by
CC medoid selection. No geographic deduplication or coordinate snapping occurs.

## Scale and orientation contract

`QueryFrame` requires explicit `source_gsd_m_per_px`, `target_gsd_m_per_px` and
`heading_deg`. The source-to-prepared isotropic scale is `s=g_query/g_reference`.
It never stretches a 5472x3078 frame to 512x512. Spatial segmentation parameters
are then evaluated at the target GSD, and the descriptor's support and pixel-area
units match the reference. No area normalization is added to W_geom or W_app.

The heading is **clockwise from UTM grid north to the source image top**.
In upper-left edge coordinates the linear map is:

```text
A = s * [[cos(heading), -sin(heading)],
         [sin(heading),  cos(heading)]]
p_prepared = A * (p_source - source_size/2) + prepared_size/2
```

At +90 degrees the source image top points east. Both image centers map exactly.
Lower-left conversions use `(x,H-y)` on each side, with that frame's height.
The crop is a centered, axis-aligned rectangle inside the rotated source
footprint, using the rotated bounding box's aspect ratio and floored dimensions.
It avoids rotation padding. It is not claimed to maximize retained area.
The transform, actual dimensions, retained area fraction, interpolation and
antialias sigma are saved. Pixel sampling uses bilinear interpolation and
explicit pixel-center/index conversions; point APIs add no half-pixel shift.

`estimate_nadir_gsd` implements
`GSD=height_AGL*active_sensor_width/(focal_length*image_width)`.
It requires actual plane clearance and active sensor width; no default sensor
size is assigned from a camera-model string or 35mm-equivalent focal length.
Its pinhole, near-nadir, flat-plane and square-pixel assumptions are explicit.

### Real query evidence and unresolved calibration

All **112 query image headers** and non-position manifest fields were inspected:
5472x3078, FC3411, focal length 8.38mm, 35mm-equivalent 22mm; relative altitude
89.6-90.2m; heading -162 to 173.7 degrees; gimbal pitch -90 to -89.9 degrees,
roll zero. Focal-plane X/Y resolution and resolution-unit tags are absent.

The dataset does not establish active sensor dimensions, actual AGL, the DJI
yaw's true/magnetic/grid reference, or exact camera-top alignment. EXIF relative
altitude is above takeoff, not necessarily above the photographed roof/terrain.
Consequently, the adapter **does not automatically assign a calibrated GSD or
grid-north orientation** to these images. Its tested query-preparation CLI
requires explicit externally justified values and records their provenance.
No real query RGB preprocessing was executed with invented calibration values.

The [metadata evidence report](runs/run_phase3_metadata_66d18bce96/query_metadata.json)
records these gaps. Its whitelist excludes latitude, longitude, easting and
northing; a test verifies that changing those fields does not change the report.
An eventual metadata-assisted benchmark must be labeled accordingly relative
to DenseUAV's RGB-only baseline. Arbitrary unknown-heading/scale search and its
selection policy are not implemented here.

## Phase 3 database format and Phase 4 loading

A completed reference run contains:

```text
config.json              frozen parameters, mathematical descriptor config, versions, code hashes
gallery_index.json       Phase 2 frames plus full reference metadata/provenance
database.npz             concatenated reference feature arrays, no pickle
galleries/<id>.npz       per-gallery feature shard, including empty successful outcomes
galleries/<id>.json      counts, candidates, seed diagnostics, clustering/descriptor rejections, timings
overlap_duplicates.json  exact same-UTM identity groups; all sources retained
summary.json             global counts/statuses, timings, process peak working sets
manifest.json            completion marker and SHA-256 for every other artifact
```

NPZ members are sorted NPY arrays with fixed ZIP timestamps. Source identities
and data values have deterministic order: gallery manifest order, then retained
local candidate order. Timing metadata and unique run directory names naturally
vary. The descriptor NPZ format has these columns:

| Array | Shape/type | Meaning |
|---|---|---|
| `candidate_ids` | N int64 | Unique global row IDs 0..N-1 for later matching |
| `gallery_ids` | N Unicode | Original gallery identity |
| `local_candidate_ids` | N int64 | Original numerical candidate ID inside that gallery |
| `centers_px` | Nx2 float64 | Original gallery lower-left pixel-edge coordinates |
| `centers_utm` | Nx2 float64 | EPSG:32648 easting/northing in metres |
| `W_geom`, `W_app` | Nx64 float64 each | Raw integral blocks |
| `S` | Nx128 float64 | Exact concatenation of those blocks |
| `boundary_limited` | N bool | Disk support intersects an image edge |

Overlapping galleries may share exact UTM locations but retain separate
`(gallery_id,local_candidate_id)` identities. Nearby locations are not merged.
The loader verifies completion, artifact hashes, shapes, finite float64 values,
raw concatenation, identity uniqueness, and UTM consistency with saved affines.
It does not need the external dataset or recompute reference features.

```python
import json
from pathlib import Path
from experiments.hcmut_v2_feature4.reference_database import load_reference_database

run = Path("experiments/hcmut_v2_feature4/runs/<reference-run>")
arrays, manifest = load_reference_database(run)
config = json.loads((run / "config.json").read_text(encoding="utf-8"))
summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
# Phase 4 must distinguish a smoke subset/processing-error run from a full build.
assert summary["full_v2_gallery_build"] and manifest["gallery_count"] == 393
assert manifest["gallery_processing_errors"] == 0
# Existing weighted matching can later consume arrays["W_geom"], arrays["W_app"],
# arrays["candidate_ids"] and config["descriptor"]. No matching occurs here.
```

## Reproduce Phase 3

From the repository root, the default dataset root uses the existing sibling
dataset. Each data command accepts `--dataset-root <absolute-path>`.

```powershell
.venv312/Scripts/python.exe -B -m experiments.hcmut_v2_feature4.query_metadata
.venv312/Scripts/python.exe -B -m experiments.hcmut_v2_feature4.build_reference --limit 3
.venv312/Scripts/python.exe -B -m experiments.hcmut_v2_feature4.build_reference --workers 8
.venv312/Scripts/python.exe -B -m experiments.hcmut_v2_feature4.verify_reference --reference-run experiments/hcmut_v2_feature4/runs/<full-run> --compare-run experiments/hcmut_v2_feature4/runs/<smoke-run> --compare-original
.venv312/Scripts/python.exe -B experiments/run_tests.py tests experiments/ref_query/tests experiments/algo_1/05_candidates/tests experiments/algo_1/06_descriptor/tests experiments/algo_1/07_matching/tests experiments/algo_1/08_localization/tests experiments/hcmut_v2_feature4/tests
```

Optional single-query preparation needs independently justified GSD and grid
heading; substitute actual calibration values rather than treating these symbols
as defaults:

```text
python -B -m experiments.hcmut_v2_feature4.prepare_query --query-id <id> --source-gsd <metres-per-source-pixel> --grid-heading <clockwise-grid-north-degrees> --calibration-note <source-and-assumptions>
```

`build_reference` supports 1-16 independent CPU workers (default 1). Worker count
does not change parameters or manifest order. A processing exception remains in
the per-gallery ledger and makes the CLI return 2; no gallery is silently removed.
Outputs cannot be redirected outside this experiment's `runs/` or overwrite an
existing run. Source PNG hashes are verified against the gallery manifest before
extraction and rechecked afterwards; source code/manifest hashes are checked
before completion. Peak working sets are reported separately for the parent and
largest worker; they are not a measured aggregate machine peak.

## Phase 3 verification results (2026-10-21)

- Final Phase 2/3 experiment suite: **91 passed**, 3 dependency deprecation
  warnings, 1.86s; [execution record](../regression/runs/run_9f335dba23/metrics/execution.json).
- Existing repository and relevant Feature 4 regression suite plus the then-current
  89 experiment tests: **579 passed**, zero failures/skips, 79.00s;
  [execution record](../regression/runs/run_ce0bbd1886/metrics/execution.json).
  The two subsequently added query-position/calibration guard tests also passed
  [individually](../regression/runs/run_aa48b3944e/metrics/execution.json) and in the
  final 91-test experiment suite. The warnings originate from scikit-image's
  deprecated NumPy shape assignment; existing algorithm code was left intact.
- [Three-gallery smoke run](runs/run_phase3_41146d8c2d/): 3 ready galleries,
  12 valid raw descriptors. The original reference pipeline was independently
  executed on `g_E681320_N1191100`: all four local candidate IDs, centers and
  W_geom/W_app/S arrays were **bitwise equal** to this compact extractor.
  [Equivalence evidence](runs/run_phase3_verification_5319a6fb74/verification.json).
- Real query work in this phase is limited to inspecting 112 headers and
  recording calibration gaps. Query resampling was executed in synthetic tests;
  real queries were not resampled using speculative GSD/heading values.

### Completed full reference build

[Reference run `run_phase3_02b5f4ae9b`](runs/run_phase3_02b5f4ae9b/)
processed **393/393 galleries successfully**, with all original gallery hashes
verified before/after extraction. No gallery processing error, empty gallery
outcome, geometry revalidation rejection or invalid descriptor occurred.

| Measurement | Executed result |
|---|---:|
| Raw numerical candidates, across all gallery frames | 52,150 |
| Removed by the existing CC medoid rule | 49,659 |
| Retained candidates / valid raw 128D descriptors | 2,491 |
| Boundary-limited descriptors, retained and flagged | 1,153 |
| Finite zero descriptors, retained and flagged | 15 |
| Rejected numerical seed attempts, across three grids | 2,465 |
| Exact same-UTM duplicate groups | 0 |
| Recorded build time, 8 workers | 539.527s (8.99min) |
| Parent process peak working set | 146.86 MiB |
| Largest worker process peak working set | 178.14 MiB |
| `database.npz` size | 2,659,510 bytes (2.54 MiB) |
| Complete database bundle size | 16,237,581 bytes (15.49 MiB) |

The 2,465 rejected seed attempts failed the existing exact-hull distance
validation. They are grid-search attempts, not 2,465 additional retained
candidates removed after clustering. Their counts must not be added to the
52,150 raw-candidate total. The 49,659 candidate removals are all
`cc_medoid_not_representative`. Exact duplicate groups being zero does not
establish that overlapping crops have no near-coincident physical candidates;
all gallery/local identities are retained without tolerance-based merging.

[Build summary](runs/run_phase3_02b5f4ae9b/summary.json),
[frozen configuration and source hashes](runs/run_phase3_02b5f4ae9b/config.json),
[database NPZ](runs/run_phase3_02b5f4ae9b/database.npz), and
[completion/checksum manifest](runs/run_phase3_02b5f4ae9b/manifest.json)
are local ignored outputs. The time measures the build function before final
manifest writing/reload, excluding Python import startup. Per-process memory
peaks are not a measured aggregate system peak.

[Full database verification](runs/run_phase3_verification_76708cc11b/verification.json)
passed all 791 artifact checksums, descriptor layout/finite-value/identity checks,
and candidate-to-UTM checks without recomputing features. All three matching
gallery shards were **byte-for-byte identical** between the serial smoke build
and the eight-worker full build. The original-pipeline equivalence check above
separately established exact extraction agreement on the first gallery.

To verify this existing build without re-extraction:

```powershell
.venv312/Scripts/python.exe -B -m experiments.hcmut_v2_feature4.verify_reference --reference-run experiments/hcmut_v2_feature4/runs/run_phase3_02b5f4ae9b --compare-run experiments/hcmut_v2_feature4/runs/run_phase3_41146d8c2d
```

### Phase 3 handoff (historical status before Phase 4)

The reference database is ready to reuse. Applying preprocessing to real queries
still needs independently justified source GSD and grid heading, or a separately
specified scale/heading search extension. This is a documented calibration gap,
not an automatically solved pose-estimation problem.

Phase 4 must use compatible raw descriptor configuration, preserve candidate
row/source mappings, handle empty/zero/tied outcomes, and define image-center
and geographic Top-K hypotheses separately from candidate retrieval. The current
2,491-entry candidate database is not a 393-gallery-center retrieval output.
The numerical candidate backend is not complete-certified, image-wise Otsu and
clustering can change with context, and clipped support/zero vectors can affect
repeatability. No new rejection threshold or matching weights were selected.
Cross-date registration and provisional camera-GPS accuracy remain unresolved.

At the end of Phase 3, no HCMUT localization inference, final metrics, Phase 4
work, Git commit or push was performed. Existing Feature 4 algorithms, Phase 2
modules, source datasets, and DenseUAV results remained unchanged.

## Phase 4 implementation and fixed policy

Completed 2026-10-21 without rebuilding the reference database. Existing
geometric, segmentation, clustering, descriptor, weighted-distance and
image-center primitives are unchanged. The additions are experiment adapters:

| File | Responsibility |
|---|---|
| `benchmark_inputs.py` | Typed whitelist of query identity, image and camera fields; no query geographic position in prediction inputs |
| `configs/benchmark_exploratory_v1.json` | Single policy fixed before inference; no calibration search or test-error parameter selection |
| `benchmark_matching.py` | Bounded-memory original weighted distances; minimum-pair gallery aggregation; existing image-center extension and Phase 2 affine |
| `run_benchmark.py` | Original-query preprocessing/extraction, saved-reference reuse, deterministic exports, source snapshots and prediction freeze |
| `evaluate_benchmark.py` | Ground-truth join after integrity gate; packaged V2 geographic scorer; separate gallery and continuous metrics |
| `comparison_report.py` | Comparison tables, limitations and all-query error CDF |
| `configs/denseuav_baseline.json` | Provided DenseUAV numbers and explicit uncertainty about unqualified recall targets |
| `verify_benchmark.py` | Read-only source/data/artifact audit; original exhaustive matching on cached arrays; independent affine/error checks |

The fixed GSD proxy is `relative_altitude_m * 36 /
(focal_length_35mm * source_width_px)`. Relative altitude is assumed to
approximate AGL, and 35mm equivalence is assumed to use horizontal 36mm width.
DJI gimbal yaw is assumed clockwise from UTM grid north to image top. Neither
active sensor crop, true AGL, north reference nor mounting alignment is calibrated.
These assumptions are disclosed, not estimated from localization errors.

Each query is resampled isotropically to **0.1953125 m/px**, rotated north-up
and cropped to a centered inscribed valid rectangle, without padded regions.
The original image center maps exactly to the prepared image center. Retained
source area ranges from 28.02% to 76.14% in this run; this context loss is a
material limitation. No perspective/terrain correction is performed.

Queries use the saved reference configuration: **R=60px, tau_s=60px** (each
11.71875m at the target GSD), numerical steps 2/1/0.5px, raw pixel area=1,
**lambda_g=1, lambda_a=0.5**. Raw blocks are not normalized. Zero vectors and
boundary-limited descriptors remain included and flagged. No acceptance threshold,
geographic pruning, geographic deduplication or tuning on test outcomes is used.

The gallery score is the minimum original weighted candidate-pair distance in
that gallery. All 393 gallery IDs remain searchable for every nonempty query.
Equal minima use query local ID then reference global ID for deterministic
diagnostics. **Multiple exact global minima are primary failures**, rather than
arbitrarily accepted positions. Five distinct ranked gallery IDs are candidate
matches, not five independent geographic/image-center position estimates.

For each gallery representative, the existing extension gives the query center
in reference lower-left pixels as `r_candidate + query_size/2 - q_candidate`.
Phase 2 maps this point through that gallery's saved affine into EPSG:32648.
No query GPS translation enters this calculation. A candidate's own coordinate
is not substituted for the estimated query-image center.

## Completed 112-query results

Authoritative run: [run_benchmark_fc480eca09](runs/run_benchmark_fc480eca09/).
It reused [run_phase3_02b5f4ae9b](runs/run_phase3_02b5f4ae9b/) unchanged.
All **112/112** original images were processed, producing 403 query descriptors:
**104 matched**, **6 ambiguous**, **2 no-query-candidate failures**, zero
processing exceptions. A match alone does not establish correct localization.

| All-query metric | Feature 4 gallery center | Feature 4 query-image center | DenseUAV gallery center |
|---|---:|---:|---:|
| Mean error (m) | infinity | infinity | 31.46 |
| Median error (m) | 186.20 | 196.42 | 10.89 |
| P90 error (m) | 420.08 | 407.15 | 30.22 |
| Maximum error (m) | infinity | infinity | 431.36 |
| Success@10m | 0.00% | 7.14% | 45.54% |
| Success@20m | 3.57% | 7.14% | 82.14% |
| Success@50m | 15.18% | 14.29% | 91.96% |

All 112 queries remain in primary denominators. The eight failed predictions
have infinite error, hence infinite primary mean/max. Conditional on the 104
finite image-center predictions, mean/median/P90/max are respectively
**183.72 / 173.27 / 326.81 / 520.71m**; these do not replace primary metrics.

| Retrieval definition | Feature 4 R@1 | Feature 4 R@5 | DenseUAV R@1 | DenseUAV R@5 |
|---|---:|---:|---:|---:|
| Nearest fixed gallery identity | 0.89% | 1.79% | unverified target | unverified target |
| Spatial, gallery center within 10m | 0.00% | 0.89% | 45.54% | 73.21% |
| Spatial, gallery center within 20m | 3.57% | 8.04% | 82.14% | 98.21% |
| Spatial, gallery center within 50m | 15.18% | 26.79% | 91.96% | 98.21% |

The nearest-gallery positive set consists of all equally nearest gallery
centers within 1e-8m. This identity definition is separate from geographic
threshold recall. DenseUAV's supplied unqualified 52.68%/92.86% recall does not
have an established positive-ID definition in local evidence, so it is retained
as provenance and not compared as if it were the same measure. Geographic
threshold recall above is verified against saved DenseUAV V2 notebook output.
The same 112 camera-GPS targets and fixed 393-gallery universe are used.

The failed IDs are:

- Empty candidates: `q_M2_DJI_0344`, `q_M2_DJI_0404`. Each prepared image had
  two usable hulls, insufficient for the existing candidate extractor.
- Exact ambiguities: `q_M1_DJI_0055`, `q_M2_DJI_0374`, `q_M2_DJI_0410`,
  `q_M2_DJI_0412`, `q_M2_DJI_0467`, `q_M3_DJI_0540`. Each minimum tied across
  15 reference candidates. Five minima are zero-distance; the first has a
  positive minimum. The saved reference contains 15 zero vectors.

The complete [comparison report](runs/run_benchmark_fc480eca09/evaluation/comparison_report.md),
[machine-readable metrics](runs/run_benchmark_fc480eca09/evaluation/metrics.json),
[per-query errors](runs/run_benchmark_fc480eca09/evaluation/per_query.csv),
[status ledger](runs/run_benchmark_fc480eca09/query_status.csv) and
[error CDF](runs/run_benchmark_fc480eca09/evaluation/error_cdf.png) retain the
definitions, per-sector/per-scene breakdowns and failures.

## Outputs and integrity evidence

Each benchmark folder contains `config.json`, `query_inputs.json`, package
versions, inference source snapshots, `logs/progress.jsonl`, and one stable-ID
subdirectory per query with prepared PNG, raw descriptors, preprocessing,
extraction and prediction records. `gallery_predictions.csv` contains primary
Top-5 distinct gallery matches; `center_predictions.csv` contains one primary
image-center estimate or explicit failure row per query. Diagnostic full gallery
ranks include ambiguous representatives but do not count as primary successes.

`prediction_manifest.json` freezes all 700 prediction artifacts before scoring
selects query target coordinates. `evaluation/` has packaged-scorer outputs,
baseline evidence, report and seven checksummed evaluation artifacts. JSON uses
the string `"inf"` for infinite metric values; absent failed positions are blank
in CSV, not invented zero coordinates.

[Completion verification](runs/run_benchmark_verification_b135aed04f/verification.json)
passed all 585 original dataset packaging checksums, all 791 reference artifact
checksums, all prediction/evaluation hashes and unchanged inference source
hashes. It compared all 112 cached queries against the original exhaustive
matcher and independently verified 43,230 gallery-specific center transforms
and all primary continuous errors. It took 5.34s without re-extraction.

The external DenseUAV notebook bytes changed between the frozen evaluation and
this completion audit. Extracted geographic baseline output is identical. The
audit preserves and reports both hashes; it does not rewrite the notebook or
the earlier baseline evidence. No original dataset or completed Phase 2/3 run
was modified by this work.

## Runtime, memory and disk

The recorded four-worker inference took **135.342s**, including preprocessing,
query feature extraction, matching, artifact writing and integrity checks;
it excludes Python import startup and subsequent scoring/report generation.
Separate scoring elapsed time was not instrumented. The largest worker peak
working set was **1017.68MiB** and parent peak **201.21MiB**; these are separate
per-process peaks, not a measured aggregate machine peak. Allow approximately
5-6GiB available RAM for this worker configuration.

The full prediction/evaluation bundle occupies **61,709,819 bytes (58.85MiB)**.
The reused reference bundle occupies 15.49MiB. Allow 0.2GiB free disk for one
fresh benchmark plus its tests; retain extra space for repeated runs. No large
orthomosaic is loaded: this comparison uses the existing fixed gallery crops.
Reference-wide orthomosaic localization is a separate experiment, not established
by these results.

## Reproduction from the repository root

Use the existing `.venv312` and external dataset. Do not copy or regenerate it.
Every CLI creates a fresh output folder and refuses overwriting existing runs.
The saved Phase 3 database must remain present; no build command is needed.

First verify the existing completed result without image extraction:

```powershell
.venv312/Scripts/python.exe -B -m experiments.hcmut_v2_feature4.verify_benchmark --prediction-run experiments/hcmut_v2_feature4/runs/run_benchmark_fc480eca09 --dataset-root C:/TuanNghia/Work/IVS/UAVSeg/Dataset/HCMUT_DenseUAV_Eval_V2
```

To recompute scoring/reporting only, choose a **new** output path:

```powershell
.venv312/Scripts/python.exe -B -m experiments.hcmut_v2_feature4.evaluate_benchmark --prediction-run experiments/hcmut_v2_feature4/runs/run_benchmark_fc480eca09 --dataset-root C:/TuanNghia/Work/IVS/UAVSeg/Dataset/HCMUT_DenseUAV_Eval_V2 --output experiments/hcmut_v2_feature4/runs/reevaluation_UNIQUE_ID
```

To reproduce the full inference and automatic scoring in a new random-ID run:

```powershell
.venv312/Scripts/python.exe -B -m experiments.hcmut_v2_feature4.run_benchmark --dataset-root C:/TuanNghia/Work/IVS/UAVSeg/Dataset/HCMUT_DenseUAV_Eval_V2 --reference-run experiments/hcmut_v2_feature4/runs/run_phase3_02b5f4ae9b --policy experiments/hcmut_v2_feature4/configs/benchmark_exploratory_v1.json --workers 4
```

Optional `--inference-only` freezes predictions without scoring. Optional
`--smoke` processes the first manifest query from each of four sectors and
never scores it. The existing four-query smoke is
[run_benchmark_83c747bf43](runs/run_benchmark_83c747bf43/); do not treat it as
a localization result. CLI exit zero means processing/export completed, including
explicit scientific failure outcomes; inspect `query_status.csv` for those.
IDs/ranks/features are deterministic; timings, timestamps, run IDs and resulting
configuration hashes vary. Absolute dataset/reference paths are stored in config.

Run the full regression selection:

```powershell
.venv312/Scripts/python.exe -B experiments/run_tests.py tests experiments/ref_query/tests experiments/algo_1/05_candidates/tests experiments/algo_1/06_descriptor/tests experiments/algo_1/07_matching/tests experiments/algo_1/08_localization/tests experiments/hcmut_v2_feature4/tests
```

The completed [regression run](../regression/runs/run_5b864a6e2a/metrics/execution.json)
passed **593 tests**, zero failures/errors/skips, in 60.02s, with 19 existing
scikit-image/NumPy deprecation warnings. The subsequently added completion-audit
checks passed [2/2 tests](../regression/runs/run_01feb7b8b1/metrics/execution.json)
in 0.20s. Only the verifier, its tests and this documentation were added after
the 593-test run; all inference/evaluation sources remain at their frozen hashes.

## Interpretation and outstanding scientific limitations

This executable exploratory benchmark performs substantially worse than the
saved DenseUAV geographic baseline. No rerun, calibration choice or parameter
change was made to improve these test results. The pipeline is metadata-assisted
Feature 4 versus RGB DenseUAV, so it does not isolate method differences under
identical sensor-side information.

Camera GPS is **provisional ground truth**, not a surveyed image-footprint
center. Near-nadir/flat-ground approximations, unknown GSD/heading calibration
and cross-date 2025/2026 registration uncertainty can contribute to errors.
Registration fit residuals do not establish independent absolute accuracy.
The numerical candidate backend is not certified complete; Otsu/crown/hull/CC
behavior and descriptor context can change across dates and crops. Boundary
support and zero vectors remain limitations of the existing method. No
same-image crop result establishes independent-flight localization accuracy.

The geometric evaluation target and threshold recall match DenseUAV V2, but the
unqualified recall positive-ID definition and baseline checkpoint/code hashes
remain unresolved provenance gaps. These limitations prevent claiming a fully
calibrated scientific comparison. Resolving them requires independent calibration
and baseline provenance, followed by a separately declared evaluation; it does
not justify selecting the best hypothesis using this test set.

No Git commit or push was made, as requested.
