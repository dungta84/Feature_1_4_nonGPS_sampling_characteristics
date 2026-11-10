# Task02 - technical report

Audited 2026-10-09 (Asia/Saigon). This handoff describes **Task02, Deliverable 1, Step A: convexity detection**. Convex partitioning and Algorithm 1 are not implemented by this step.

The existing classifier independently finds **106 valid, 0 convex and 106 nonconvex historical crowns**, with no invalid or unsupported records. The independent synthetic positive controls produce **20 valid convex polygons**. The documentation audit reran the existing CLI and full test suite into fresh evidence directories; it did not alter source code, fixtures, original imagery, environments or prior results.

Scope and prior records: repository instructions (`AGENTS.md`, historical local file), [repository README](../../../../README.md), [documentation index](../../../README.md), [Deliverable 1 specification](../../IMPLEMENTATION_PLAN.md#step-b-contract-and-acceptance), [original Step A record](#initial-step-a-record-2026-10-08), and [tested CLI demonstration](CLI_DEMO.md).

## 1. Implementation and build inventory

| File | Implemented responsibility |
|---|---|
| [cpp/polygon_convexity.h](../../../../cpp/polygon_convexity.h) | Result and backend metadata structures; native function declarations. |
| [cpp/polygon_convexity.cpp](../../../../cpp/polygon_convexity.cpp) | Exact CGAL validation, orientation normalization, `Polygon_2::is_convex()`, reflex counting and native timing. |
| [cpp/bindings.cpp](../../../../cpp/bindings.cpp) | Additive `_gvd_engine.classify_polygon()` and `convexity_backend_info()` bindings; input copying and GIL release around native work. |
| [python/gvd_uav/polygon_convexity.py](../../../../python/gvd_uav/polygon_convexity.py) | GeoJSON parsing, ID/topology handling, numeric input checks, repeated measurements, CSV/JSON export, image overlay and module CLI. |
| [CMakeLists.txt](../../../../CMakeLists.txt) | C++17; CGAL and pybind11 discovery; classifier source added to the existing `_gvd_engine` target. |
| [pyproject.toml](../../../../pyproject.toml) | scikit-build-core backend, Python/runtime requirements, test/plot extras, Release build and persistent `build/{wheel_tag}` cache. |
| [requirements.txt](../../../../requirements.txt) | Personal runtime/test/plot pins matching the audited `.venv312`; pyproject remains the package contract. |
| [tests/test_polygon_convexity.py](../../../../tests/test_polygon_convexity.py) | Hand-verified geometry, failures, preservation and report/export checks. |
| [tests/test_convexity_fixtures.py](../../../../tests/test_convexity_fixtures.py) | Independent positive-control certificates, CGAL agreement, generator reproduction and synthetic canvas checks. |

Existing Voronoi functions remain separate. The classifier does not call the segment Delaunay engine, create Voronoi sites, rerun segmentation, or produce partition pieces.

### Current environment versus saved build evidence

Live `.venv312` imports on Windows 11 reported:

| Component | Observed version/configuration |
|---|---|
| Python / package | Python `3.12.13`; `gvd-uav 0.1.0`. |
| Native CGAL | `6.2.1-I-900`. |
| Native kernel | `CGAL::Exact_predicates_exact_constructions_kernel` (EPECK). |
| Native compiler | MSVC `_MSC_FULL_VER=195136260`; compiler cache gives `19.51.36260.0`. This is the extension compiler, distinct from the compiler used to build the Python interpreter. |
| C++ / build / clock | `_MSVC_LANG=201703`, C++17; `Release (NDEBUG)`; `std::chrono::steady_clock`. |
| Build Python packages | `scikit-build-core 1.1.1`, `pybind11 3.1.0`. |
| Runtime geometry/image packages | NumPy `2.5.3`, SciPy `1.18.1`, scikit-image `0.26.0`, Shapely `2.1.2`, Pillow `12.3.0`. Shapely is a legacy pipeline dependency, not this classifier. |
| Test / plotting | pytest `9.1.1`, Matplotlib `3.11.2`. |

The existing [CMake cache](../../../../build/cp312-cp312-win_amd64/CMakeCache.txt) records CMake `4.4.4`, generator `Visual Studio 18 2026`, platform `x64`, and vcpkg `x64-windows-static-md`. [Compiler metadata](../../../../build/cp312-cp312-win_amd64/CMakeFiles/4.4.4/CMakeCXXCompiler.cmake) records the extension compiler. These are saved build facts, not a new build performed in this audit.

`cmake` is neither on the audited plain PowerShell PATH nor installed as a `.venv312` Python distribution. The cache's CMake executable points to an earlier temporary isolated build environment. The native import and tests work; these observations do not establish that a clean rebuild will run from this plain shell without following the [Windows setup guide](../../../WINDOWS_SETUP_NGHIA.md). No installation or rebuild was performed during this documentation audit. The older [preparation build log](../../../../results/convex_partition/partition/preparation/metrics/build.log) used CMake `4.3.1`; the original `build_environment_2026_10_08.log` contains an earlier failed attempt. Neither should be treated as the latest classifier build evidence.

Manifest requirements are broader than the observed environment: CMake minimum `3.20`, C++17, Python `>=3.9`, scikit-build-core `>=0.10`, pybind11 `>=2.12`, runtime NumPy/SciPy/scikit-image/Shapely/Pillow, optional pytest and Matplotlib. This audit validates the listed Windows/Python 3.12 environment, not every supported-version combination.

## 2. Dataset provenance

The complete GeoJSON inventory, source SHA-256 values, hole counts,
alternate exports and coordinate conventions are maintained in
[DATA_PIPELINE.md](DATA_PIPELINE.md#dataset-inventory-and-source-hashes).
The classifier uses the historical 106-crown export, not the later
8,203-vertex map or its Voronoi cells.

## 3. Input contract and actual validation order

The Python GeoJSON API requires a FeatureCollection with a feature list. Each feature must have a **unique JSON integer `region_id`**; booleans, floats, strings, missing IDs and every occurrence of a duplicate ID are invalid. Feature-level errors produce a record with `feature_index`; malformed top-level collections raise `ValueError` instead of creating artifacts.

Only a `Polygon` with exactly one exterior ring is supported. A hole-bearing polygon returns `unsupported_holes`; `MultiPolygon` returns `unsupported_multi_components`; other geometry types return `unsupported_geometry_type`. The exterior is never substituted for a holed region and multiple components are never concatenated. Unsupported status is a capability statement, not a claim that the input's geometry is invalid.

For a supported ring, the implementation executes this order:

1. Python checks a numeric `(N,2)` input, converts it to contiguous float64, and treats an empty list as `(0,2)`. Ragged/nonnumeric/wrong-dimensional input returns `invalid_coordinates`.
2. pybind11 verifies `(N,2)`, copies coordinates into a native vector, then releases the GIL for native processing. The caller's vertices remain unchanged.
3. Native validation starts its monotonic timer and makes another working copy. If first and last pairs are exactly equal, remove **one** last coordinate and record `closing_vertex_removed`. No tolerance is used.
4. Reject NaN/Inf. Build an exact-equality set of finite input double pairs; require at least three distinct vertices, then reject any remaining repeated vertices. Signed zeros compare as the same geometric coordinate.
5. Construct EPECK points. Reject an all-collinear ring before calling simplicity. Otherwise call `Polygon_2::is_simple()` and reject boundary intersections or touches.
6. Only after simplicity, compute exact signed area. Reject exact zero area. Convert absolute area to double for reporting; reject overflow/underflow that cannot produce a finite positive float64 area (`invalid_area_range`). This reporting-range rejection does not assert that the exact mathematical set is empty.
7. Record original CW/CCW orientation and reverse only the native polygon's working copy when CW. Stop the validation timer after normalization.
8. Time only `polygon.is_convex()`. Then separately count reflex turns using exact CGAL orientations of cyclic triples in the normalized CCW polygon.
9. The GeoJSON wrapper requires an explicit exact closing duplicate. A ring that passes native checks but was unclosed returns `invalid_ring_not_closed`; convexity, reflex and area fields are nulled. The lower-level ring API intentionally accepts unclosed `(N,2)` rings.

The first applicable status wins: ID checks precede topology checks; insufficient distinct vertices precede repeated-vertex errors; all-collinear failure precedes simplicity. No input is silently repaired, deduplicated, snapped, simplified, filled or dropped.

### Precision and geometric meaning

The production input path parses JSON into Python numbers and passes float64 coordinates to EPECK. Exact predicates and constructions apply to those represented **binary64 coordinates**, not to an imagined infinitely precise decimal or analytic input. CGAL documents support for double-coordinate construction and exact predicates/constructions in [the EPECK reference](https://doc.cgal.org/latest/Kernel_23/classCGAL_1_1Exact__predicates__exact__constructions__kernel.html).

Area is computed exactly internally but returned as float64; CSV/JSON areas are reporting approximations. Validation uses no arbitrary area threshold. In a simple CCW polygon, a `RIGHT_TURN` is a reflex vertex; `COLLINEAR` contributes zero reflex vertices and remains in the vertex count. A valid polygon's convexity agrees with zero reflex vertices; invalid/unsupported input has no convexity label.

## 4. API and diagnostics

`gvd_uav._gvd_engine.classify_polygon(vertices)` takes one float64-compatible `(N,2)` array and returns a dictionary. Direct binding shape errors raise `ValueError`. `gvd_uav.polygon_convexity.classify_polygon(vertices, region_id=...)` adds identity and converts Python coordinate-format errors into diagnostic records. `classify_geojson(document)` returns one record per feature in input order.

| Return field | Meaning |
|---|---|
| `n_vertices`, `n_distinct_vertices` | Working-ring count after one closure removal; finite-coordinate equality count. Distinct count is null for nonfinite native input. Python/topology failures can have null counts. |
| `is_valid`, `is_convex` | Acceptance boolean; nullable CGAL convexity. `None` is not a nonconvex result. |
| `n_reflex_vertices`, `area` | Nullable reflex count and positive float64 area in the supplied squared units. |
| `validation_status`, `reason` | Explicit status and diagnostic text; valid status is `valid` with empty reason. |
| `closing_vertex_removed`, `original_winding`, `orientation_reversed` | Normalization provenance; original winding is null until established. |
| `validation_time_us`, `convexity_time_us`, `reflex_time_us` | Separate native intervals. Uncomputed stages are null; native validation time exists even when native validation fails. Python/topology failures have null native timings. |
| `region_id`, `feature_index` | Python identity and GeoJSON input position; not native geometry outputs. |

Native invalid statuses are `invalid_nonfinite_coordinates`, `invalid_insufficient_vertices`, `invalid_repeated_vertices`, `invalid_degenerate`, `invalid_not_simple`, and `invalid_area_range`. Python adds `invalid_coordinates`, `invalid_region_id`, `invalid_feature`, `invalid_geometry`, and `invalid_ring_not_closed`, plus the three unsupported statuses above.

`convexity_backend_info()` returns `cgal_version`, `kernel`, `compiler`, `compiler_version`, `cpp_standard`, `build_type` and `clock`. Build type reflects the compiled `NDEBUG` macro; it is not a runtime compiler probe.

The CLI flags are `--geojson`, `--image`, `--out`, `--repetitions` and `--warmups` (plus help). Defaults select the historical crown GeoJSON, original aerial JPEG, `results/convex_partition/check_convex`, 100 repetitions and five warmups. **There is no no-image or force-overwrite mode.** Image dimensions must be 876 × 1095. The synthetic CLI uses the white coordinate canvas; a separate [overview utility](../../../../experiments/trials/convex_partition/code/plot_convexity_fixture.py) supplies correctly titled synthetic presentation.

Before processing, the CLI refuses an existing target CSV, JSON or PNG. CSV/JSON use exclusive creation. The figure is saved after the existence guard. Output is not a transactional three-file bundle: a later failure can leave partial new artifacts. Use a fresh destination rather than deleting prior evidence. CLI exits are **0** for no failures, **1** for recorded invalid/unsupported features, and **2** for parsing, file, configuration or execution errors.

## 5. Results and verification evidence

The current audit evidence root is [results/convex_partition/check_convex/documentation_audit_2026_10_09/](../../../../results/convex_partition/check_convex/documentation_audit_2026_10_09). UTC generation times fall on October 8; local verification dates are October 9 at UTC+07.

| Current audit result | Historical crowns | Synthetic controls |
|---|---:|---:|
| Total / valid / invalid / unsupported | 106 / 106 / 0 / 0 | 20 / 20 / 0 / 0 |
| Convex / nonconvex | 0 / 106 | 20 / 0 |
| Vertices min / median / max / total | 12 / 61 / 361 / 8,205 | 3 / 6 / 100 / 420 |
| Reflex vertices min / median / max / total | 2 / 26.5 / 175 / 3,746 | 0 / 0 / 0 / 0 |
| Closing coordinates removed | 106 | 20 |
| Original winding | 106 CW | 10 CW, 10 CCW |
| Working copies reversed | 106 | 10 |
| Invalid IDs / failure records | None | None |

Current outputs: real [CSV](../../../../results/convex_partition/check_convex/documentation_audit_2026_10_09/real/metrics/convexity_classification.csv), [JSON](../../../../results/convex_partition/check_convex/documentation_audit_2026_10_09/real/metrics/convexity_summary.json), [overlay](../../../../results/convex_partition/check_convex/documentation_audit_2026_10_09/real/figures/02_regions_classified.png); synthetic [CSV](../../../../results/convex_partition/check_convex/documentation_audit_2026_10_09/synthetic/metrics/convexity_classification.csv), [JSON](../../../../results/convex_partition/check_convex/documentation_audit_2026_10_09/synthetic/metrics/convexity_summary.json), [classification plot](../../../../results/convex_partition/check_convex/documentation_audit_2026_10_09/synthetic/figures/02_regions_classified.png). Reading the actual CSVs confirmed their row counts, validity/convexity flags and vertex/reflex totals against the JSON summaries.

The original [Step A metrics](../../../../results/convex_partition/check_convex/metrics/convexity_summary.json) and CLI demonstration verification (historical artifact currently unavailable) remain separate historical evidence. Matching classification counts across these runs were observed; timings differ between executions.

### Independent synthetic expectations and tests

The [fixture inventory](../../../../tests/fixtures/convexity/README.md) specifies triangles, rectangles, regular sample polygons, affine ellipse polygons, irregular pentagon/heptagon, and two collinear-boundary examples. IDs 11 and 12 retain two and three collinear boundary vertices respectively; IDs 19 and 20 each have 100 vertices.

Expected labels come from construction and [a standard-library exact-rational certificate](../../../../tests/fixtures/convexity/generate_convex_fixtures.py), independent of CGAL and Shapely. `Fraction(float)` describes the stored binary64 values exactly. The certificate checks finite/distinct vertices, nonzero signed area, every vertex against every edge's supporting interior half-plane, and every nonadjacent edge pair for intersection. Collinear boundary vertices are allowed. Its O(n²) work validates fixture expectations and is separate from the production classifier's complexity. Twenty CGAL results match twenty independently established convex labels; the prior expected-versus-CGAL table (historical artifact currently unavailable) records each agreement.

Hand fixtures exercise convex triangle/rectangle, concave L/U, both windings, exact closure removal, preserved arrays, collinear edges, nonzero-area crossing, degeneracy, repeated vertices, NaN/Inf and tiny positive area. GeoJSON/export checks cover topology rejection, bad/duplicate IDs, dimensional/numeric errors, unclosed rings, explicit malformed geometry records, source preservation and output-conflict protection. Certificate negative controls include concavity, crossing, zero area, repeats and a tiny inward dent; a constant positive-label certificate cannot pass them.

| Verification record | Full suite | Warnings | Elapsed | Evidence |
|---|---:|---:|---:|---|
| Original Step A, before synthetic fixture task | 130 passed | 8 | 13.49 s | [Step A record](#initial-step-a-record-2026-10-08). |
| Prior synthetic/CLI task | 160 passed | 8 | 15.79 s | Saved CLI-demo pytest log (historical artifact currently unavailable). |
| Current documentation audit | **160 passed** | **8** | **15.20 s**, exit 0 | [Fresh full-suite log](../../../../results/convex_partition/check_convex/documentation_audit_2026_10_09/metrics/full_pytest.log). |

The eight warnings are existing scikit-image/NumPy deprecations, not classifier failures. The prior fixture-focused run passed 30 tests; the original Step A introduced 37 tests. These are chronological verification records, not different current pass totals.

Output-layout maintenance: classification artifacts now live under
`results/convex_partition/check_convex/`. Four references to missing older
CLI-demo records are retained as plain text instead of broken links. Their
dates and test counts above are historical records, not fresh executions.
The partition stage has its own [data pipeline](../partition/DATA_PIPELINE.md)
and [technical report](../partition/TECHNICAL_REPORT.md).

## 6. Complexity and timing boundaries

[CGAL's Polygon_2 reference](https://doc.cgal.org/latest/Polygon/classCGAL_1_1Polygon__2.html) documents delegation to the sequence algorithms. Inspection of [the official CGAL 6.2.1 implementation](https://raw.githubusercontent.com/CGAL/cgal/v6.2.1/Polygon/include/CGAL/Polygon_2/Polygon_2_algorithms_impl.h) shows a cyclic traversal for `is_convex_2()` with constant predicate work per visited vertex and early failure exits. **O(n) worst-case predicate operations is inferred from that authoritative implementation**, after a simple polygon has been established. It is not a measured scaling law.

[CGAL's global-function documentation](https://doc.cgal.org/latest/Polygon/group__PkgPolygon2Functions.html) explicitly describes `is_simple_2()` as an **O(n log n) plane sweep**. This implementation also builds an O(n log n) distinct-vertex set. Area, all-collinear checks, winding normalization and reflex counting are O(n). JSON reading/parsing is O(B) in input bytes; conversion and binding copies are O(N) for all vertices. Exact arithmetic cost depends on coordinate bit complexity, so predicate-operation bounds do not imply constant wall time for arbitrary numeric inputs.

| Measurement | Actual boundary |
|---|---|
| `file_read_and_json_parse_ms` | Read input bytes and decode JSON; excludes native work and image plotting. |
| `first_pass_python_and_native_ms` | Python feature/ID/topology handling, conversions, binding copies and all native stages. |
| `validation_time_us` | First native pass, beginning before its working copy, through closure/finite/distinct/degenerate/simple/area/winding handling; excludes earlier Python/binding copies. |
| `convexity_time_us` in CSV | Median of 100 isolated native intervals around `polygon.is_convex()`, after five warmups per valid polygon. |
| `reflex_time_us` | First-pass cyclic exact-orientation count, measured separately after convexity. |
| `benchmark_wall_ms` | Repeated native validation/classification/reflex work, allocations and binding overhead; not convexity-only duration. |

Current audit measurements, retained as observations rather than complexity evidence:

| Stage | Real crowns | Synthetic controls |
|---|---:|---:|
| Read/JSON parse | 2.593 ms | 0.264 ms |
| First pass, Python plus native | 24.595 ms | 1.360 ms |
| Sum of first-pass native validation intervals | 22.124 ms | 1.042 ms |
| Sum of first-pass reflex intervals | 149.9 µs | 4.6 µs |
| Per-polygon convexity medians min / median / max | 0 / 0 / 0.1 µs | 0 / 0.1 / 0.6 µs |
| Sum of per-polygon convexity medians | 1.5 µs | 3.25 µs |
| Zero medians below effective timer resolution | 91 / 106 | 2 / 20 |
| Repetition wall time | 2,367.920 ms | 110.061 ms |

Zero samples do not mean zero execution cost. The summary's `perf_counter_resolution_s=1e-7` describes Python's performance clock; native intervals use C++ `steady_clock`. No independent native clock-resolution calibration is exported. The summed convexity medians are not an independently timed whole-dataset scan. Historical nonconvex polygons can exit the scan early, whereas convex controls require the full scan. These datasets and small intervals are insufficient for empirical asymptotic benchmarking.

## 7. Output and visualization limitations

CSV emits one record per input feature, stable region IDs, null unsupported/invalid metrics as empty fields, area, reasons, normalization flags and stage timings. JSON preserves provenance hashes, backend/runtime metadata, coordinate conventions, counts, failures and repeated timing statistics. Neither output contains pieces, partition boundaries or replacement site IDs.

The aerial overlay uses green for convex, orange for nonconvex and gray for invalid/unsupported, with original IDs, legend counts, metre axes and the fixed domain. Unsupported/malformed geometry remains in metrics even if coordinates cannot be plotted. Hole outlines are diagnostic only; this plot is not a validated rendering or processing of holed regions.

The existing CLI always reads an image, assumes the historical domain and uses the historical crown title/GSD wording. For synthetic demonstration, the white canvas and separately titled overview must be explained as artificial; the generic CLI JSON's assumed GSD is not synthetic survey provenance. This presentation limitation does not change CGAL classification, original coordinates or IDs. Image-viewer launching and live display are separate from successful PNG generation.

Future convex partition work remains governed by [Step B contract and acceptance](../../IMPLEMENTATION_PLAN.md#step-b-contract-and-acceptance): preserve parent IDs, handle unsupported topology explicitly, verify convex pieces/union/overlap/area and benchmark separate stages. This audit authorizes no partition, Voronoi or Algorithm 1 changes.

## Initial Step A record (2026-10-08)

Step A was implemented on **2026-10-08** without changing Voronoi behavior.
The initial input hashes and classification counts agree with the inventory
and current results above. This is a historical execution snapshot, separate
from the synthetic task and 2026-10-09 documentation audit.

The first pass took 24.77 ms including Python conversion, native validation and
binding overhead; file reading/JSON parsing took 2.83 ms. Native validation
totalled 21.84 ms and reflex counting 97.8 microseconds in that first pass.
With five warmups and 100 repetitions per polygon, individual convexity medians
ranged 0.0-0.1 microseconds. **81 medians were below the effective timer
resolution**; zero does not mean zero execution cost. The summary's 2.4-us
convexity total is the sum of per-region medians, not an independently timed
whole-dataset scan. These are small, early-exit scans and not scaling evidence.

Automated tests include hand-verified triangle/rectangle/L/U polygons, both
windings, collinear boundary vertices, working-copy preservation, crossings,
degeneracy, repeated/nonfinite coordinates, tiny nonzero area, unsupported
topology, malformed input/IDs, artifact export/protection and the exact dataset.
The final full suite passed **130 tests (37 new), 8 existing upstream
scikit-image/NumPy deprecation warnings, in 13.49 s**. `pip check` and
`git diff --check` passed. The classification overlay was visually inspected,
and CSV counts/IDs/vertices were checked against the summary and source hashes.

The available historical classification outputs were migrated byte-for-byte to
[results/convex_partition/check_convex/](../../../../experiments/trials/convex_partition/check_convex):
`metrics/convexity_classification.csv`, `metrics/convexity_summary.json`
and `figures/02_regions_classified.png`. Replaying into this existing
destination is deliberately refused; use the fresh-directory commands in
[CLI_DEMO.md](CLI_DEMO.md).

## Earlier synthetic CLI verification (2026-10-09)

Before the documentation audit, the fixture-focused command passed **30 tests
in 2.32 s** and the full suite passed **160 tests, 8 existing warnings, 15.79 s**.
`pip check` reported no broken requirements. Both dataset CLIs exited 0.
A repeat against the existing synthetic destination exited **2** with
`refusing to overwrite`; all its hashes remained unchanged. A missing
GeoJSON input exited **2** and created no output. These deliberate failure
checks were separate from successful classification.

Evidence remains in
cli_demo_2026_10_09/ (historical artifact currently unavailable):
separate real/synthetic CSV, JSON and classification PNGs; the synthetic
overview and `synthetic/metrics/expected_vs_cgal.csv` (20 true agreements);
`metrics/full_pytest.log` and `metrics/demo_verification.json`.
The original run verified **171 protected pre-existing files unchanged**,
with the branch/index preserved and no commit or push. That count describes
that earlier run, not this documentation consolidation.

Each synthetic feature stores `shape_type` and `expected_is_convex: true`
before classification. There are 420 vertices and 10 CW/10 CCW rings.
Construction includes triangles, rectangles, regular pentagon/hexagon samples,
irregular convex polygons, collinear boundary vertices, and paired 10-, 20-,
50- and 100-vertex examples. The expected labels come from independent
construction/certification, not the classifier.

## Documentation audit coverage (2026-10-09)

| Topic | Before the audit | Added or verified here |
|---|---|---|
| CGAL classification and complexity | Already documented in Step A/spec | Source-verified validation order, pybind11 contract, statuses and measurement boundaries |
| Real/synthetic results and CLI | Step A, fixture README and CLI guide | Fresh real/synthetic execution and current 160-test evidence; older records retained |
| Image-to-polygon provenance | Scattered across source, README and Task01 reports | Exact functions/defaults, mask preprocessing, contours, local coordinates and export route |
| Historical reproduction | Not clearly separated from classification replay | Explicit 8,205 versus 8,203 vertex gap and missing historical environment/label provenance |
| Annotation provenance | Explained in prior conversation | `v0` is a display anchor; aerial vertex-demo has no saved generator; synthetic helper is separate |
| Technology/build evidence | Setup and earlier build snapshots | Live versions distinguished from manifests, saved caches and unavailable PATH tooling |
| Discoverability | Partial navigation | Repository/documentation indexes and existing Step A pages link this handoff |
