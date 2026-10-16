# Task02 - data pipeline and provenance

Audited 2026-10-09 by reading existing source, reports and artifacts. The audit
did not rerun segmentation, regenerate polygons or change any dataset. Feature 1
here means Task02 Deliverable 1 Step A: convexity detection. Convex partitioning
is documented in [Step B DATA_PIPELINE](../partition/DATA_PIPELINE.md);
Algorithm 1 remains separate deferred work under Task02.

The reproducible classification input is the saved historical GeoJSON, not a
new segmentation of its background photograph. See [Step A](TECHNICAL_REPORT.md#initial-step-a-record-2026-10-08),
[the CLI demonstration](CLI_DEMO.md) and
[the full partition specification](../../IMPLEMENTATION_PLAN.md#step-b-contract-and-acceptance).

## Pipeline at a glance

```mermaid
flowchart TD
    A[Original Can Gio JPEG] --> B[load_rgb: decode RGB, float64 in 0..1]
    B --> C[segment_rgb: Lab/Otsu canopy mask and watershed labels]
    C --> D[find_canopy_regions: separate labels, contours, local coordinates]
    D --> E[Historical C_k_crowns.geojson: 106 saved canopy sites]
    E --> F[Current polygon_convexity CLI: validate and classify with CGAL]
    A --> G[Plot original photograph with saved polygon boundaries]
    F --> G
    F --> H[CSV diagnostics and JSON provenance/timings]
```

The upper route explains the historical construction. The current classifier
starts at the saved GeoJSON and only reads the JPEG for its overlay. It does
not call `segment_rgb`, construct a Voronoi diagram or create partition pieces.

## Stage A - original image to segmentation

The background is
[`examples/rung-ngap-man-can-gio-viviu-14.jpg`](../../../../examples/rung-ngap-man-can-gio-viviu-14.jpg):
JPEG, RGB, **876 pixels wide by 1095 high**, with no EXIF in the available file.
The assumed scale is **0.10 m/px**. The supporting experiment describes estimating
this scale from a boat's length; it is not independently measured georeferencing.
See [the numerical experiment source](../../../../experiments/algorithm_1/phase_08_localization/tex-examples/sections/numerical_experiments.tex)
and [paper notes](../../../PAPER_NOTES.md). The primary manuscript's 2048x1536 example
with ten manually selected disk sites is a different experiment.

The historical entry point is
[`examples/run_pipeline_steps.py`](../../../../experiments/algorithm_1/phase_08_localization/code/run_pipeline_steps.py):
`main()` selects this JPEG, fixes `GSD = 0.10`, and runs both
`SegmentationParams(region_mode="crowns")` and
`SegmentationParams(region_mode="components")`. Its `load_rgb()` call uses the
default `scale=1.0`: decode, retain three channels, convert to float64 and divide
by 255. It does not rescale the image on this path.

[`image_io.segment_rgb()`](../../../../python/gvd_uav/image_io.py) constructs the
fields and labels with these current defaults, also used by that entry point:

| Parameter | Value and meaning at GSD 0.10 |
|---|---|
| `veg_feature` | `"lab"`: smoothed CIELAB greenness `v = -a*` |
| `veg_threshold` | `None`: Otsu threshold calculated for this image |
| `feature_sigma_m` | 0.10 m, Gaussian sigma 1 px |
| `phi_softness` | 2.0: `Phi = 1/(1+exp(-(v-t)/2))` |
| `open_radius_m` | 0.20 m, disk radius 2 px for binary opening |
| `min_crown_m2` | 1.5 m², 150 px for small-component removal/hole filling |
| `dist_sigma_m` | 0.20 m, sigma 2 px on the canopy distance transform |
| `marker_h_m` | 0.10 m, h-maxima threshold |
| `marker_min_distance_m` | 3.0 m, 30 px between retained marker centroids |
| `region_mode` | `"crowns"` for the selected dataset |

The binary canopy is `v > t`, followed by binary opening, removal of small
8-connected foreground components, and removal of small background components
through inversion. This preprocessing already changes the raw threshold mask;
it is part of historical segmentation, not a classifier operation. Marker
components are ordered by descending distance intensity and centroid, nearby
centroids are suppressed, and rounded centroid pixels become integer markers.
Crowns use `watershed(-dist_s, markers, mask=canopy)`. Components instead use
`measure.label(canopy, connectivity=2)` without watershed splitting.

Excess Green supplies the appearance field `G`, not the historical Lab canopy
threshold: chromatic channels are formed with denominator `R+G+B+1e-6`, ExG is
Gaussian smoothed, and `G = clip(ExG,0,1.5)/1.5`. The alternative `"hsv"` mode
uses a soft hue/saturation window, with hue 55..170 degrees, saturation 0.30,
soft widths 4.0 degrees/0.03, and a 0.5 occupancy threshold. It is available
in source, but does not describe the selected historical crown export. The
general `ReferenceMap` default is HSV/components; the fixed-heading evaluation
explicitly chooses Lab/crowns. See the
7 October report (intentionally deleted by owner; historical reference: `BAO_CAO_TIEN_DO_07_10_2026.md`).

`segment_rgb()` also detects an ancillary water region from low ExG,
saturation below 0.45 and value above 0.25, then opening/largest-component
selection. Water detection is not an input requirement for Step A convexity.

## Stage B - instance labels to saved polygons

The source route is
[`canopy_regions.find_canopy_regions()`](../../../../python/gvd_uav/canopy_regions.py)
to [`uav_localization.masks_to_regions()`](../../../../python/gvd_uav/uav_localization.py),
then `region_geometry()` and `CanopyRegions.to_geojson()`:

1. `separate_touching()` copies labels and removes pixels that are 4-adjacent
   to another positive label. The rule acts symmetrically on both labels.
2. Each remaining nonzero label supplies a region ID. Regions with fewer than
   `min_pixels=4` pixels are omitted during polygon extraction; this filter is
   separate from the earlier 150-pixel mask filter.
3. Each binary instance mask is padded by one pixel and passed to
   `measure.find_contours(..., 0.5)`. The padded contour offset is removed and
   its closing duplicate omitted from the in-memory `Region` ring.
4. Fractional contour row/column coordinates are converted to the local metre
   frame. `_drop_collinear()` iteratively removes vertices using
   `abs(cross) > 1e-12` as its keep rule. Its comment describes exact collinearity
   on the half-pixel lattice, but the implementation has that numerical
   threshold. There is no Douglas-Peucker or other general simplification.
5. `Region` stores float64 `(n,2)` rings without a repeated closure and can
   represent holes or multiple components. `region_geometry()` assembles rings
   by symmetric difference. It conditionally invokes `shapely.make_valid()`
   for an invalid individual ring. Historical reports do not log whether this
   branch ran for each region; a blanket claim of no historical repair is
   therefore unsupported.
6. `find_canopy_regions()` reports validity, areas, holes/components, removed
   separation pixels, overlaps and gaps. The exporter writes a GeoJSON
   `FeatureCollection` with `region_id`, `area_m2` and Shapely-mapped geometry.
   Exported rings repeat their first coordinate for closure. No CRS/GSD/domain
   metadata is embedded in these GeoJSON files.

The selected artifact is
[`examples/output_steps/C_k_crowns.geojson`](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/output_steps/C_k_crowns.geojson):
**106 hole-free single Polygon features, IDs 1..106, 8,205 vertices excluding
closure**. Minimum/median/maximum per-region counts are **12 / 61 / 361**.
The comparison
[`C_k_components.geojson`](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/output_steps/C_k_components.geojson)
has 39 regions and 7,566 vertices across exterior/interior rings; three regions
contain holes. It is not an interchangeable input for the initial hole-free
Step A classifier.

`V_k_crowns.geojson` and `V_k_components.geojson` in the same directory are
Voronoi cells, not canopy sites `C_k`. They should not replace the selected input.

### Coordinate and overlay contract

[`GeoRaster`](../../../../python/gvd_uav/data_types.py) supplies a local origin
`(0,0)` at the lower-left image corner, x increasing right, y increasing up.
For pixel-centre indices `(r,c)` and height `H`:

```text
x = (c + 0.5) * 0.10
y = (H - r - 0.5) * 0.10
H = 1095; image domain = (0,87.6,0,109.5) in nominal metres
pixel-edge col = x/0.10; pixel-edge row = 1095-y/0.10
pixel-centre col = x/0.10-0.5; pixel-centre row = 1095-y/0.10-0.5
```

Contour coordinates use fractional `r,c` in the same conversion. Draw the
unchanged RGB with `imshow(..., origin="upper", extent=(0,87.6,0,109.5))` and
plot the supplied world coordinates on metre axes. Do not assign EPSG:4326
based on the `.geojson` suffix, infer a geographic north direction from y up,
resize the photograph or change polygon coordinates to bypass an image check.

### What historical provenance establishes

[`steps_report.json`](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/output_steps/steps_report.json) records
CGAL 5.6, GSD 0.1, 106 crowns/8,205 boundary sites and 6,741 separation pixels
removed; the components count is 39. The
[saved run log](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/output_steps/run_log.txt) agrees with the
region counts and records the original output location under a Linux checkout.
The source entry point explains the route and current default parameters.
These are verifiable historical evidence, not a newly reproduced segmentation.

The later
[`results/fixed_heading_2026_10_04_verified/map/canopy_regions.geojson`](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/fixed_heading_2026_10_04_verified/map/canopy_regions.geojson)
has 106 regions but **8,203** vertices, with 6,729 separation pixels removed in
its map report. Its geometry matches the other two saved fixed-heading maps
byte-for-byte, but differs from the selected historical crown file. The
7 October report (intentionally deleted by owner; historical reference: `BAO_CAO_TIEN_DO_07_10_2026.md`)
also records 8,203 sites for its reference experiment. The cause of the two-
vertex difference is not established by the available run records.

No complete historical Python/scikit-image/SciPy dependency snapshot or saved
pre-separation instance-label array is provided in `examples/output_steps/`.
Exact regeneration of the 8,205-vertex export from the current environment is
therefore unverified. Do not run `run_pipeline_steps.py` during this handoff:
it writes directly into the historical output directory and also computes
Voronoi/candidate results. Classification is reproducible by reading the
preserved artifact instead.

All source SHA-256 values are recorded in the
[dataset inventory](#dataset-inventory-and-source-hashes).

## Stage C - saved polygons to CGAL classification

[`polygon_convexity.classify_geojson()`](../../../../python/gvd_uav/polygon_convexity.py)
retains each original ID, rejects malformed/duplicate IDs, and reports holes or
MultiPolygon topology explicitly as unsupported. Supported single-ring
features are converted to float64 and sent through `classify_polygon()` to
the existing pybind11 extension. The native classifier checks validity and
uses CGAL `Polygon_2::is_convex()`; it only removes the exact closing duplicate
and reverses CW winding on a working copy. It does not call the historical
segmentation/repair code described in Stages A/B. Collinear vertices remain.

Detailed native validation, return fields and complexity are covered by
[the technical report](TECHNICAL_REPORT.md#3-input-contract-and-actual-validation-order). The verified historical dataset classification
is 106 valid / 0 convex / 106 nonconvex. Synthetic positive controls are
separate from aerial provenance; see
[the synthetic fixture inventory](../../../../tests/fixtures/convexity/README.md).

## Stage D - classification records to evidence

[`polygon_convexity.run_classification()`](../../../../python/gvd_uav/polygon_convexity.py)
parses the supplied GeoJSON, classifies features and obtains repeated native
timings. It uses `_plot_classification()` for the aerial overlay, `csv.DictWriter`
for diagnostics and `json.dump` for the summary:

| Output relative to `--out` | Contents and producing code |
|---|---|
| `figures/02_regions_classified.png` | `_plot_classification()`: original RGB, saved polygon boundaries, colour/status legend, IDs and metre axes |
| `metrics/convexity_classification.csv` | One feature record: ID, vertex/reflex counts, validity/convexity, area, diagnostic status/reason, normalization flags and native timing columns |
| `metrics/convexity_summary.json` | Input/image paths and SHA-256, IDs, assumed local coordinate metadata, backend/runtime, counts, failures, normalization and timing summaries |

The overlay uses green for convex, orange for nonconvex, gray for
invalid/unsupported. IDs are anchored at the first stored exterior coordinate
`v0`, without estimating a centre. This anchor is a display choice: `v0` is
the contour/serialization start, not a special geometric feature, candidate
`x*`, or manually annotated point. The original JPEG has no visible polygon
or vertex annotations. Older `run_pipeline_steps.py` dots mark Voronoi vertices
and retained candidates, not polygon vertices.

The historical `results/convex_partition/figures/vertex_annotation_demo.png`
was an ad-hoc explanatory illustration created in the prior session; the
file is currently unavailable and is retained as a plain-text reference. No saved
generator or replay command for that exact aerial-vertex illustration was found
in repository Python/Markdown files. Its mere presence is not reproducibility
evidence or ground-truth vertex annotation. The separate saved
[`examples/plot_convexity_fixture.py`](../../../../experiments/trials/convex_partition/code/plot_convexity_fixture.py)
does reproducibly mark all vertices and `v0` for synthetic fixtures; it is not
the generator of the aerial-vertex illustration.

The CLI protects its three known output targets and refuses to overwrite an
existing result. Choose a new `--out` directory. The CLI has a fixed 876x1095
background/domain and no no-image option; its title/coordinate metadata retain
the historical aerial wording even with a synthetic canvas. The dedicated
synthetic overview has accurate synthetic labels. These limitations are
documented in [the CLI guide](CLI_DEMO.md).

Only validation/convexity records and the classified before image are available
from this command. It exports no polygon pieces, partitioned after image or
Algorithm 1 result. Stage A/B historical reproduction and the ad-hoc aerial
vertex-demo replay remain provenance gaps; neither gap blocks reading and
classifying the hash-identified saved crown dataset.

## Dataset inventory and source hashes

All entries below are GeoJSON FeatureCollections. Counts exclude repeated closing coordinates. `C_k` denotes input canopy sites; `V_k` denotes Voronoi cells and must not be substituted for those sites. No listed saved polygon dataset contains a MultiPolygon feature. Geometry counts for ancillary files are inventory observations, not fresh CGAL classifications of those files.

| Dataset | Polygons / IDs | Exterior vertices | Hole vertices / holes | Role |
|---|---:|---:|---:|---|
| [examples/output_steps/C_k_crowns.geojson](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/output_steps/C_k_crowns.geojson) | 106 / 1–106 | 8,205 | 0 / 0 | Exact historical Step A input. |
| [examples/output_steps/C_k_components.geojson](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/output_steps/C_k_components.geojson) | 39 / 1–39 | 6,556 | 1,010 / 20 | Connected-component alternative; whole holed regions are unsupported. |
| [examples/output_steps/V_k_crowns.geojson](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/output_steps/V_k_crowns.geojson) | 106 / 1–106 | 25,301 | 0 / 0 | Voronoi output, not canopy input. |
| [examples/output_steps/V_k_components.geojson](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/output_steps/V_k_components.geojson) | 39 / 1–39 | 10,671 | 0 / 0 | Voronoi output, not canopy input. |
| [results/fixed_heading_2026_10_04/map/canopy_regions.geojson](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/fixed_heading_2026_10_04/map/canopy_regions.geojson) | 106 / 1–106 | 8,203 | 0 / 0 | Different canopy export; do not replace the historical input. |
| [results/fixed_heading_2026_10_04/map/river.geojson](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/fixed_heading_2026_10_04/map/river.geojson) | 1 / no region ID | 3,573 | 226 / 2 | Holed river geometry; unsupported whole set and missing required ID. |
| [tests/fixtures/convexity/synthetic_convex_polygons.geojson](../../../../tests/fixtures/convexity/synthetic_convex_polygons.geojson) | 20 / 1–20 | 420 | 0 / 0 | Independent convex positive controls. |

The fixed-heading canopy and river files each have two byte-identical copies at [results/fixed_heading_2026_10_04_verified/map/](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/fixed_heading_2026_10_04_verified/map) and [results/fixed_heading_single_2026_10_04/map/](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/fixed_heading_single_2026_10_04/map). All six exact paths remain separate saved experiment artifacts. The three canopy copies share one hash and differ from the 8,205-vertex historical crown dataset. Do not identify dataset versions by polygon count or IDs alone.

Component holes occur in region **1 (11 holes), 5 (5 holes) and 30 (4 holes)**. Thus 36 components have no holes and three require explicit unsupported status if processed as whole regions. Passing only a holed exterior would change the represented set.

### Source SHA-256 values

These hashes were read from the actual files and compared with saved classification provenance where applicable.

| Source | SHA-256 |
|---|---|
| Historical `C_k_crowns.geojson` | `f30c79114ee490789b669fa70e4abbfd1dc450e7b2280d56b57ad30d9c5c4f52` |
| `C_k_components.geojson` | `1f0fbc5f438319a98125b940254da255ce7772242d079d5a7251e3e06a1506d3` |
| `V_k_crowns.geojson` | `fa7f58384142a13f416bdb034af3e436ecbea1b3293aae4fd18ab463202971b5` |
| `V_k_components.geojson` | `456ed6a1d80de600c66f888cb394671b54212f502e942b1bceb6268d595cf20e` |
| Each fixed-heading canopy copy | `d7b99ef9b5b91bc9a338841c847312118c9e0df29b582a6a6c8cf7776d4a242c` |
| Each fixed-heading river copy | `1e48964f9eb28accea8f3d0a4ec6735da9d9aedc21e877eb2f315bc56c411bd8` |
| Synthetic fixture GeoJSON | `c4a3dd5518266a4e7c2de35532b61fafcc56bcc54521bdf74faaba61ce1c3128` |
| [Original aerial JPEG](../../../../examples/rung-ngap-man-can-gio-viviu-14.jpg) | `a887e13365ee9d3366bf62581de5f28232bd6be6414cb72556c2a3646b349589` |
| [Synthetic white coordinate canvas](../../../../tests/fixtures/convexity/coordinate_canvas.png) | `6b7625a5cb8aafe3c60287f1b66c1e7c7276d8ac715946a56ef0b683f640c03a` |

### Coordinate systems and image placement

Historical example and fixed-heading maps use a local planar metre frame: lower-left origin, x right and y up, domain `(0, 87.6, 0, 109.5)`. GeoJSON files do not declare a CRS; these coordinates are not longitude/latitude. The 876 × 1095 aerial JPEG is plotted with `origin="upper"` and that extent. The 0.10 m/px GSD is an assumed experiment scale, not surveyed georeferencing. Pixel-centre mapping is `x=(c+0.5)*0.1`, `y=(1095-r-0.5)*0.1`.

The synthetic fixture declares an artificial local metre frame and the same domain for presentation. Its 876 × 1095 RGB canvas is entirely white and generated locally; it is not aerial imagery and does not establish GSD. The fixture generator rounds its own analytic circle/ellipse samples to six decimal places during construction. It does not round, snap or repair original datasets.

Temporary pytest maps also exist under `.tmp_build/pytest-of-mainuser/pytest-0/`. They are synthetic test byproducts, not reference inputs. The observed `map0/canopy_regions.geojson` has 27 polygons/2,370 vertices, `map0/river.geojson` has one polygon/1,929 vertices/six holes, `test_cli_build_and_localize0/m/canopy_regions.geojson` has 35 polygons/2,635 vertices, and that directory's `river.geojson` has one polygon/2,768 vertices/nine holes. Temporary paths can change between test runs; the stable historical and checked-in synthetic inputs above are the handoff inputs.
