# gvd_uav — CGAL generalized canopy-region Voronoi + SABD for GNSS-denied UAV localization

> Experiment workflow (2026-10-11): all experiment scripts and outputs are under [experiments](experiments/README.md). New runs use fresh directories; existing `results/` subfolders there are archives. Compare changes inside experiments first, and change/reorganize production only after the owner finalizes the approach. Use `experiments/run_tests.py` for regression artifacts.

> Current code (2026-11-10): the two-block 128D Algorithm 1 pipeline is in [core/](core/README.md); dataset experiments are under [experiments/](experiments/README.md) (`algo_1`, `rung_sac`, `rungvivu`, `ref_query`, `hcmut_feature 4`). Everything from "Pipeline order" down describes the legacy single-block SABD prototype in `python/gvd_uav/`. Agent and contributor rules are in [AGENTS.md](AGENTS.md).

> Priorities recorded 2026-10-08: [Task02: convex processing](docs/Task01_Convex_and_Algo1/IMPLEMENTATION_PLAN.md#step-b-contract-and-acceptance) first; [Task02: Algorithm 1](docs/Task01_Convex_and_Algo1/IMPLEMENTATION_PLAN.md#algorithm-1-decisions-and-validation) later. The owner intentionally deleted the historical UAV Feature 4 documentation (`Task01_UAV_Feature4`); its historical references remain as plain text; see the [documentation index](docs/README.md). See [paper authority and discrepancies](docs/PAPER_NOTES.md) and [verified Windows setup](docs/WINDOWS_SETUP_NGHIA.md). The implementation described below is the legacy normalized SABD prototype; it does not yet implement the latest manuscript's two-block Algorithm 1.

[Task02 Step A](docs/Task01_Convex_and_Algo1/convex/check_convex/TECHNICAL_REPORT.md#initial-step-a-record-2026-10-08) provides CGAL convexity detection for the historical 106 crowns. [Step B convex partition](docs/Task01_Convex_and_Algo1/convex/partition/README.md), executed 2026-10-09, verifies all 106 crowns: Greene primary produces 4,115 convex pieces; HM comparison produces 4,417. The full suite has 306 passing tests. See the [Step B CLI demo](docs/Task01_Convex_and_Algo1/convex/partition/CLI_DEMO.md) and [measured complexity/fragmentation report](docs/Task01_Convex_and_Algo1/convex/partition/TECHNICAL_REPORT.md). Pieces retain original parent IDs and do not enter the Voronoi engine.

The [convexity detection technical handoff](docs/Task01_Convex_and_Algo1/README.md) traces image/GeoJSON provenance, native validation, current datasets/tests and reproducible CLI commands. It distinguishes the saved historical dataset from a newly generated segmentation.

Implements the reference-point construction (Sec. 5.4, Def. 9.1, Thm 9.6, Cor. 9.9),
the SABD descriptor (eqs. 4.2, 5.1, 8.8) and the localization pipeline (Sec. 12) of
*Soft Area–Brightness Descriptors for Forest Canopy Characterization and GNSS-Denied UAV
Localization* (`Feature4_leaf_tree_non_GPS202609010_1.pdf`, the earlier manuscript; the current primary manuscript is `Feature4_leaf_tree_non_GPS-2026100615h.pdf`, see [paper notes](docs/PAPER_NOTES.md)).

The generalized Voronoi diagram (Euclidean distance to closed regions C_k) is computed **only**
in C++ with `CGAL::Segment_Delaunay_graph_2` over the region boundary segments (each tagged
with its region id); Python accesses it through the pybind11 module `gvd_uav._gvd_engine`.

## Pipeline order (required by the project PI)

```
STEP 1  canopy_regions.find_canopy_regions      -> {C_k}: closed, valid, pairwise disjoint, K >= 3
STEP 2  region_voronoi.generalized_voronoi_of_regions
                                                 -> Vor{C_k} (CGAL): edges (bisectors of C_i, C_j),
                                                    order-3 vertices, cells V_k; self-checks
STEP 3  uav_localization.extract_candidates      -> stability filter, SABD, ranking (uses STEP 1+2)
```

`python experiments\algo_1\code\run_pipeline_steps.py` runs the three steps on the Can Gio image for two
delineations of C_k (`region_mode="crowns"` or `"components"`) and writes step reports,
GeoJSON of C_k and V_k, and `figure_steps.png` to a fresh `experiments/algo_1/testing/08_localization/runs/trials/pipeline_steps/<run_id>/`.
Boundary coordinates are snapped to a 2^-24 m grid and checked for crossings before the call
(CGAL `..._without_intersections` traits); Voronoi vertices built in double precision are verified (equidistance within 1e-6 x diam(Omega))
and recomputed exactly with CORE::Expr when the check fails.

## Prototype: two-layer reference map + aerial image -> position (CLI)

Input: reference map (orthophoto, known GSD) + aerial image (+ drone parameters).
Output: image-centre position on the map (m and px), rotation, GSD used, distinctiveness ratio.

```powershell
$mapRun = 'experiments/algo_1/testing/08_localization/runs/trials/map_' + (Get-Date -Format 'yyyyMMdd_HHmmss_ffffff')
gvd-uav build-map --image examples\rung-ngap-man-can-gio-viviu-14.jpg --gsd 0.10 --out "$mapRun/map"
gvd-uav localize --map "$mapRun/map" --image aerial.jpg --altitude 85 --focal-mm 4.386 --sensor-width-mm 6.17 --out "$mapRun/aerial.json" --overlay "$mapRun/aerial.png"
gvd-uav localize --map "$mapRun/map" --image DJI_0001.JPG --dji --canopy-height 14 --sensor-width-mm 6.17 --out "$mapRun/dji.json"
```

The map folder holds two layers: `canopy` (order-3 vertices of Vor{C_k}, C_k = connected
components of the HSV vegetation mask) and `river` (canopy-river interface points, Def. 9.2),
plus `canopy_regions.geojson`, `canopy_voronoi_edges.geojson`, `river.geojson`, `entries.npz`, `map.json`.
Exit code 0 = located, 2 = no candidate or ambiguous (ratio > 0.6).
`--dji` reads `drone-dji:RelativeAltitude` (above take-off, hence `--canopy-height`) and the
EXIF focal length; the metadata are copied to the JSON to calibrate the yaw/heading sign.
Previous work and historical reports: Task01 UAV Feature 4 (intentionally deleted by owner; historical reference: `Task01_UAV_Feature4`). The historical handover document was intentionally deleted and is not restored.

## Fixed-heading RGB crop milestone

Run from the Feature directory using the configured Python environment and a
fresh output directory:

```powershell
$fixedRun = 'experiments/algo_1/testing/08_localization/runs/trials/fixed_heading/' + (Get-Date -Format 'yyyyMMdd_HHmmss_ffffff')
.\.venv312\Scripts\python.exe -B experiments/algo_1/code/evaluate_fixed_heading.py --out $fixedRun
```

This builds a Lab/Otsu + watershed reference map, generates four lossless RGB
crops (including a non-square crop), and segments each query independently.
The experimental GSD is **assumed 0.10 m/px**. SABD uses R=6 m, 4 rings and
16 sectors; descriptors are L1-normalized and matched by L2 distance.
The reference retains all filtered candidates; each query retains its top 10
ranked candidates. Existing stability/full-disk filters apply, together with
entropy >= 0.3 and the query's 1 m core-disk margin.

The fixed-heading estimator chooses the globally best query/reference pair,
then returns up to five reference candidates for that selected query point.
Ties use query rank, reference ID, then database order. IDs refer to entries in
the saved map; query IDs refer to the deterministic retained-candidate order.
`selected_query_candidate` and `top_reference_matches` include IDs, types
(`voronoi` or `canopy_river`) and metre coordinates; reference records also
include L2 distance. Query coordinates are local, with lower-left origin.

Ground truth is read after localization. Results include a saved map,
`summary.json`, per-query `result.json`, canopy/river masks, segmentation plots,
and `localization.png` showing the query point, Top-5, and both footprints.
`position_px` retains pixel-centre indices; evaluation adds 0.5 on each axis to
compare with sidecar pixel-edge centres. Missing candidates produce no estimate;
ambiguous matches retain their estimate and diagnostics with `success=false`.
The example exits normally after recording these expected experimental outcomes.

For an existing crop, add `--query path/to/query.png --gt path/to/query.json`.
To use the opt-in mode with an existing saved map:

```powershell
.\.venv312\Scripts\python.exe -B -m gvd_uav.cli localize --map "$fixedRun/map" --image "$fixedRun/queries/non_square.png" --gsd 0.10 --fixed-heading-zero --out "$fixedRun/fixed_result.json"
```

Python callers use `DroneParams(gsd_m=0.10, fixed_heading_zero=True)` or
`match_pose(..., fixed_heading_zero=True)`. The flag overrides heading priors
and skips coarse search and fine refinement. Heading search remains the default;
provide GSD to avoid scale search. The 4 October report (`REPORT_4_OCTOBER.md`, intentionally deleted by the owner) recorded the
measured results and remaining work against the 10-day plan.

## Does a test image carry the Voronoi diagram of the map? (window lemma)

A map vertex x* whose empty disk B(x*, rho*) lies inside the test-image window is a vertex of
the test-image diagram with the same rho*, kappa and a margin that does not decrease; new
vertices appear only near the window border. The query side therefore keeps only x* with
dist(x*, border) >= rho* + `core_disk_margin_m` (1 m in the prototype).
`python experiments\algo_1\code\run_voronoi_consistency.py` checks it: exact windows 1219/1219 vertices
recovered; re-segmented rotated/resized test images 83.6 % of core vertices within 1 m
(`experiments/algo_1/testing/08_localization/results/trials/output_consistency/`). Proof in `experiments/algo_1/tex-examples/sections/numerical_experiments.tex`.

## Layout

```
cpp/generalized_voronoi_engine.{h,cpp}   CGAL engine (order-3 vertices, y_k, kappa, m)
cpp/bindings.cpp                         pybind11 module _gvd_engine
python/gvd_uav/data_types.py             dataclasses (Region, GeoRaster, GVDVertices, ...)
python/gvd_uav/voronoi_wrapper.py        validated Python API over the engine
python/gvd_uav/uav_localization.py       masks->regions, SABD, filter, ranking, DB, matching
python/gvd_uav/synthetic.py              deterministic synthetic canopy scenes
python/gvd_uav/image_io.py               RGB -> (G=ExG, Phi, instance labels, river R)
python/gvd_uav/canopy_regions.py         STEP 1: validated closed regions C_k (+ GeoJSON)
python/gvd_uav/region_voronoi.py         STEP 2: Vor{C_k} -- edges, vertices, cells V_k, checks
experiments/algo_1/code/run_uav_localization.py         end-to-end demo (writes experiments/algo_1/testing/08_localization/results/trials/output/)
experiments/algo_1/code/run_real_image.py               real-image self-localization study (experiments/algo_1/testing/08_localization/results/trials/output_real/)
experiments/algo_1/code/run_crop_rotate_scale.py        crops -> rotate/resize -> segment -> position+heading (experiments/algo_1/testing/08_localization/results/trials/output_crops/)
python/gvd_uav/pose.py                   rotated-partition SABD, pose matching, unknown-scale search
python/gvd_uav/reference_map.py          prototype: two-layer map build/save/load/localize/overlay
python/gvd_uav/cli.py                    `gvd-uav build-map | localize`
python/gvd_uav/drone_meta.py             DJI XMP/EXIF reader (altitude, yaw, focal length)
experiments/algo_1/code/run_pipeline_steps.py           STEP 1-3 on the Can Gio image (experiments/algo_1/testing/08_localization/results/trials/output_steps/)
experiments/algo_1/code/run_voronoi_consistency.py      window-lemma experiment (experiments/algo_1/testing/08_localization/results/trials/output_consistency/)
tests/test_prototype.py                  map layers, save/load, localize with drone params, CLI
docs/README.md                          documentation index (Task01, Task02, shared notes)
core/                                   shared Algorithm 1 code: candidates, 128D descriptor, database, matching (core/README.md)
experiments/                            experiment scripts, dataset projects, trials and run outputs (experiments/README.md)
tests/test_voronoi_wrapper.py            C++/Python boundary tests
tests/test_uav_localization.py           descriptor + localization tests
tests/test_real_image_components.py      rotation (Prop 9.5), interface (Def 9.2), segmentation
tests/test_regions_then_voronoi.py       STEP 1 / STEP 2 checks incl. independent distance tests
```

## Real-image test (Can Gio mangrove, `examples/rung-ngap-man-can-gio-viviu-14.jpg`)

```bat
python experiments\algo_1\code\run_real_image.py                      :: default GSD 0.10 m/px (assumed)
python experiments\algo_1\code\run_real_image.py path\to\img.jpg --gsd 0.08
```

One un-georeferenced image -> self-localization protocol: the image is the reference map
(3x3 tiles, p_j = tile centre); queries are perturbed crops (brightness, gamma, blur, noise,
JPEG) that are **re-segmented independently**. E0 = paper protocol (query footprint = tile
shifted <= 2 m, 72 queries); E1-E3 = 100 random 30 m crops; E3 rotates queries by 90 deg and
uses heading search (Prop. 9.5). "x*-refined" = x*_ref - Rot(x*_q - c_q) is an extension,
not part of the paper (open question 9). Results: `experiments/algo_1/testing/08_localization/results/trials/output_real/run_log.txt`.

## Crop / rotate / resize test

```bat
python experiments\algo_1\code\run_crop_rotate_scale.py
```

12 crops (30 m x 30 m) x 9 variants (rotation 0-310 deg, scale 0.6-1.5, photometric noise),
each re-segmented independently, then located on the map (position + heading). Heading is found
by rotating the partition theta_i -> theta_i + alpha (Sec. 12), grid 5 deg refined to 0.5 deg.
Mode A: GSD known (altitude); mode B: GSD unknown, 13 hypotheses (extension). Two
configurations: `paper`, `entropy0.3` (extension: drop x* whose normalised SABD entropy
< 0.3) and `entropy0.3+core1m` (also drop query x* whose empty disk is within 1 m of the image
border). `--veg hsv --regions components` selects the prototype segmentation.
Results: `experiments/algo_1/testing/08_localization/results/trials/output_crops/` (Lab + crowns), `experiments/algo_1/testing/08_localization/results/trials/output_crops_hsv_components/`.

## Windows build & run (MSVC 2022, Python >= 3.9, CMake >= 3.24, Git)

The verified setup for this checkout is [docs/WINDOWS_SETUP_NGHIA.md](docs/WINDOWS_SETUP_NGHIA.md): Python 3.12 in `.venv312`, tests through `.venv312/Scripts/python.exe -B experiments/run_tests.py`. The recipe below is the original generic one; its paths and Python version are examples.

Open **"x64 Native Tools Command Prompt for VS 2022"**:

```bat
:: 1) CGAL (header-only) + GMP/MPFR/Boost via vcpkg, static CRT-dynamic triplet (no DLL issues)
git clone https://github.com/microsoft/vcpkg D:\tools\vcpkg
D:\tools\vcpkg\bootstrap-vcpkg.bat
D:\tools\vcpkg\vcpkg install cgal:x64-windows-static-md

:: 2) Python environment
cd /d D:\my_projects\publishing\Feature_1_4_nonGPS_sampling_characteristics
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install -U pip

:: 3) Build + install the extension and the package (editable)
pip install -e .[test,plot] -v ^
  -Ccmake.define.CMAKE_TOOLCHAIN_FILE=D:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake ^
  -Ccmake.define.VCPKG_TARGET_TRIPLET=x64-windows-static-md

:: 4) Check, run, test
python -c "import gvd_uav; print('CGAL', gvd_uav.CGAL_VERSION)"
python experiments\algo_1\code\run_uav_localization.py
pytest -v
```

Expected: `CGAL 6.x` (vcpkg) / `5.6` (Ubuntu), the example prints Part A
(`D1 = 0.01178  D2 = 0.18493  p_hat = (100.0, 200.0) m`) and Part B
(`Tile-level accuracy 100.0% | MedErr 1.38 m | P90Err 1.95 m`), and all tests passing (see `experiments/algo_1/testing/08_localization/results/trials/output/pytest_log.txt`).
Reference logs from the Linux build are in `experiments/algo_1/testing/08_localization/results/trials/output/run_log.txt` and
`experiments/algo_1/testing/08_localization/results/trials/output/pytest_log.txt`.

Linux: `sudo apt install libcgal-dev && pip install -e .[test,plot]`.

## Assumptions pending confirmation (open questions)

| # | Topic | Current default |
|---|-------|-----------------|
| 2 | Source of C_k | instance label map; boundaries = level-0.5 marching-squares contours, only exactly-collinear vertices removed |
| 3 | Touching crowns | kept distinct; 1-px symmetric separation (Hausdorff <= 1 px, covered by Thm 9.6) |
| 4 | Axes | metres, x east, y north, theta CCW from +x; pixel centre (r,c) -> ((c+.5)gsd, (H-r-.5)gsd) |
| 5 | Cell order | ring-major i = k·Nθ + j, half-open cells (from the Feature-1 paper) |
| 6 | S_geom, S_SABD | not defined in the paper -> 0; ranking uses U only (alpha=beta=0, gamma=1) |
| 7 | Parameters | R = 5 m, N_r = 4, N_θ = 16, tau_kappa = 0.1, tau_m = 0.5 m, top_L = 10 |
| 8 | River interface (Def. 9.2) | band dilate(R) n dilate(C) \ C of half-width 1 m; saliency -abs(f - 1/2), f = canopy fraction in 1 m disk; NMS radius 2.5 m |
| — | Segmentation (real images) | g = ExG in [0,1]; Phi = logistic(-a*, Otsu) or HSV window H in [55,170] deg, S >= 0.30 (prototype); C_k = connected components (prototype, agreed 29/09) or marker-controlled watershed crowns; R = largest low-ExG, low-saturation component |
| — | Image border (query) | keep x* with dist(x*, border) >= rho* + 1 m (window lemma, extension) |
| — | Heading vs drone yaw | alpha = CCW rotation image->map; expected = yaw clockwise from north for a north-up map; to calibrate on the first flight |
| — | Cell boundaries on pixel grids | half-open rule with 1e-9 snapping, exactly rotation-equivariant |
| — | Low-information descriptors | optional `min_descriptor_entropy` (default 0 = paper); 0.3 used in the crop test |
| 9 | Output | p_hat = p_{j*} (paper); min also over query candidates |
| — | kappa(x*) | eq. (9.4) depends on the order of (i,j,l) (ratio up to the golden ratio); the filter uses the label-invariant max over orderings, `kappa_sorted` keeps the literal value |
