# Milestone 1 source audit and execution contract

Only Milestone 1 is authorized. No descriptors, gallery crops, queries, matching,
DenseUAV or geographic localization metrics will be generated.

The five supplied roadmap files physically exist in `hcmut_feature4/`. They
themselves prescribe `experiments/hcmut_feature 4/`; copies are retained here without editing
the originals. All new code and all artifacts stay in this spaced directory.
The current user requirement overrides older AGENTS instructions to put artifacts
under experiments, avoid TEMP overrides, and automatically commit: process-local
TEMP/TMP/cache redirection is required here, and commits/pushes are prohibited.

## Reused code

- `python/gvd_uav/image_io.py:149`, segment_rgb and SegmentationParams:
  unchanged Lab/Otsu, morphology, EDT-based crown watershed. This vegetation
  segmentation is not a building detector on mixed urban HCMUT imagery.
- `python/gvd_uav/canopy_regions.py:70`, find_canopy_regions: separated labelled
  canopy polygons. Convex hulls, with original site labels, are the same explicit
  site definition used by `experiments/hcmut_v2_feature4/features.py:88`.
- `experiments/algo_1/05_candidates/code/hull_distance_candidates.py`:
  nearest_hull_labels, junction_seeds, refine_seeds. All distances are to complete
  polygon sets, not their centroids. Refined points are validated against EVERY
  global site by `experiments/algo_1/04_gvd/code/geometry.py:20`.
- `experiments/ref_query/database.py:14` is an orchestration reference only;
  it would create descriptors and is therefore not executed.
- Existing dataset source_raster.json, reviewed coverage_mask.tif, conversion
  checkpoint and tiled RGB cache are read-only inputs. Original source geotags
  are independently decoded with the same ModelPixelScale/Tiepoint logic as
  dataset `tools/prepare_dataset.py:156`. pyproj uses always_xy and network OFF.

## Memory, scale and full-reference coherence

Native R has 738,225,624 pixels. One float64 RGB array alone occupies 16.50 GiB,
before Lab, masks, watershed and temporary arrays. Running the existing global
segmentation unchanged at native resolution is not a safe memory plan.

Predeclared analysis resolution is 0.20m in UTM, roughly 3,188 x 3,847 pixels.
Rasterio reads the EXISTING lossless tiled cache in output windows; it creates a
single globally georeferenced analysis raster. This changes resolution and
sampling compared with native R and is explicitly an approximation. No claim of
native-resolution vertex completeness is made. All vertices map back through
UTM -> geographic -> original R affine inverse to native pixel-edge coordinates.

Pilot runs on a reference-only selected analysis ROI first. Full processing uses
ONE global segmentation/marker selection/watershed and ONE family of global
compact sets. There are no independently segmented geometry tiles, no missing
neighbor hulls and no halo-based local-diagram approximation. Raster I/O windows
are not geometry domains. Existing nearest-site sampling uses all global sites.
Its 32-row internal query batching does not change the site universe.

All candidate seed attempts, including failures, higher-order ties and repeated
discoveries, remain raw records. Spatial deduplication only merges numerical
solutions with the same active triple within 0.001 analysis pixel. No tau_s
medoid clustering is applied in M1. Mask-invalid solutions and singular or
higher-order ties are explicitly rejected/ambiguous. Finite grids can miss
small/degenerate cells. Sampled cell boundaries are illustrations, not exact
curve geometry or a complete mathematical GVD.

Estimated peak working RAM is several GiB for global segmentation; measured
pilot/full peaks and candidate sampling costs decide whether full execution is
safe. No repeated scale/segmentation selection based on query data is allowed.

## Isolation and reproducibility

Use scripts/run.ps1, which sets TEMP/TMP/TMPDIR, Python bytecode, matplotlib,
GDAL temporary and other library caches inside outputs/milestone_1/tmp, restoring
the caller environment afterwards. Python runs with -B, GDAL_PAM_ENABLED=NO,
PROJ_NETWORK=OFF. No sys.path/PYTHONPATH hacks or environment installations.

The verified repository .venv312 runs existing Feature 4 primitives. The existing
dataset preparation cache venv runs rasterio/pyproj in a separate read-only-input
subprocess. It is not modified. Input/output JSON and NPY exchange stays here.
Every run receives a fresh ID and exclusive output paths. Source hashes, frozen
config, input transforms, versions, timings, peak working set, statuses and
artifact hashes are recorded. Tests also use only this directory for artifacts.

Georeferencing consistency does not establish independently surveyed accuracy.
M1 does not read the query manifest or query GPS. Gallery coordinate metadata may
be read solely for reference-transform QC, never to select reference candidates.
