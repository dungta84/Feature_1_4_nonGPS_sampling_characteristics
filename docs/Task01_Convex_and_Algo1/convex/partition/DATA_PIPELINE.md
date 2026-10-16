# Step B — Data pipeline and provenance

Prepared **2026-10-09** from the implemented modules, source datasets and saved
execution records. This guide explains **where partition input comes from,
what actually runs, how outputs are validated, and where to find them**.
Use [CLI_DEMO.md](CLI_DEMO.md) to execute and demonstrate the pipeline, and
[TECHNICAL_REPORT.md](TECHNICAL_REPORT.md) for research results and complexity.

## Pipeline at a glance

```mermaid
flowchart TD
    A[Original Can Gio aerial JPEG] --> B[Historical segmentation and contour export]
    B --> C[C_k_crowns.geojson: 106 saved parent regions]
    C --> D[GeoJSON IDs and topology checks]
    D --> E[Step A CGAL validity and convexity]
    E --> F[Working copy: remove closing duplicate and normalize CCW]
    F --> G[Convex input: retain one piece]
    F --> H[Nonconvex input: Greene primary or explicit HM comparison]
    G --> I[Exact CGAL partition and piece verification]
    H --> I
    I --> J[Independent GEOS union, area, overlap and boundary checks]
    J --> K[Parent-labelled GeoJSON plus CSV and JSON]
    A --> L[Before and after aerial visualization]
    J --> L
    M[20 known convex controls and 26 constructed concave fixtures] --> D
```

The current Step B execution **starts at saved polygon coordinates**.
The aerial image supplies the display background; it does not supply new
segmentation or geometry. The historical image-to-segmentation route is
documented in [Step A DATA_PIPELINE](../check_convex/DATA_PIPELINE.md).
No Voronoi diagram, candidate extraction or Algorithm 1 is called here.

## 1. Inputs and their roles

| Input | Inventory | Purpose |
|---|---|---|
| [Historical crowns](../../../../experiments/algorithm_1/testing/phase_08_localization/results/trials/output_steps/C_k_crowns.geojson) | 106 simple hole-free Polygon features, IDs 1–106; 8,205 vertices excluding closure; all validated nonconvex | Actual full partition experiment |
| [Original aerial image](../../../../examples/rung-ngap-man-can-gio-viviu-14.jpg) | RGB JPEG, 876×1095 | Same before/after background |
| [Convex controls](../../../../tests/fixtures/convexity/synthetic_convex_polygons.geojson) | 20 known convex polygons, 420 vertices, 10 CW / 10 CCW | Verify that convex input remains one identical represented polygon |
| [Partition fixtures](../../../../tests/fixtures/partition/partition_cases.geojson) | 26 known concave polygons: L, U, plus 3 families × 8 sizes | Correctness teaching examples and scaling |
| [Fixture construction notes](../../../../tests/fixtures/partition/README.md) | Deterministic analytic construction; n=32–4096 | Explain independent expected labels |

The 39-component dataset is not the selected input: three regions contain
holes. Likewise, V_k files are Voronoi outputs, not canopy inputs. The saved
8,203-vertex fixed-heading dataset differs from this 8,205-vertex historical
dataset. Neither is substituted merely because IDs/counts look similar.

Synthetic labels are assigned from construction, not from the classifier.
Convex controls have exact-rational supporting-half-plane certificates.
Concave fixtures have explicit L/U recesses, positive-height x-monotone
sawtooth strips, or ordered-angle alternating-radius stars. Tests compare
CGAL results with these construction-defined expectations and reflex counts.
The deterministic partition generator also reproduces fixture bytes.

### Source identity

| Source | SHA-256 |
|---|---|
| Crown GeoJSON | `f30c79114ee490789b669fa70e4abbfd1dc450e7b2280d56b57ad30d9c5c4f52` |
| Aerial JPEG | `a887e13365ee9d3366bf62581de5f28232bd6be6414cb72556c2a3646b349589` |
| Convex controls | `c4a3dd5518266a4e7c2de35532b61fafcc56bcc54521bdf74faaba61ce1c3128` |

Every run records source hashes, input paths, selected IDs and native/runtime
versions. The saved Step B source manifest additionally records the new
fixture and implementation hashes. Historical source polygons and images
are not rewritten.

## 2. Coordinates and displayed labels

The aerial experiment uses local metre coordinates: lower-left origin,
x right/y up, extent **(0,87.6,0,109.5)**, assumed GSD **0.10 m/px**.
For pixel-centre row r, column c:

- x = (c + 0.5) × 0.10.
- y = (1095 − r − 0.5) × 0.10.
- Plot the unchanged image using upper image origin and the stated extent.

No geographic CRS or independently measured georeference is established.
Synthetic polygons use a separate artificial metre frame and no aerial
background. Sharing units does not establish shared physical provenance.

Before: green convex, orange nonconvex, gray invalid/unsupported, parent IDs.
After: all piece edges drawn in blue and fills grouped by original parent.
Parent colors can repeat; IDs establish identity. Zoom labels such as
**97.1** mean parent 97, piece 1. Their positions are interior display anchors,
not polygon vertices, canopy centres or localization candidates x*.
At most 24 largest pieces are labelled in a zoom, but every piece is drawn.

## 3. What executes

[Python adapter/CLI](../../../../python/gvd_uav/polygon_partition.py)
reads GeoJSON and reuses Step A identity/topology checks. Valid single rings
are copied into float64 arrays and passed through pybind11 to
[the C++ module](../../../../cpp/polygon_partition.cpp).

Native validation checks finite coordinates, enough distinct vertices,
nonzero representable area and polygon simplicity. Exactly one repeated
closing coordinate is removed and CW winding reversed **on the working copy**.
Repeated interior vertices, invalid IDs, self-intersection, degeneracy,
holes and multiple components are explicit failures/unsupported cases.
There is no input hull, snapping, buffering or silent geometry repair.

A valid convex ring returns one geometrically unchanged piece. A nonconvex
ring uses Greene by default. HM is selected only explicitly or via the
comparison CLI option; it is not an automatic fallback.

The EPECK kernel operates exactly on the supplied binary64 coordinates.
Output pieces retain existing source vertices and positive CCW rings.
Stable piece ordering assigns parent-local IDs; the same number across
different backends does not imply the same piece.

Region 47 needs one explicit subdivision of an output edge at an existing
exactly collinear source vertex. Raw/final validator status and insertion
count are recorded. Input geometry and piece count are unchanged; the final
CGAL validator must pass. Details are in the technical report.

## 4. Validation and testing

Every accepted partition must satisfy **both**:

1. Exact CGAL checks: simple convex positive-area pieces, valid partition,
   exact area preservation and no newly invented vertices.
2. Independent GEOS checks: union equals the original within declared area
   tolerance, no overlap excess, area-sum agreement and matching outer boundary.

Area tolerance is max(1e-9 m², 1e-10 × parent area); boundary tolerance is
1e-8 m. These do not override exact CGAL acceptance. Tiny-piece reporting uses
a different threshold, area < 0.001 × parent area; pieces are not discarded.

Actual execution order:
- L/U teaching examples and individual crowns 27, 64, 97, 90, 88, 2, 8.
- Serial batch of all 106 crowns with both backends.
- All 20 convex controls with both backends.
- Three concave families at eight sizes, 48 backend/case combinations.
- Full regression: **306 passed**, including 146 Step B tests, with eight
  existing dependency warnings, in 35.68 s.

Tests also cover winding/closure, collinear boundaries, tiny polygons,
narrow necks, invalid/unsupported geometry, exact T-junction handling,
input preservation, fixture reproduction and output conflicts.
A same-total-area negative test proves that area equality alone is insufficient.

## 5. Outputs and how to read them

All partition outputs belong under
[results/convex_partition/partition](../../../../experiments/trials/convex_partition/partition/).
Classification-only output belongs under its sibling check_convex directory.
**Partition convex_controls remains here**: it tests partition behavior on
convex input, not merely classification.

| Output relative to a backend run | Meaning |
|---|---|
| metrics/partition_regions.csv | One row per parent, validity, piece count, diagnostics and stage timings |
| metrics/partition_summary.json | Hashes/build, counts, failures, tolerances, fragmentation and full records |
| geometry/convex_pieces.geojson | Only accepted pieces, with parent_region_id, piece_id, display_id, area and algorithm |
| figures/01_regions_original.png and 02_regions_classified.png | Source/classified geometry before partition |
| figures/03_regions_convex_partitioned.png | Same original set with convex-piece boundaries |
| figures/04_before_after_comparison.png | Matched before/after extent and background |
| figures/zoom_region_XXX.png | Individual demonstration parent |
| scaling/metrics/scaling.csv and scaling_summary.json | Native median/P90, samples, ratios and normalized timing |
| scaling/figures/05_scaling_and_doubling.png and 06_normalized_scaling.png | Empirical growth, not a Big-O proof |

Actual full-run results: Greene **106 accepted → 4,115 pieces**, HM
**106 accepted → 4,417 pieces**, no failed IDs. Convex controls stay at one
piece. Greene has 926 tiny pieces; HM has 1,082. Exact-coordinate slivers are
reported rather than merged or hidden.

The dataset pipeline is reproducible from the saved source artifact; exact
historical segmentation regeneration remains unverified. Correct union
geometry does not establish descriptor quality, production latency or flight
localization accuracy. Pieces keep the original site ID and are not new
Voronoi sites.

## 6. Reorganized output locations

```text
results/convex_partition/
├── check_convex/
│   ├── metrics/                         # original classification CSV/JSON
│   ├── demo_run_convex/                  # 20 convex classification demo
│   ├── demo_run_non_convex/              # 106 nonconvex classification demo
│   └── documentation_audit_2026_10_09/  # dated Step A audit
└── partition/
    ├── preparation/metrics/             # environment/header/paper preparation evidence
    ├── step_b_2026_10_09/               # original Step B runs, unchanged bytes
    │   ├── teaching_L_U/
    │   ├── individual/
    │   ├── crowns_all/
    │   ├── convex_controls/
    │   ├── scaling/
    │   ├── scaling_smoke/
    │   ├── logs/
    │   └── evidence/
    └── reorganization_verification_2026_10_09/
```

The reorganization moves artifacts without rewriting them. Original paths
inside saved logs/JSON are historical execution paths; the migration mapping
supplies current locations. The previously missing 12 artifacts are not
restored or regenerated. New replay commands use fresh stage-specific output
directories; existing evidence stays intact.

