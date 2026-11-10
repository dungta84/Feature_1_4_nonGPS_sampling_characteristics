# Step B — Convex partition technical report

Executed **2026-10-09**. Scope: Task02 Deliverable 1 only. Greene is the
primary partition; Hertel–Mehlhorn (HM) is an explicit comparison. Algorithm 1
and the Voronoi engine remain unchanged.

Use [DATA_PIPELINE.md](DATA_PIPELINE.md) for input provenance and the processing
and test flow; [CLI_DEMO.md](CLI_DEMO.md) supplies execution and presentation
commands. Paths below reflect the output reorganization; dated experimental
counts, timings and artifact contents are preserved.

## Actual results

All 106 source crowns are valid, nonconvex single polygons: 8,205 vertices,
3,746 reflex vertices, stable parent IDs 1–106. Both backends passed the final
CGAL validator, positive/simple/convex piece checks, exact area equality and
input-vertex checks, plus independent set coverage.

| Measurement | Greene (primary) | HM (comparison) |
|---|---:|---:|
| Accepted parents / failed parents | 106 / 0 | 106 / 0 |
| Convex pieces | 4,115 | 4,417 |
| Pieces per parent, min / median / max | 3 / 29.5 / 192 | 3 / 34 / 194 |
| Tiny pieces, area < 0.001 × parent area | 926 (22.5%) | 1,082 (24.5%) |
| Piece area min / median / max (m²) | 1.776e-16 / 0.2825 / 126.1675 | 4.996e-16 / 0.2600 / 142.8125 |
| Per-parent partition median, min / median / max (µs) | 9.892 / 57.285 / 402.344 | 16.060 / 171.658 / 1,917.000 |
| Median of per-parent partition P90s (µs) | 59.275 | 202.998 |
| Sum of per-parent medians (ms; estimate, not batch latency) | 8.342 | 27.731 |
| First pass, including validation/bindings/GEOS (ms) | 375.799 | 406.726 |
| Repeated benchmark wall time (s) | 54.230 | 57.899 |
| CSV/GeoJSON/PNG export (s) | 16.123 | 17.777 |
| Maximum symmetric-difference area / boundary discrepancy | 0 / 0 | 0 / 0 |
| Maximum overlap excess (m²) | 1.421e-13 | 1.705e-13 |
| Maximum area-sum error (m²) | 3.411e-13 | 2.558e-13 |

Twenty pre-existing independently labelled convex controls remained one
geometrically identical piece each, for both CW and CCW rings. Their native
timing measures the unchanged-polygon copy fast path, not the nonconvex
partition algorithm.

Teaching examples: Greene L/U = 3/4 pieces, HM L/U = 2/3. The seven selected
crowns were run individually **before** the serial full batch:

| Parent ID | Vertices | Reflex vertices | Greene pieces | HM pieces |
|---|---:|---:|---:|---:|
| 27 | 12 | 2 | 3 | 3 |
| 64 | 61 | 26 | 27 | 35 |
| 97 | 88 | 40 | 46 | 41 |
| 90 | 82 | 39 | 52 | 45 |
| 88 | 98 | 46 | 51 | 53 |
| 2 | 312 | 153 | 165 | 185 |
| 8 | 361 | 175 | 192 | 194 |

These examples help explain the pictures; acceptance testing uses **every**
parent, not only the selected examples. Neither backend is claimed optimal.

## Contracts and implementation

Input: GeoJSON FeatureCollection, unique integer `region_id`, one finite
simple positive-area Polygon exterior. Holes and MultiPolygon are explicitly
unsupported, not filled or partially partitioned. Rings need closure in
GeoJSON; direct array API accepts open or once-closed Nx2 numeric rings.

Existing `polygon_convexity` validation is reused unchanged. A copied ring
loses one redundant closure and, when necessary, reverses to CCW. There is no
hull, coordinate snapping, buffering, input simplification or automatic
backend fallback.

The additive C++ module uses EPECK on the exact binary64 coordinates supplied
by the dataset, `CGAL::Partition_traits_2`, and:

- `CGAL::greene_approx_convex_partition_2()`;
- `CGAL::approx_convex_partition_2()` for HM comparison;
- `CGAL::convex_partition_is_valid_2()`;
- `Polygon_2::is_simple()`, `is_convex()` and exact signed area.

Output pieces are positive-area CCW polygons with existing input vertices.
Nonconvex outputs have deterministic vertex starts and sorted piece order;
convex input preserves its copied working ring, including collinear vertices.
Piece IDs are deterministic within the selected algorithm/input, not a
cross-algorithm correspondence. Original `parent_region_id` survives every
export. Internal piece boundaries do not enter the Voronoi engine; pieces
are not additional sites or candidates.

Native geometry failures have explicit status/reason and separate diagnostic
pieces; accepted GeoJSON excludes them. File/configuration errors exit 2,
geometry failures exit 1, all accepted parents exit 0. Output directories
are exclusive and cannot overwrite old runs.

### Explicit output-edge subdivision: region 47

Raw Greene produced 36 individually valid convex pieces with exact area
preservation and no new vertices. Independent union checks already matched
the source set, but CGAL's vertex-map partition validator returned false.
Exact incidence inspection found one T-junction: the existing source vertex
`(82.10000000000001, 95.85000000000001)` lies strictly inside another piece edge.

The adapter explicitly subdivides that **output edge** at the same existing
vertex, preserving its entire represented segment. It records
`raw_cgal_partition_valid=false`, `output_boundary_vertices_inserted=1`,
and final `cgal_partition_valid=true`. Every final piece is revalidated;
no failed validator is ignored, no input point moves, no new Steiner point
is invented, and the piece count stays 36.

This output representation step is outside the partition timer. It groups
exact normalized supporting lines in ordered maps, then splits edges using
sorted endpoint ranges, with geometric-operation cost
O((n + E_out) log(n + E_out) + K), where K is inserted vertex incidence count.
It does not scan all n points against every edge. Exact-area/input-vertex
checks and the independent union still must pass afterwards. The observed
native verification time for region 47 was 2,354.1 µs. No other real parent
or scaling case needed this step.

### Independent validation and declared tolerances

GEOS/Shapely validates reconstructed sets; it is not the primary convex
classifier. Checks are union symmetric difference, overlap excess
`sum(piece areas) - union area`, absolute area-sum error and boundary
Hausdorff discrepancy. Overlap excess measures area counted more than once,
not the sum of all pairwise overlap areas.

Tolerances were declared before acceptance:
area = max(1e-9 m², 1e-10 × parent area), boundary = 1e-8 m.
Exact CGAL partition and area checks must independently pass; float tolerance
cannot waive those checks. The tiny-piece threshold is separate:
strictly less than 0.001 × parent area. No tiny piece is discarded or merged.

Areas around 1e-16 m² are exact positive regions of the stored binary64
coordinates, often reflecting near-collinear numerical boundary detail.
They are not meaningful physical canopy fragments at the assumed image scale.
This experiment preserves them and reports them; assessing simplification or
descriptor effects requires a separately approved experiment.

## Complexity gate

Bounds below count geometric operations, not variable-precision bit cost,
wall-clock guarantees or complete image/pipeline work.

| Stage | Bound / qualification |
|---|---|
| File parsing, hashing | O(B) in input bytes; separate from geometry |
| Input validation | O(n log n) simplicity/distinct-vertex work; linear finite/area scans |
| Convexity scan and reflex count | O(n), after validity is established |
| Greene primary partition | O(n log n), O(n) space: monotone partition followed by Greene approximation |
| HM comparison | O(n) postprocessing **given** triangulation; no full-call O(n log n) claim |
| CGAL convex partition validator | O(N_out log N_out + E_out log E_out), output-sensitive |
| Additional piece simplicity / exact checks | Sum O(n_i log n_i) and output/vertex-set checks |
| Output-edge subdivision, if needed | O((n + E_out) log(n + E_out) + K), plus revalidation |
| Independent GEOS union and plotting | Separately measured; no whole-pipeline O(n log n) assertion |
| Exact arithmetic | Bit cost is additional to these operation bounds |

Sources: [CGAL Partition_2 user manual](https://doc.cgal.org/latest/Partition_2/index.html)
and [CGAL Partition_2 function reference](https://doc.cgal.org/latest/Partition_2/group__PkgPartition2Ref.html),
checked against CGAL 6.2.1 and the installed headers. Greene's monotone stage
and approximation each have O(n log n) bounds. HM constructs a constrained
triangulation first; its linear postprocessing statement does not bound that
construction. Both approximations have a documented four-times-optimal
piece-count guarantee. The O(n⁴) optimal-partition route was not implemented.

The installed HM path's sequential constrained insertion is a source-level
quadratic-risk observation, not a theorem inferred from these measurements.
The complexity gate selects **Greene**; HM remains available only as an
explicit comparison, with no automatic switch. Rendering, exact bit costs
and independent verification prevent advertising the entire CLI as O(n log n).

## Scaling measurements

Three construction-defined concave families—shallow sawtooth, deep sawtooth
and alternating-radius star—were tested at n = 32, 64, 128, 256, 512, 1024,
2048, 4096. All **48 backend/case combinations** passed correctness checks.
The fixture also has L/U teaching examples (26 input polygons total).

Native Release timing uses a prevalidated polygon, 5 warmups and 31 retained
samples. Each sample is the average over a calibrated repeated block lasting
at least 10 ms. `std::chrono::steady_clock` observed a 0.1-µs positive tick.
The timed scope includes algorithm and CGAL piece construction/destruction;
it excludes input validation, exact/GEOS verification, Python conversion and
file/image export. First-call stage costs are recorded separately.
`binding_and_uninstrumented_us` is a wall-time residual, including conversion
and bookkeeping, not a pure binding microbenchmark.

| Family at n=4096 | Greene median / P90 (ms) | Greene final doubling ratio | HM median / P90 (ms) | HM final doubling ratio |
|---|---:|---:|---:|---:|
| Shallow sawtooth | 11.916 / 12.114 | 2.155 | 561.498 / 570.825 | 3.943 |
| Deep sawtooth | 11.893 / 12.057 | 2.169 | 565.853 / 573.121 | 3.980 |
| Alternating star | 12.021 / 12.235 | 2.213 | 113.641 / 114.274 | 3.726 |

Greene's T/(n log2 n) stays approximately 0.24–0.25 µs at the largest three
sizes. HM sawtooth doubling approaches 4 and T/n² levels off: evidence of
near-quadratic growth **on these families**, enough to reject it as the
primary backend under the approved complexity gate. The finite range does
not prove or disprove an asymptotic theorem; the documented Greene bound
supplies the theoretical justification.

Timing depends on shape, arithmetic, processor scheduling and allocator
state. No production latency target or descriptor-quality threshold was
provided, so this report does not declare those requirements satisfied.
HM may use fewer pieces on an individual shape (e.g. region 97) while producing
more pieces across this particular dataset.

## Environment, provenance and tests

- Python 3.12.13, C++17, MSVC 19.51.36260.0 / compiler macro 195136260.
- CGAL 6.2.1-I-900, EPECK, Release (NDEBUG); explicit validators remain active.
- Editable scikit-build-core build; CMake 4.4.4, pybind11 3.1.0 in build evidence.
- CPU: Intel Core i7-14700K, 20 cores / 28 logical processors; experiment serial.
- Real GeoJSON SHA-256:
  `f30c79114ee490789b669fa70e4abbfd1dc450e7b2280d56b57ad30d9c5c4f52`.
- Original image SHA-256:
  `a887e13365ee9d3366bf62581de5f28232bd6be6414cb72556c2a3646b349589`.
- Convex controls SHA-256:
  `c4a3dd5518266a4e7c2de35532b61fafcc56bcc54521bdf74faaba61ce1c3128`.

Full suite: **306 passed, 8 existing scikit-image/NumPy deprecation warnings,
35.68 s**. Step B contributes 146 tests. Coverage includes known sets,
all real crowns with both backends, unchanged convex controls, narrow necks,
tiny and collinear cases, windings/closure, invalid and unsupported geometry,
exact T-junction regression, deterministic scaling construction/reflex counts,
fixture byte reproduction, malformed configuration and CLI overwrite/failure
exits. A same-total-area negative case verifies that gaps/overlap cannot pass
on area equality alone.

The verified editable build returned exit 0; native DLL hashes before/after
the final build confirmation are identical to the tested binary. A separate
one-case benchmark smoke run exercised 1 warmup / 3 samples / 1-ms blocks,
plus refusal to overwrite the existing output directory. Its configurable
plot caption and JSON report match those settings.

## Files and figures

New implementation:
[polygon_partition.h](../../../../cpp/polygon_partition.h),
[polygon_partition.cpp](../../../../cpp/polygon_partition.cpp),
[Python adapter/CLI](../../../../python/gvd_uav/polygon_partition.py),
[partition tests](../../../../tests/test_polygon_partition.py),
[fixture generator](../../../../experiments/trials/convex_partition/code/generate_partition_fixtures.py),
[benchmark CLI](../../../../experiments/trials/convex_partition/code/benchmark_convex_partition.py),
[fixture](../../../../tests/fixtures/partition/partition_cases.geojson).
Existing CMake target and bindings gain additive partition entries.

Fresh execution root:
[step_b_2026_10_09](../../../../results/convex_partition/partition/step_b_2026_10_09/).
Per-backend metrics, accepted GeoJSON, input hashes and logs are saved there.

- [All crowns, before/after](../../../../results/convex_partition/partition/step_b_2026_10_09/crowns_all/greene/figures/04_before_after_comparison.png).
- [Region 97 zoom](../../../../results/convex_partition/partition/step_b_2026_10_09/crowns_all/greene/figures/zoom_region_097.png).
- [L teaching example](../../../../results/convex_partition/partition/step_b_2026_10_09/teaching_L_U/greene/figures/zoom_region_001.png).
- [Scaling and doubling](../../../../results/convex_partition/partition/step_b_2026_10_09/scaling/figures/05_scaling_and_doubling.png).
- [Normalized scaling](../../../../results/convex_partition/partition/step_b_2026_10_09/scaling/figures/06_normalized_scaling.png).
- [Full pytest log](../../../../results/convex_partition/partition/step_b_2026_10_09/logs/pytest_full.log).

Plots retain source geometry, aerial orientation and metre extent before/after,
with all piece edges visible and parent colors/IDs retained. Aerial GSD is
assumed, not independently georeferenced. Piece label positions are display
anchors, not candidates. Palette colors repeat; IDs establish parent identity.
The synthetic controls have no aerial provenance.

## Remaining scope

The preservation audit found 12 previously inventoried Step A artifacts no
longer present: 10 files under `results/convex_partition/cli_demo_2026_10_09/`
and `figures/02_regions_classified.png` / `figures/vertex_annotation_demo.png`.
No result-removal command was issued by this Step B execution; the cause of
their absence was not established. They were not recreated or restored.
All 98 still-present historical result files and all source datasets match
the recorded baseline hashes. The exact absent-path list is saved in
`evidence/preservation.json` under the fresh execution root.

Before the output reorganization, documentation validation checked 18 Markdown files and 220 local targets/
heading fragments. Every new Step B link resolved. Five old Step A links
point to the absent historical artifacts; they remain disclosed in
`evidence/documentation_links.json` without rewriting their historical
execution evidence. `git diff --check` passed; branch `main`, HEAD and
the empty Git index were unchanged. The output reorganization moves the
available artifacts byte-for-byte and converts the five absent-artifact links
to plain-text historical references. Current migration hash/link/CLI evidence
is stored under `results/convex_partition/partition/reorganization_verification_2026_10_09/`.

Step B is ready for supervisor review as a standalone geometry experiment.
Holes/multiple components, descriptor sensitivity to fragmentation, production
latency criteria and Algorithm 1 integration are not implemented here. No
results have been sent to supervisors; no commit or push was performed.
The existing Voronoi engine and original input data are untouched.

## Output-layout verification — 2026-10-09

All 243 relocated artifacts passed before/after SHA-256 comparison. Fresh
CLI replays confirmed 106 valid nonconvex crowns and 20 valid convex controls;
the L/U partition replay accepted both parents with 7 Greene or 5 HM pieces.
The focused CLI/export regression passed **39 tests in 7.03 s**. This is a
layout verification, not a repeat of the full 306-test suite or scaling run.
The only source adjustment is the classifier's default output directory,
now `results/convex_partition/check_convex/`; geometry code is unchanged.

The owner confirmed the intentional historical UAV Feature 4 documentation
deletion and the current folder name `docs/Task01_Convex_and_Algo1/`.
Both decisions are preserved. Missing historical artifact references remain
plain text. Detailed final link/hash/Git checks are recorded in
`partition/reorganization_verification_2026_10_09/verification_summary.json`
under the convex output root.

