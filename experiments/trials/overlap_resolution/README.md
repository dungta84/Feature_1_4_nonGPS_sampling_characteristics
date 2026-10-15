# Canopy hull overlap resolution

Two isolated experiments resolve overlaps between convex hulls while protecting
the original canopy segmentation. All implementations, tests, caches, metrics,
geometry and figures live under this directory. Existing datasets and production
algorithms are read-only.

## Run

Run these commands in `Feature_1_4_nonGPS_sampling_characteristics/`, using the
already verified Python 3.12 environment. No package installation, native build,
`PYTHONPATH` or `sys.path` modification is required.

```powershell
# Both algorithms, real data and eight synthetic scaling/density cases.
.venv312/Scripts/python.exe -B -m experiments.overlap_resolution.compare

# Each algorithm has an independent benchmark entrypoint.
.venv312/Scripts/python.exe -B -m experiments.overlap_resolution.multi_source_bfs.benchmark
.venv312/Scripts/python.exe -B -m experiments.overlap_resolution.exact_edt.benchmark

# Fast pipeline check, or only the real-data case.
.venv312/Scripts/python.exe -B -m experiments.overlap_resolution.compare --suite smoke --warmups 0 --samples 1
.venv312/Scripts/python.exe -B -m experiments.overlap_resolution.compare --suite real

# Tests: pytest temp files and Matplotlib caches stay inside this experiment.
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
.venv312/Scripts/python.exe -B -m pytest experiments/overlap_resolution -p no:cacheprovider -q
```

Both benchmark entrypoints accept `--source`, `--hulls`, `--gsd`, `--warmups`,
`--samples`, `--suite {all,real,synthetic,smoke}`, `--output`, and `--no-figures`.
GeoJSON paths are resolved from the working directory. `--output` must be a fresh
directory below this experiment; existing destinations are never overwritten.
For `compare`, `--output` selects the comparison directory; the corresponding
algorithm runs still go into their respective `runs/` subfolders.

Default real inputs are the read-only `source.geojson` and
`convex_hull_raw.geojson` from the existing ConvexHull `run_2026_10_09_01`.
The default grid is 0.10 m/pixel, with snapped origin and extent covering all
hulls. The existing dataset produces a 1095×876 grid and 106 original region IDs.
This estimated scale does not establish independent georeferencing.

## Geometry and ownership contract

- Positive integer `region_id` values are preserved; 0 means background/unassigned.
- Originals may be non-convex, multipart, or contain holes. Each corresponding
  hull must be a valid convex, hole-free Polygon covering the original.
- Originals must not overlap in positive area. Shared boundaries are allowed.
- Original pixel **interiors** seed and lock ownership. Hulls use closed-set
  pixel-center coverage. A seedless original causes an error asking for finer GSD.
- Distances propagate over an unobstructed rectangular bounding box for each
  region. Other originals are not obstacles, but can never lose their ownership.
- Expansion ownership is restricted to hulls covering that pixel center. The two
  closest candidates are **distinct region IDs**, not two seed pixels.
- The primary policy leaves multiply covered expansion pixels unassigned when
  the two distances differ by **at most two pixels** (0.20 m at default GSD).
  Singly covered pixels and original pixels are always retained.
- Sensitivity policies use exact ties only, a one-pixel band, and full assignment.
  Full assignment breaks exact distance ties by the smallest original region ID.
  Exact-tie comparisons permit `1e-10` pixel floating tolerance.

Vector output for region k is:

`original_k ∪ ((assigned_expansion_pixel_cells_k ∩ hull_k) \ union_all_originals)`.

Cells are exact horizontal-run pixel rectangles; there is no marching-squares
interpolation, contour simplification, or seam erosion. Original geometry is
restored even when a small component or boundary was absent from raster sampling.
The project utility `masks_to_regions` is intentionally unsuitable here: it
calls `separate_touching`, which erases original pixels. Existing coordinate and
region-ID conventions are reused without changing those utilities.

Correctness uses GEOS double precision and an area tolerance of
`1e-9 m² + 1e-10 × reference area`. Reported raw area differences remain available.
Resolved outputs may be non-convex, have holes, or be multipart.

## What is measured

The standalone runs contain one case directory per real/synthetic scene, each
with `figures/`, `geometry/`, `metrics/`, and `logs/`. Figures include original /
overlapping hull / resolved overviews, the largest-overlap close-up, ambiguity
masks and junction overlays for every policy. Geometry includes GeoJSON originals,
input hulls, outputs and compressed ownership rasters with grid metadata.

Timing uses `perf_counter_ns`, five warmups and 31 samples. Each sample computes
distances, eligible best/second-best candidates and the primary-policy labels.
Allocation and Python orchestration are included; input preparation, validation,
vector/NPZ export, junction diagnostics and plotting are excluded and recorded
separately. Other policy rows reuse the same candidates and timing distribution;
they are not separately timed resolver runs. This compares the shipped Python
FIFO BFS with compiled SciPy EDT, so speed differences include backend overhead.

`metrics/manifest.json` records input hashes, versions, platform, settings and
work counters. `timings.json` contains every sample. Each policy has per-region
area/IoU CSVs and a junction JSON. `summary.json` contains correctness, loss
accounting and stage timings. Combined runs produce `comparisons/run_*/RESULTS.md`,
`comparison.csv`, run links and `runtime_area_comparison.png`.

Distinguish these quantities:

| Quantity | Meaning |
|---|---|
| Original canopy loss | Original geometry absent from its own resolved region; required to be negligible |
| Excess multiplicity | Sum of hull areas minus hull-union area; duplicated overlap cannot be retained twice |
| Ambiguous expansion loss | Hull area intentionally left empty by the ambiguity policy, excluding protected originals |
| Rasterization loss | Hull area not represented by any eligible pixel cell, excluding restored originals |
| Assignment-boundary loss | Remaining hull area lost when an assigned cell is clipped to its winning hull |

The latter three partition the unassigned hull-union area. Consequently, even
full assignment preserves the raster hull union but may leave small vector gaps
from sampling and clipping. Hull expansion discarded to resolve conflicts is not
loss of the original segmentation.

## Junctions and later Voronoi work

Local junctions are distinct positive IDs in a 3×3 neighborhood, clustered with
eight-neighbor connectivity per ID tuple. Three-region and higher-order junctions
are reported separately. Baseline/resolved matches require the same ID tuple and
a displacement of at most two pixels, using one-to-one shortest-distance matching.

The common exterior evaluator streams the four nearest distinct regions using
Euclidean EDT over the entire grid, regardless of which resolver produced the
labels. A triple witness is outside the continuous canopy union, has a raster
three-distance spread ≤2 pixels, and a fourth-region gap >2 pixels. Cluster
representatives are checked with direct Shapely distances to all continuous
regions; failed witnesses remain explicitly marked rather than counted as verified.

These are **approximate tie witnesses and local junctions, not certified paper
Voronoi candidates**. The current CGAL wrapper rejects shared boundaries, so no
production GVD call, boundary-refinement stage, or localization claim is included.
Original sites are protected; expansion may still change exterior candidates.
Retention results are measurements, not a topology guarantee.

See [COMPLEXITY.md](COMPLEXITY.md) for the precise bounds, and each algorithm's
README for its distance semantics. See [RESULTS.md](RESULTS.md) for the delivered run.
