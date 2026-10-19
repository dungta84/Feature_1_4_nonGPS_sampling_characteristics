# Phase 01-03 validation, 2026-10-14

The experiment completed and found a Phase 02 watershed coverage defect. Connected components pass all three phase contracts; crowns pass input/field/compact geometry checks but fail full canopy-to-instance coverage. No production algorithms were changed.

Authority: NEW `Feature4_leaf_tree_non_GPS-2026100615h.pdf`, Section 2 physical pp. 3-4, Algorithm 1 line 1 / Theorem 3.1 pp. 8-9, and Section 4.2 p. 12. Older function docstrings are not mathematical authority. Algorithm 1 allows nonconvex and disconnected compact sets and does not prescribe a segmentation architecture.

## Reproduction

From the repository root, using the verified environment:

```powershell
.venv312/Scripts/python.exe -B experiments/algorithm_1/phase_03_compact_sets/code/validate_phase_01_03.py
.venv312/Scripts/python.exe -B experiments/run_tests.py tests/test_query_generation.py experiments/algorithm_1/testing/code/test_phase_01_03.py
```

The first command creates a fresh timestamped run under `experiments/algorithm_1/testing/phase_03_compact_sets/runs/`, saves both modes and runs the selected regression checks automatically. It returns **1** while the crowns coverage acceptance fails, even when audit regression tests pass. It never executes GVD, candidates, descriptors, matching or localization. No `sys.path`, `PYTHONPATH`, TEMP/TMP or build configuration changes are used.

Observed run: `run_20261014_213914_123480` (UTC+07:00). One new Phase 03 run was created and subsequently moved unchanged to `experiments/algorithm_1/testing/phase_03_compact_sets/runs/` at the owner's request on 2026-10-14. Original execution paths in its evidence identify the location at execution time. The initial run and test logs remain intact; `summary.md` includes the subsequent validation review. Generated runs are ignored and retained locally; this report, runner and tests are versioned.

Reusable functions: `load_rgb`, `segment_rgb`, `SegmentationParams`, `find_canopy_regions`, its GeoJSON exporter and `GeoRaster.pixel_to_world`. Independent audit logic supplements the existing report with all-pair intersection/gap checks, per-ID area change and retained pixel-centre coverage. The old compact-set audit script was inspected but not executed because it also computes later phases.

## Input and fields

- Image: `examples/rung-ngap-man-can-gio-viviu-14.jpg`, SHA-256 `a887e13365ee9d3366bf62581de5f28232bd6be6414cb72556c2a3646b349589`.
- Width 876, height 1095, channels 3, RGB; source uint8 range [0,255]; loaded float64 range [0,1]. Decoded pixels were checked against exact channel division by 255. No resizing, scale 1.0.
- GSD **assumed** 0.10 m/pixel, not measured ground truth. Omega is the closed rectangle [0,87.6] x [0,109.5] local metres, area 9592.2 m2; pixel footprint area 0.01 m2.
- Lower-left origin (0,0), x right, y up. Pixel centre (r,c) maps to ((c+0.5)*0.10, (1095-r-0.5)*0.10). No geographic CRS or established east/north alignment.
- Interpret finite raster fields as piecewise constant on pixel footprints; they are measurable and bounded on finite-area Omega, so their relevant integrals are finite. No descriptor integrals were computed.

With normalized RGB, s=R+G+B+1e-6 and chromatic channels r=R/s, green=G/s, b=B/s:

```text
ExG = Gaussian(sigma=1px)(2*green-r-b)
g   = clip(ExG,0,1.5)/1.5
v   = Gaussian(sigma=1px)(-CIELAB_a*(RGB))
t   = Otsu(v) = 16.184591563569892 (default 256 bins)
Phi = 1/(1+exp(-(v-t)/2))
```

Gaussian boundary mode is reflect, truncate 4. Initial canopy v>t undergoes binary opening with disk radius 2px, removal of 8-connected components smaller than 150px, and filling of background components smaller than 150px. Filling also applies to small border-connected background components.

Crowns use EDT in metres, Gaussian distance smoothing sigma 2px, h-maxima height 0.10m, default full-connectivity peak labelling, markers sorted by decreasing peak intensity then centroid, minimum marker spacing 30px, rounded centroids, and watershed on negative smoothed distance with default 4-connectivity and the canopy mask. Components use 8-connected labelling. All default parameters, including water detection parameters, are exported verbatim to `segmentation_metrics.json`.

Section 4.2 instead uses a different 2048x1536 image, ten manually selected closed disks, raw-channel E=2G-R-B, Phi=clip((E-5)/87,0,1), grayscale g=(0.299R+0.587G+0.114B)/255, and pixel area 1. This is a line-1 contract audit using reused segmentation choices, not reproduction of that numerical example or evidence of complete Algorithm 1 compliance.

## Actual results

| Measurement | Lab/Otsu crowns | Lab/Otsu components |
|---|---:|---:|
| Clean canopy pixels | 506779 | 506779 |
| Canopy fraction | 52.832405% | 52.832405% |
| Labelled pixels before separation | 505621 | 506779 |
| Unlabelled canopy pixels | **1158** | 0 |
| Original labels / exported K | 106 / 106 | 39 / 39 |
| Separation pixels removed | 6729 | 0 |
| Separation pixel area loss, m2 | 67.29 | 0 |
| Polygon area before separation, m2 | 5055.680 | 5067.695 |
| Polygon area after separation, m2 | 4988.390 | 5067.695 |
| Polygon area loss, m2 | 67.290 | 0 |
| Regions with holes / total holes | 0 / 0 | 3 / 20 |
| Multi-component regions | 0 | 0 |
| Pair checks / intersecting pairs | 5565 / 0 | 741 / 0 |
| Actual minimum pair gap, m | 0.070710678 | 0.100000000 |
| Maximum separation Hausdorff change, m | 0.223606798 | 0 |
| Phase 01 | PASS | PASS |
| Phase 02 | **FAIL: canopy coverage** | PASS |
| Phase 03 | PASS | PASS |
| Phase 04 handoff acceptance | **NO, pending coverage decision/fix** | **YES, input contract only** |

For both modes Phi is finite in [1.1107024229496259e-7, 0.9999999736293508] and g is finite in [0,1]. All image-sized outputs match input dimensions. No labels occur outside canopy. Counts match historical 106 crowns and 39 components, but those counts are not acceptance criteria.

Every exported set is nonempty, valid, closed polygonal geometry contained in Omega within 1e-10m floating-point tolerance, with original IDs preserved. Intersection checks include boundary contact, without an area threshold; all retained labelled pixel centres lie strictly inside their corresponding geometry. GeoJSON was round-trip checked. Coordinates are local metres, not RFC 7946 geographic longitude/latitude.

Compact conversion uses symmetric deletion of pixels 4-adjacent to different positive IDs, min_pixels=4, padded level-0.5 marching squares and removal of collinear vertices (cross tolerance 1e-12). Even-odd ring composition retains holes and disconnected components under one parent ID. Raw-ring validity is independently tested, supplementing the production `make_valid` fallback. No centroids/disks replace regions. Polygon area differs slightly from pixel footprint area due to contours; per-ID metrics distinguish that from separation loss.

## Defects, tests and limitations

Six 8-connected canopy components receive no crown label: component IDs 4,7,15,18,23,25 with sizes 244,156,177,183,175,223 pixels (sum 1158, 11.58 assumed m2, 0.22850% of canopy). Watershed marker construction does not ensure a retained seed for each canopy component. Execution is not blocked, so no segmentation fix was applied. The compact crown family satisfies the new manuscript's compact-set assumptions but fails this experiment's stricter full-mask-coverage acceptance.

The old separation comment's universal <=1px Hausdorff statement is contradicted by the observed 2.236px maximum change. Production comments/algorithms were preserved; the experiment reports the measurement without invoking an old stability theorem.

Initial regression: **30 passed, 1 failed**, crown full-coverage acceptance. The audit regression was then separated from that acceptance: an explicit strict expected-failure test preserves the known production defect, while both modes' geometry remains independently tested. Reviewed regression: **31 passed, 1 xfailed, 0 unexpected failures/errors**. The expected failure is not counted as a phase PASS. Logs/JUnit are in `experiments/regression/runs/run_99fd02d9a6/` (initial) and `run_5cae430d85/` (first reviewed run); final review evidence is in the experiment's `validation_review.json`.

Topology tests also cover a hole, disconnected pieces with one nonconsecutive parent ID, image-border closure, diagonal adjacency, symmetric touching-instance removal, dropped tiny IDs and nonfinite fields. Input/crop regressions are reused. Later-phase tests were deliberately excluded to respect the task's execution boundary.

The first development launch failed before run creation because optional Windows tzdata was absent; the experiment-only timestamp now uses fixed UTC+07:00. Execution/testing emits a scikit-image NumPy array-shape deprecation warning. No native engine, production algorithm, dataset, historical result or environment was changed.

No independent semantic segmentation ground truth, GSD calibration, geographic transformation or flight evaluation is available. These tests establish numerical input/field/geometry contracts, not semantic correctness or localization accuracy.

## Local outputs

- [Full run summary](../phase_03_compact_sets/runs/trials/run_20261014_213914_123480/summary.md)
- [Segmentation comparison](../phase_03_compact_sets/runs/trials/run_20261014_213914_123480/segmentation_comparison.png)
- [Compact-set comparison](../phase_03_compact_sets/runs/trials/run_20261014_213914_123480/compact_sets_comparison.png)
- [Crown GeoJSON](../phase_03_compact_sets/runs/trials/run_20261014_213914_123480/C_k_crowns.geojson) and [component GeoJSON](../phase_03_compact_sets/runs/trials/run_20261014_213914_123480/C_k_components.geojson)
- Run root: `input_metadata.json`, `segmentation_metrics.json`, `compact_sets_metrics.json`, `run_log.txt`, `summary.md`, source/runtime metadata and regression/review evidence.
- Mode folders: binary canopy PNG, Phi/g/label figures, RGB segmentation overlay and lossless `fields_and_labels.npz` (Phi, g, canopy, labels before/after separation).

Only components are accepted for Phase 04 handoff without a coverage decision. GVD compatibility beyond the inspected input contract has not been executed or claimed.
