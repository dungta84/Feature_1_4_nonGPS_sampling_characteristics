# Algorithm 1 line 1: Phase 01-03 validation

Run: `experiments/algorithm_1/phase_03_compact_sets/runs/run_20261014_213914_123480`

Mathematical authority: NEW manuscript, Section 2 physical pp. 3-4 and Section 3 p. 8 (Algorithm 1 line 1).
Fields are interpreted as piecewise constant on pixel footprints in bounded closed rectangle Omega; bounded finite arrays imply measurable fields and finite integrals. Finite unions of closed bounded polygons are compact; neither convexity nor connectedness is required.

Input: 876 x 1095 x 3; uint8 [0, 255] -> float64 [0.0, 1.0]; no resizing.
GSD = 0.10 m/pixel ASSUMED, not measured ground truth; Omega = [0.0, 0.0, 87.60000000000001, 109.5] m; pixel area = 0.01 m2.
local metres; lower-left origin (0,0); x right, y up; pixel centre (row r,col c) -> ((c+0.5)*0.10,(H-r-0.5)*0.10); no geographic CRS or proven east/north alignment

## Commands

`C:\TuanNghia\Work\IVS\Task04_UAVSeg\Task01_Convex_and_Algo1\Feature_1_4_nonGPS_sampling_characteristics\.venv312\Scripts\python.exe -B experiments/algorithm_1/phase_03_compact_sets/code/validate_phase_01_03.py`

`C:\TuanNghia\Work\IVS\Task04_UAVSeg\Task01_Convex_and_Algo1\Feature_1_4_nonGPS_sampling_characteristics\.venv312\Scripts\python.exe -B experiments/run_tests.py tests/test_query_generation.py experiments/algorithm_1/phase_03_compact_sets/code/test_phase_01_03.py`

## Actual measurements

| Mode | Labels / K | Canopy pixels | Phi range | g range | Removed pixels / m2 | Polygon area before / after m2 | Holes / multi-set regions | Min gap m | Phase02 / 03 |
|---|---:|---:|---|---|---:|---:|---:|---:|---|
| crowns | 106 / 106 | 506779 | [1.1107024229496259e-07, 0.9999999736293508] | [0.0, 1.0] | 6729 / 67.2900 | 5055.6800 / 4988.3900 | 0 / 0 | 0.070711 | FAIL / PASS |
| components | 39 / 39 | 506779 | [1.1107024229496259e-07, 0.9999999736293508] | [0.0, 1.0] | 0 / 0.0000 | 5067.6950 / 5067.6950 | 20 / 0 | 0.100000 | PASS / PASS |

Phase 01: PASS. Every per-mode acceptance check and per-region measurement is saved in the metrics JSON.
Regression: `{'tests': 31, 'failures': 1, 'errors': 0, 'skipped': 0}`; exit code 1; logs/JUnit in `['experiments/regression/runs/run_99fd02d9a6']`.

## Exact formulas and parameters

RGB channels normalized to [0,1]. Chromatic r=R/(R+G+B+1e-6), green=G/(R+G+B+1e-6), b=B/(R+G+B+1e-6). ExG=Gaussian_sigma=1px(2*green-r-b); g=clip(ExG,0,1.5)/1.5.
v=Gaussian_sigma=1px(-a*(RGB)); t=Otsu(v); Phi=1/(1+exp(-(v-t)/2)). Canopy initially v>t; opening disk radius 2px; remove 8-connected foreground components <150px; fill 8-connected background components <150px (including small border-connected components).
Watershed: EDT(canopy)*0.10m, Gaussian sigma=2px, h-maxima height=0.10m, markers sorted by decreasing peak then centroid, minimum spacing=30px; rounded marker centroids; watershed(-smoothed_distance,markers,mask=canopy). Components: 8-connected labels of cleaned canopy. All dataclass parameters, including unused water detection settings, are in segmentation_metrics.json.
Measured Otsu t: 16.1845915636 (both modes).
Compact conversion: symmetric deletion of pixels 4-adjacent to a different positive label; min_pixels=4; zero-padded level-0.5 marching squares, remove collinear vertices only (cross tolerance 1e-12); rings combined by even-odd symmetric difference. Production make_valid fallback retained; validity of exported geometry and raw rings tested. GeoJSON coordinates are local Cartesian metres, NOT longitude/latitude.
Separation loss is measured both as removed pixel area and by comparing the same contour extraction on isolated original labels. Contour area can differ from pixel footprint area; those differences are reported per ID. No universal one-pixel Hausdorff guarantee is assumed.

## Differences, warnings and limitations

Section 4.2 uses a different 2048x1536 photo, ten manually selected closed disks, raw E=2G-R-B, Phi=clip((E-5)/87,0,1), and g=(0.299R+0.587G+0.114B)/255, with pixel area 1. This experiment reuses automatic polygon segmentation and Lab/ExG fields; it validates Algorithm 1 line-1 assumptions, not reproduction of Section 4.2 or complete Algorithm 1 compliance.
Historical counts: crowns 106 vs observed 106; components 39 vs observed 39. Counts are comparisons, not acceptance thresholds.
No independent segmentation labels, GSD calibration, georeference, or flight accuracy ground truth. IDs identify regions within each mode; they are not cross-mode correspondences. Topology fixtures exercise holes, disconnected sets, border closure and diagonal adjacency independently of their presence in this image.
Captured execution warnings: ['Setting the shape on a NumPy array has been deprecated in NumPy 2.5.\nAs an alternative, you can create a new view using np.reshape (with copy=False if needed).']. No production fixes applied. Later-phase tests were excluded to keep this run limited to Phase 01-03; no GVD, candidates, descriptors, matching or localization computed.

## Outputs and handoff

`segmentation_comparison.png`, `compact_sets_comparison.png`; each mode folder contains binary mask PNG, Phi/g/labels figures, RGB instance overlay and lossless fields_and_labels.npz. `C_k_crowns.geojson` and `C_k_components.geojson` retain original IDs and holes/components.
Ready for Phase 04 input handoff: NO (line-1 contract only; no GVD execution or downstream acceptance claimed).
Runs are ignored generated artifacts, preserved locally. Versioned script/tests/docs reproduce them; no forced staging of outputs.

## Final validation review (2026-10-14, UTC+07:00)

The initial execution and regression evidence above is preserved. Reviewed regression: **31 passed, 1 xfailed, 0 unexpected failures/errors**, 4 dependency deprecation warnings; final logs/JUnit: `experiments/regression/runs/run_9aff02f3b5/`. The strict expected failure is crown full-mask coverage and does not make Phase 02 pass. Audit tests verify that this defect is detected while still validating both compact families.

Six entirely unlabelled canopy components: IDs 4,7,15,18,23,25; sizes 244,156,177,183,175,223 pixels; total 1158 (11.58 assumed m2). No label occurs on background. Marker generation does not guarantee a retained seed per canopy component. No segmentation fix applied because execution completed.

Phase 01 PASS both modes. Phase 02 FAIL crowns / PASS components. Phase 03 PASS both modes. **Phase 04 handoff: components YES; crowns NO pending canopy-coverage decision; overall both-mode acceptance NO.** No GVD or later pipeline computations performed.

First development launch stopped before run creation because optional Windows tzdata was missing; the runner timestamp now uses fixed UTC+07:00 without environment changes. Gaussian filters use reflect/truncate=4; Otsu uses default 256 bins; watershed uses default 4-connectivity while connected components use 8-connectivity. Both comparison figures and manuscript pages 8/12 were visually reviewed. Original result files and initial source hash are preserved; final source hash and regression evidence are in `validation_review.json`.
