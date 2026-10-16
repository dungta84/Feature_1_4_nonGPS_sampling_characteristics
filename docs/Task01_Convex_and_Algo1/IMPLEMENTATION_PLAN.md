# Task02 - implementation plan

> **Updated:** 8 October 2026  
> **Owner:** Tran Tuan Nghia  
> **Supervision / coordination:** Prof. Phan Thanh An, Mr. Pham Thanh Huu, Mr. Tran Anh Dung  
> **Primary sources:** `Feature4_leaf_tree_non_GPS-2026100615h.pdf` (18 pages) and project messages exchanged on 7–8 October 2026.  
> **Historical status on 8 October:** Planned; execution evidence had not yet been supplied.
> **Current status, audited 9 October 2026:** Step A is implemented and verified
> (106 valid nonconvex crowns; 20 convex controls; 160 passing tests).
> Step B convex partitioning is now implemented and executed (106/106 accepted,
> Greene 4,115 pieces; HM comparison 4,417; 306 passing regression tests).
> Algorithm 1 remains unimplemented. See the dated Step B execution record below.
>
> Dates, recipients and estimates below preserve the original 8 October plan
> and communicated reporting commitments; they are not a new schedule.
> Historical **Phase A = convex processing**, **Phase B = Algorithm 1**.
> Current **Step B = convex partitioning** belongs to Deliverable 1
> and must not be confused with the historical Phase B.

## 0. Delivery milestones and scope

| Milestone | Communicated deadline | Expected deliverables | Recipients |
|---|---|---|---|
| **M1 — Convex processing** | **Friday evening, 9 Oct 2026** | Before image distinguishing convex and non-convex regions; after image showing convex partition; tests and preliminary findings | Prof. An, Mr. Huu, Mr. Dung |
| **M2 — Algorithm 1 / UAV experiment** | **Monday morning, 12 Oct 2026** | Algorithm 1 integration progress report, UAV-image test results, visualizations, step-by-step status and outstanding issues | Prof. An and the project group |

**Commitment clarification:** M1 and M2 are **reporting deadlines communicated by Nghia**, not proof that the complete method has been validated or that field localization succeeds. If a stage remains incomplete, report its actual outputs, blockers, and next steps. Mr. Huu's latest instruction prioritizes **M1, especially the two before/after convexification figures**.

### Technical objectives

1. Determine whether preprocessed polygon regions are convex; partition only non-convex polygons if the convex-partition path is selected.
2. Evaluate `CGAL::approx_convex_partition_2` (suggested by Mr. Huu; **neither its complexity nor its runtime has yet been verified**) and alternatives if needed.
3. Preserve useful geometric distinctions: avoid excessively small or homogeneous partitions that weaken descriptor discriminability.
4. Implement **Algorithm 1 from the specified Feature4 PDF**: regions and fields → generalized Voronoi → candidates → radial–angular descriptors → reference matching → map position.
5. Work with Mr. Dung to obtain a **reference map containing forest and waterways**, then produce UAV-like query crops for initial testing.

---

## 1. Non-negotiable distinctions from the paper

- **`C_k`** are segmented compact input regions, **not necessarily convex**. The paper does **not** require convexification (Section 2, pp. 3–6). Each original region has its own stable identity.
- **`V_k`** is the generalized Voronoi cell consisting of points closest to `C_k`, **not** the region `C_k` itself (Definition 2.6, Section 5).
- **`A_i(x*)`** are radial–angular integration bins centered at a candidate point. They are **neither** Voronoi cells nor convex-partition pieces.
- **Convex partition is a preprocessing investigation requested by Mr. Huu**, not an intrinsic step of Algorithm 1. If `C_k` becomes pieces `P_k1, ..., P_km`, **retain the parent label `k`** and use `dist(x,C_k) = min_{part in parts(C_k)} dist(x,part)`. Do not automatically treat each piece as a new Voronoi site. If the union exactly reconstructs `C_k`, its theoretical distance function is unchanged; still test numerical/raster effects.
- An **interior order-three candidate** must be equidistant to **three distinct original region IDs**, not three pieces from the same original polygon.
- A **riverbank-constrained candidate** lies on a designated boundary `Γ` and satisfies a **nearest-distance two-way tie**. It is not necessarily an interior order-three vertex (Definitions 2.8; implementation notes pp. 9–10; Can Gio example pp. 14–15).
- The descriptor in **this Feature4 paper** has **two blocks**, `S = W_geom ⊕ W_app`, each of length `N`. Its Can Gio implementation uses 4 radial rings × 16 sectors, `N=64`, giving a **128-dimensional** descriptor. The **25-dimensional** vector mentioned by Mr. Huu describes earlier work; do not substitute it for the current specification without approval.
- The paper uses **weighted Euclidean matching**: `D_W = sqrt(λg ||ΔW_geom||² + λa ||ΔW_app||²)` with positive weights. Normalization is **not part of this paper's mathematical matching definition**. Label L1, cosine, or normalized comparisons as separate experiments if introduced.
- Reference entries require justified map coordinates. Crops from the same image can assess pipeline consistency but **cannot establish real-flight localization accuracy** (Sections 5 and 7.1).

---

## 2. Phase A — Convexity Detection & Convex Partition (**M1: Friday evening, 9 October**)

### A0-A1 — Completed Step A baseline

Saved historical polygons are validated and classified with CGAL
`Polygon_2::is_convex()`. The original plan required stable IDs, explicit
invalid diagnostics, known convex/concave fixtures, both windings, collinear,
tiny and near-degenerate cases, an annotated before image, tests and runtime
evidence. Actual methods/results are in
[TECHNICAL_REPORT.md](convex/check_convex/TECHNICAL_REPORT.md); source/image and coordinate
provenance are in [DATA_PIPELINE.md](convex/check_convex/DATA_PIPELINE.md).
Original tooling suggestions were C++17/CGAL, the existing suite
(or C++ unit tests/GoogleTest), optional Python/OpenCV/Matplotlib and
`std::chrono`. The implementation uses pytest/pybind11;
GoogleTest is not claimed as executed. Step A supplies no after-partition image.

### A2 — Convex partition

- **Input:** Non-convex polygons from A1; convex polygons remain unchanged.
- **Tasks:**
  - [ ] Evaluate `CGAL::approx_convex_partition_2` as proposed by Mr. Huu.
  - [ ] Check the actual CGAL version's input preconditions and properly handle holes/multi-components; do not assume non-simple polygons are supported.
  - [ ] Preserve `parent_region_id = k` on each convex piece `P_k1, ..., P_km`.
  - [ ] Verify every piece is convex; piece interiors do not overlap; their union reconstructs the original polygon within a documented tolerance; total area is preserved within tolerance.
  - [ ] Record pieces per region, smallest piece area, area distribution, and optionally minimum width/other useful shape statistics.
  - [ ] **Verify the actual complexity from CGAL documentation or algorithm references.** Do not assume `approx_convex_partition_2` is `O(n log n)` just because an AI suggestion or message said so. If quadratic behavior is observed, investigate alternatives or the direct non-convex route.
- **Tools:** CGAL Partition_2, appropriate validity/convexity checks (including `convex_partition_is_valid_2` / `partition_is_valid_2` when compatible), C++, benchmarks, Python/OpenCV/Matplotlib.
- **Output:** Labeled convex pieces, `03_regions_convex_partitioned.png`, test logs, runtime and fragmentation statistics.
- **Acceptance:** Geometrically valid partition with no accidental gaps/overlaps; pieces can be regrouped into their original `C_k`.

### A3 — Before/after visualization and Mr. Huu's immediate request

- **Input:** Original polygons (A0), convexity labels (A1), partitions (A2).
- **Tasks:**
  - [ ] Export a **before** image showing preprocessed convex and non-convex regions (distinct colors/legend or IDs).
  - [ ] Export an **after** image using the **same regions**, with convex-partition boundaries visible and colors grouped by parent region. Keep the same coordinate range and scale.
  - [ ] Optionally export `04_before_after_comparison.png` side by side.
  - [ ] Summarize convex/concave region counts, piece counts, very small pieces, runtime, and possible reduction in descriptor discriminability.
- **Tools:** Existing visualization module, OpenCV, Matplotlib, PNG export script.
- **Required M1 output:** At least **two before/after images** plus a concise test summary shared with Prof. An, Mr. Huu and Mr. Dung **Friday evening, 9 October**.
- **Acceptance:** Reviewers can identify which regions were non-convex and how they were partitioned; visuals include a legend and consistent scale.

### M1 acceptance checklist

- [ ] Original image showing **both convex and non-convex** polygons.
- [ ] Convexified image based on **exactly the same** input regions.
- [ ] Transparent geometric validation and test evidence.
- [ ] Runtime and complexity assessment without unverified claims.
- [ ] Note on tiny adjacent pieces and descriptor-discriminability risk.
- [ ] Results sent to **Prof. An, Mr. Huu and Mr. Dung by Friday evening, 9 October**.

---

## Step B contract and acceptance

Originally prepared **2026-10-08**. Convex partitioning is the immediate
remaining priority requested by Mr. Huu, a preprocessing investigation
separate from Algorithm 1. The contract below preserves the former
partition specification.

### Input contract

- Read existing preprocessed polygon regions or derive working copies from the existing segmentation/GeoJSON artifacts; record provenance, file hash, region definition and background image. Do not change source datasets.
- Every original region has a unique, stable `region_id`, rings, coordinate units, axis convention, and domain/extent. Existing `Region` stores `(n,2)` float64 rings without a repeated closing vertex, plus hole flags, and can represent multiple components.
- Validate finite coordinates, at least three distinct vertices, positive area, simple rings, winding, ring closure, repeated/collinear vertices, hole containment, components and region IDs. Record each input's status; never silently drop or repair an invalid polygon.
- Initial partition target: a valid simple polygon without holes. Normalize CW input to CCW on a documented working copy. Removing a redundant closing vertex must be recorded and must not change the represented set.
- Holes and multiple components must receive explicit supported/unsupported status. A later multi-component implementation must preserve the parent ID and validate the whole union. Never fill holes or pass all rings as one simple polygon. Self-intersections, non-finite coordinates and degenerate area are explicit failures.
- Coordinate units are supplied, not inferred as ground truth. Existing world coordinates use x right, y up, and pixel centers `((c+0.5)*gsd, (H-r-0.5)*gsd)` relative to a lower-left origin. Pixel inputs require an explicit conversion/overlay convention.

### Planned operation and outputs

1. Validate each region and record convex/non-convex/invalid/unsupported status. Convexity detection should be linear in vertex count once simplicity is established; measure validation separately.
2. Return an unchanged geometry for valid convex input. The owner authorized Step B execution on 9 October: Greene is primary; `CGAL::approx_convex_partition_2` is evaluated as an explicit comparison. See the execution report for implementation evidence.
3. Export every piece with `parent_region_id`, deterministic `piece_id`, vertices, area, units and algorithm/version metadata. Preserve the original site identity even when it has multiple pieces.
4. Export classifications and validation diagnostics as JSON/CSV; partition polygons as JSON or GeoJSON; benchmark/fragmentation tables; test logs; and a concise summary.

Suggested records:

- Region: `region_id, status, reason, n_vertices, area, winding, n_holes, n_components, is_convex` (null when invalid/unsupported).
- Piece: `parent_region_id, piece_id, vertices, area, is_convex`.
- Run: input hashes, backend/CGAL version, coordinate system, kernel/predicates, tolerances, elapsed stage times and failures.

Future artifacts belong in `results/convex_partition/figures/` and `results/convex_partition/partition/preparation/metrics/`. Preparation logs in metrics are not partition results.

### Geometric acceptance

- Each accepted piece is simple, nonempty, CCW and convex. Collinear boundary vertices do not make an otherwise convex positive-area polygon non-convex.
- Piece interiors do not overlap. The union reconstructs the original region, including holes when supported. Total area is preserved.
- Record symmetric-difference area, total overlap area, area-sum error and maximum boundary discrepancy. Declare absolute/relative tolerances with coordinate units before evaluating; do not select tolerances to conceal failures.
- Use CGAL `convex_partition_is_valid_2`/`partition_is_valid_2` when compatible, plus independent union/area checks. Area equality alone cannot prove absence of gaps or overlaps.
- Valid convex input returns one geometrically identical piece. Parent IDs survive all exports; invalid/unsupported inputs have diagnostics and cannot masquerade as successful partitions.
- Fixtures must cover triangle/rectangle, mild and deep concavity, narrow necks, many reflex vertices, CW/CCW, collinear edges, repeated closure/vertices, tiny and nearly degenerate geometry, holes/multi-components, self-intersection and NaN/Inf. Hand-verified cases and independent geometry checks should exercise behavior, not mirror the implementation.

### Visualization acceptance

- `01_regions_original.png`: source geometry and IDs.
- `02_regions_classified.png`: convex and non-convex regions in distinct colors; invalid/unsupported status visible in the legend/report.
- `03_regions_convex_partitioned.png`: same input regions, visible piece boundaries, colors grouped by parent region.
- Optional `04_before_after_comparison.png`: side-by-side summary.

Before/after panels must share extent, units, scale, axis orientation and background. Include legends, parent IDs, region/piece counts and a scale indication. Preserve useful shape distinctions; report tiny fragments rather than hiding them or changing segmentation to improve the figure.

### Performance and fragmentation measurements

Measure validation, convexity, partition, verification and export separately using C++ `std::chrono::steady_clock` or an equivalent monotonic clock. Record per-region vertex count n, reflex count, piece count, elapsed times, warmups/repetitions, median and spread, hardware, compiler, Release configuration and CGAL version. Benchmark increasing n and adverse concave shapes as well as real inputs; measure Python binding overhead separately where relevant.

Report smallest/median/max piece area, piece-area fractions, tiny-piece counts under a declared threshold, and optionally minimum width/aspect ratio. Fragmentation may weaken later descriptor discrimination; it is not a reason to merge or relabel original sites without approval.

CGAL 6.2.1 documents Hertel-Mehlhorn postprocessing as O(n) time/space **given a triangulation**. That is not a bound for the entire call including triangulation, validation and bindings. Do not label the complete pipeline O(n) or O(n log n) without a justified triangulation bound. Greene's alternative and its monotone partition each have documented O(n log n) bounds. Executed partition scaling and timing evidence is now in [Step B TECHNICAL_REPORT.md](convex/partition/TECHNICAL_REPORT.md); historical Step A timings remain in [Step A TECHNICAL_REPORT.md](convex/check_convex/TECHNICAL_REPORT.md).

References: [CGAL partition user manual](https://doc.cgal.org/6.2.1/Partition_2/index.html), [function preconditions and validation APIs](https://doc.cgal.org/6.2.1/Partition_2/group__PkgPartition2Ref.html).

### Completion evidence

At least the classified before image and partitioned after image, parent-labelled geometry, correctness tests, failures/unsupported cases, performance/fragmentation tables and a reproducible command. Retain the distinction between actual results and planned outputs. Algorithm 1 and Voronoi-engine changes are outside Task02 deliverable 1.

---

## 3. Phase B — Algorithm 1 integration (**M2: Monday morning, 12 October**)

### B0 — Prepare a reference map and UAV queries

- **Input:** A forest-and-waterway reference image; source UAV photo or crops; coverage and crop settings; optional reference map transform `T_j` and crop-derived ground truth.
- **Tasks:**
  - [ ] Coordinate with Mr. Dung to source a **forest-and-canal/river reference map**, as assigned by Mr. Huu.
  - [ ] Standardize image dimensions, resolution, color channels and coordinate conventions.
  - [ ] Crop UAV/query images from the reference; save crop offsets, boundaries and IDs. Explicitly label noise/brightness/shift augmentations as **synthetic perturbations**.
  - [ ] If no independently established georeference is available, report **map pixels or crop coordinates**; do not invent GPS positions or meter-level accuracy.
- **Tools:** Team-provided reference imagery, OpenCV/Python, existing crop generator, JSON metadata.
- **Output:** `reference_image`, `query_images`, `query_ground_truth.json`, documented image provenance and limitations.
- **Acceptance:** At least one reproducible reference/query pair with a known crop origin.

### B1 — Algorithm 1, step 1: extract `C_k`, `Φ` and `g`

- **Input:** Query image `I` and reference images during offline database construction.
- **Tasks:**
  - [ ] Extract nonempty compact canopy regions `C_1,...,C_K` from the existing segmentation; preserve IDs.
  - [ ] Compute occupancy `Φ: Ω → [0,1]` and appearance `g: Ω → [0,∞)` according to documented implementation choices.
  - [ ] **For reproducing the PDF's Can Gio example only:** `E = 2G − R − B`; `Φ = clip((E − 5)/(92 − 5), 0, 1)`; `g = (0.299R + 0.587G + 0.114B)/255` (p. 12). Do not assume these parameters generalize to another dataset.
  - [ ] State whether each `C_k` is an original region, a union of convex pieces, or another representation; preserve consistent original-region definitions between comparison branches.
- **Tools:** Existing segmentation/OpenCV, CGAL polygon representation, C++/Python.
- **Output:** `region_ids`, polygons/sets, `phi_map`, `g_map`, segmentation overlay.
- **Acceptance:** `K ≥ 3` where interior order-three candidates are expected; `Φ` within `[0,1]`, `g ≥ 0`; parent labels retained.

### B2 — Algorithm 1, step 2: generalized Voronoi of sets `C_k`

- **Input:** Regions `C_k` and image domain `Ω` from B1.
- **Tasks:**
  - [ ] Compute `d_k(x) = dist(x, C_k)` and the lower envelope `min_k d_k(x)`.
  - [ ] Construct `V_k = {x∈Ω : d_k(x) ≤ d_j(x) for all j}` and inter-region ties for **different original region IDs**.
  - [ ] Choose and validate a practical implementation: raster Euclidean distance transforms or CGAL exact/approximate segment geometry. The paper does not mandate a particular CGAL function.
  - [ ] If feasible, compare **direct non-convex sets** with **convex-partition-then-union**. Check ownership and tie locations within a stated tolerance.
  - [ ] Test domain coverage, nearest-region assignment, border effects, multi-way ties and numerical accuracy.
- **Tools:** Existing CGAL generalized Voronoi/segment geometry code or OpenCV/SciPy distance transforms, tests, visualizations.
- **Output:** `voronoi_cells`, bisector/tie overlay, ownership-consistency table/figure.
- **Acceptance:** Convex pieces are not incorrectly interpreted as independent Voronoi sites; nearest-set tests agree with region ownership.

### B3 — Algorithm 1, step 3: candidate extraction

- **Input:** Distance fields / Voronoi diagram; optional relevant boundary `Γ` (e.g. riverbank).
- **Tasks:**
  - [ ] Extract interior **order-three candidates**, outside the union of `C_k`, where three distinct original regions share the nearest distance: `d_i = d_j = d_l < d_m` for every other region.
  - [ ] Where `Γ` exists, extract **boundary-constrained pairwise ties** on `Γ`: `d_i = d_j = min_k d_k`. Do not label these order-three candidates.
  - [ ] Apply numerical tolerance `τ_d`, connected-component grouping and spatial deduplication threshold `τ_s`; document them as implementation parameters.
  - [ ] Test a synthetic non-convex case and the PDF's Can Gio illustration when source data permits. Measure tie residuals and the fourth-nearest margin where appropriate.
- **Tools:** CGAL, numeric root/equality checks, OpenCV connected components, distance queries.
- **Output:** `candidates.csv/json` with `x,y,type,active_region_ids,tie_residual`; Voronoi/candidate overlay.
- **Acceptance:** Candidate distance equalities pass the stated numerical tolerance and the two candidate types are visibly distinguished.

### B4 — Algorithm 1, steps 4–7: radial–angular descriptor

- **Input:** B3 candidates; `Φ`, `g`; radius `R`, radial/angle bin specifications.
- **Tasks:**
  - [ ] For each `x*`, construct the radial–angular partition of `B(x*,R) ∩ Ω`, with bins `A_i(x*)`.
  - [ ] Compute `W_geom,i = ∫_{A_i} Φ dL²` and `W_app,i = ∫_{A_i} gΦ dL²`, numerically via pixel sums.
  - [ ] Form `S = W_geom ⊕ W_app`, preserving a consistent bin ordering.
  - [ ] As a **PDF reproduction baseline**, use radii `[0,40,80,120,160]` pixels with 16 sectors (22.5°), `N=64`, `S∈R^128` where image scale is appropriate. If the dataset requires a different radius, document the change.
  - [ ] Check finite/nonnegative values, empty or low-occupancy cells, clipped disks at image edges and consistency of accumulated pixel weights.
- **Tools:** NumPy/OpenCV or vectorized C++ loops, unit tests, CSV/NumPy exports.
- **Output:** `descriptors.csv/npy`, sample feature table, annotated radial–angular illustration.
- **Acceptance:** Correct vector length, ordering and units; pixel sums agree with simple analytic examples.

### B5 — Offline reference database and matching (Algorithm 1, steps 8–10)

- **Input:** Reference descriptors and justified locations/reference transforms `T_j`; query descriptors; positive weights `λg, λa`.
- **Tasks:**
  - [ ] Build `D_ref = {(S^r_{j,l}, x*_{j,l}, p*_{j,l})}` with `p* = T_j(x*)`. If only image coordinates are known, declare that limitation.
  - [ ] Match each query descriptor with `D_W = sqrt(λg ||ΔW_geom||² + λa ||ΔW_app||²)`.
  - [ ] Select `argmin` and return the corresponding reference position. Optional **Top-5 debugging** is an added feature, not required by the paper.
  - [ ] Fix weights **before the final evaluation**; log winner/runner-up distances and ambiguous/failed matches in repetitive canopy scenes.
- **Tools:** Existing matching/database modules, C++/Python and NumPy/SciPy if applicable.
- **Output:** `reference_db`, `matches.csv`, `localization_predictions.csv`, prediction-versus-ground-truth illustration.
- **Acceptance:** Traceable `query candidate → matched reference candidate → returned position`; zero-distance match for identical input; repeatable execution.

### B6 — End-to-end experiment and M2 reporting

- **Input:** Complete B0–B5 pipeline, UAV query crops, available ground truth and visualizations.
- **Tasks:**
  - [ ] Run at least one forest-and-waterway image/crop through `segmentation → Voronoi → candidates → descriptor → matching → position`.
  - [ ] If time allows, test original and perturbed queries; compare **convex partition** vs **direct non-convex** if both branches run.
  - [ ] Collect runtime per stage, number of source regions/pieces/candidates/reference entries, best matching score, predicted position and available ground truth.
  - [ ] Where reliable ground truth exists, report top-1/top-k and errors in **pixels**, or **meters only with justified scale/georeference**. Compute median/P90/failure-rate statistics only when the query sample supports meaningful aggregates.
  - [ ] Prepare a reproducible `demo/` and an explicit status report: complete, preliminarily tested, incomplete and blocked.
  - [ ] **Monday morning, 12 October:** report results to Prof. An and update Mr. Huu/Mr. Dung in the project group.
- **Tools:** Test runner, plots, CSV logs, CMake/MSVC for the C++ codebase, Git commits for reproducibility.
- **Required M2 output:** Pipeline demo, visualizations, measurements/test logs and a concise Algorithm 1 report.
- **Acceptance:** Reproducible output, or precisely documented blocker(s) with evidence. Do not represent same-image crop testing as independent flight validation.

---

## 4. Historical suggested repository deliverable layout

**These paths are the original 8 October proposed conventions, not filenames
mandated by the supervisors.** The current Step A/Step B artifact root is
`results/convex_partition/` (figures and metrics); preserve existing runs
and choose fresh subdirectories. The proposal below is historical context,
not a command to relocate results.

```text
feature4_results/
├── m1_convex_2026-10-09/
│   ├── 01_regions_original.png
│   ├── 02_regions_classified.png
│   ├── 03_regions_convex_partitioned.png
│   ├── 04_before_after_comparison.png
│   ├── convexity_tests.txt
│   ├── partition_tests.txt
│   ├── benchmark.csv
│   └── summary.md
└── m2_algorithm1_2026-10-12/
    ├── input_reference.png
    ├── input_query.png
    ├── input_metadata.json
    ├── segmentation_overlay.png
    ├── generalized_voronoi.png
    ├── candidate_points.png
    ├── descriptor_visualization.png
    ├── reference_db.csv
    ├── matches.csv
    ├── localization_overlay.png
    ├── evaluation.csv
    ├── run_log.txt
    └── summary.md
```

## 5. Proposed work schedule

| When | Priority | Expected outcome |
|---|---|---|
| **Evening, 8 Oct** | A0–A1 | Parse and validate polygons; convexity labels; preliminary before image |
| **9 Oct** | A2–A3 | Test CGAL partition; benchmark; export after image; **submit M1 report that evening** |
| **10 Oct** | B0–B3 | Reference/query data, region extraction, generalized Voronoi and candidates |
| **11 Oct** | B4–B6 | Descriptors, offline reference database, matching, end-to-end tests, visualization |
| **Morning, 12 Oct** | M2 | Report outcomes, issues, demo evidence and next actions |

**Internal estimate, not an additional promise:** M1 may take approximately 0.5–1 focused day, with the subsequent stages taking roughly 2–3 days depending on code reuse, geometric edge cases and data quality. If non-convex generalized Voronoi is blocked, preserve the **status-report deadline** rather than claiming completed localization.

## 6. Risks, decisions and unresolved questions

| Risk | Consequence | Mitigation |
|---|---|---|
| `approx_convex_partition_2` does not meet desired runtime | M1/M2 delay | Benchmark and verify published complexity; retain direct non-convex generalized Voronoi as a baseline |
| Holes, self-intersections or multi-component polygons | Invalid CGAL inputs or wrong partitions | Validate and explicitly handle unsupported cases |
| Convex pieces mistakenly treated as independent `C_k` | Wrong generalized Voronoi and spurious order-three ties | Retain `parent_region_id`, use distance to union and compare original/partitioned ownership |
| Too many tiny convex pieces | Weak or repetitive descriptors | Record fragmentation/area statistics; test discrimination; avoid partition if unnecessary |
| Closed-canopy segmentation merges many trees | Too few repeatable regions/candidates | Evaluate region count and candidate density; document limitations; ask supervisor about region definitions |
| Near-degenerate Voronoi ties and border effects | Unstable or incorrect candidate points | Check tie residuals/fourth-nearest distances, tolerances, border policy and robust predicates |
| No independently georeferenced reference imagery | No real-world localization-error assessment | Use crop-offset benchmarks and clearly label them as internal consistency tests |
| Query/reference image scale mismatch | Incomparable descriptors | Fix radius/units/binning and photometric conventions before evaluation |

**Questions for Prof. An / Mr. Huu if implementation choices need approval:**

1. Is convex partition **required for the production pipeline**, or an experiment to determine the implementation approach?
2. After partitioning a non-convex `C_k`, should every convex piece retain the **original parent ID**, with distance measured to the union?
3. Should the implementation follow the Feature4 paper's **two-block 128D** example, or compare with the earlier **25D** descriptor described in the chat?
4. Who provides the reference map, and does it have independent georeferencing/ground truth or only same-image crop coordinates?
5. For M2, is a **working prototype and demonstration** sufficient, or is a specific quantitative matching/localization target expected?

---

## 7. Final reporting checklists

### Friday evening, 9 October — M1

- [ ] Original-regions figure identifies **convex and non-convex** areas.
- [ ] After-partition figure uses the **same input data**, with consistent colors/IDs.
- [ ] Geometric correctness, runtime/complexity and tiny-piece risks are documented.
- [ ] Images and brief findings sent to **Prof. An, Mr. Huu and Mr. Dung**.

### Monday morning, 12 October — M2

- [ ] Forest-and-waterway reference map plus queries/crops, with provenance.
- [ ] Output or specific blocker documented for every step of Algorithm 1 (steps 1–10).
- [ ] Voronoi, candidate, descriptor and matching screenshots/overlays where implemented.
- [ ] Test table and metrics include honest units and limitations.
- [ ] Report distinguishes completed work, partial results, blockers and decisions required.

## 8. Source traceability

**Feature4 PDF — `Feature4_leaf_tree_non_GPS-2026100615h.pdf`:**

- **pp. 3–6:** Sections 2, Definitions 2.6 and 2.8: compact, potentially non-convex sets; generalized Voronoi; order-three ties.
- **pp. 6–8:** Definitions 2.10–2.13: geometric/appearance descriptor blocks, stability and weighted metric.
- **pp. 8–10:** **Algorithm 1, steps 1–10**, reference database and raster complexity discussion.
- **pp. 12–15:** Can Gio numerical example, `Φ`, `g`, `4×16 → 128D`, seven interior and four riverbank candidates; Figure 1 on p. 13.
- **pp. 15, 17–18:** Evaluation limitations, independent ground-truth requirement, error medians/P90/failure rate/runtime.

**User-provided chat messages:**

- **7 Oct, 21:46–21:48, Mr. Huu:** classify convex/non-convex; prefer `O(n)` or `O(n log n)`, avoid quadratic methods; partition non-convex polygons; consider `CGAL::approx_convex_partition_2`.
- **7 Oct, 21:49–22:03, Mr. Huu:** avoid tiny regions, prioritize discriminative geometric fingerprints; older 25D descriptor mentioned as background.
- **Project-group instructions, Mr. Huu:** obtain reference imagery with forest and waterways, generate UAV crops, and assign Nghia to **Algorithm 1**, including generalized Voronoi of non-convex `C_k`.
- **8 Oct, 20:41, Nghia:** commit to convex report on **9 Oct evening** and Algorithm 1/UAV test report on **Monday morning, 12 Oct**.
- **8 Oct, 20:56, Mr. Huu:** immediate request for original processed image containing convex and non-convex regions **and** the resulting convexified image.

**Requirement classification:** Dates, images and Algorithm 1 come directly from messages/the paper; suggested folder names, acceptance tests, A/B comparisons, benchmark tables and internal execution order are engineering recommendations to make deliveries verifiable.

## Algorithm 1 decisions and validation

Deferred placeholder; B0-B6 above carry the intended pipeline.
No Algorithm 1 or Voronoi-engine changes were made by Step A or this
documentation consolidation. The following additional constraints
preserve the former Algorithm 1 specification.

### Authority and scope

Use the latest primary manuscript [primary manuscript](../../../Feature4_leaf_tree_non_GPS-2026100615h.pdf), Section 2 (pp. 3-8), Algorithm 1 in Section 3 (pp. 8-10), Section 4.2 (pp. 12-15) and Appendix 7.1 (pp. 17-18). The supporting [supporting paper](../../../main.pdf) explains the legacy CGAL prototype; it cannot override the primary paper. See [PAPER_NOTES.md](../PAPER_NOTES.md) for discrepancies.

### Decisions to resolve before implementation

- Original region definition and dataset provenance; holes/multi-component support and how existing engine preconditions constrain the primary model.
- Field definitions, coordinate units, radius, bin ordering, pixel-area weights and clipped-border policy.
- Candidate tolerance/deduplication, degenerate ties, prescribed riverbank and distance residual checks.
- Migration/versioning of the existing normalized 64D database and legacy river-interface candidates.
- Reference georeferencing and whether image-center pose estimation is an explicitly separate extension.

Can Gio's raw-channel ExG thresholds, grayscale appearance and 160-pixel radius reproduce that example only. Its disk sites and 2048x1536 image differ from the legacy experiment; do not treat the older experiment as reproduction evidence.

### Later validation targets

Synthetic nearest-set/candidate checks, unchanged ownership for exact parent-piece unions, finite nonnegative 128D descriptors, analytic/simple pixel-sum checks, identity zero-distance matching, explicit empty/ambiguous outcomes, and reproducible reference/query experiments. Report pixel errors for crop coordinates unless independent scale/georeference justifies other units. Same-image crops do not validate real-flight accuracy.

Before changing geometry algorithms to reconcile discrepancies, present the proposed change and obtain approval. Task02 deliverable 1 remains the immediate priority.

The output is the matched reference **candidate's map position**, not an
image-center pose. The radial-angular descriptor domain is explicitly
`B(x*,R) intersect Omega`. Resolve the field, clipping, binning, pixel-area,
matching and database-version contracts before implementation/evaluation.

---

## Step B execution record — 2026-10-09

The owner subsequently authorized and requested execution of Step B. This
section records actual completion without changing the original 8 October
dates, recipients, reporting commitments or historical estimates above.

- [x] Native C++17/CGAL/pybind11 partition API and Python GeoJSON CLI.
- [x] Greene primary with documented O(n log n) geometric-operation bound;
      HM explicit comparison, rejected as primary by adverse scaling.
- [x] Known L/U examples, 20 unchanged convex controls, CW/CCW, closure,
      collinear, tiny/narrow-neck and explicit invalid/unsupported cases.
- [x] Seven individual crowns (27, 64, 97, 90, 88, 2, 8), then all 106 serially.
- [x] Exact CGAL partition/simple/convex/area/input-vertex validation and
      independent GEOS union, overlap, area and boundary checks.
- [x] All 106 accepted by both backends: Greene 4,115 pieces / HM 4,417,
      zero failed parents. Explicit output-edge subdivision on region 47
      preserves the original set and passes the final CGAL validator.
- [x] Parent-labelled GeoJSON, CSV/JSON diagnostics, tiny-piece/area statistics,
      full aerial before/after images and seven close-up comparisons.
- [x] Deterministic shallow/deep sawtooth and star at n=32–4096; all 48
      backend/case combinations accepted. 5 warmups, 31 native samples,
      calibrated blocks at least 10 ms, median/P90 and normalized plots.
- [x] Full regression suite: 306 passed, 8 pre-existing dependency warnings,
      35.68 s; Step B contributes 146 tests.
- [x] Tested PowerShell instructions, saved logs and 3–5 minute demo guide.
- [ ] Supervisor review/sharing: no message was sent on the owner's behalf.
- [ ] Descriptor-quality assessment, production latency thresholds,
      hole/multiple-component support and Algorithm 1 integration.

At n=4096, Greene medians are 11.893–12.021 ms, with final doubling ratios
2.155–2.213. HM sawtooth medians are 561.498–565.853 ms, with doubling ratios
3.943–3.980; this is near-quadratic empirical growth on these families, not
an asymptotic proof. Exact arithmetic, validation, independent verification,
bindings and rendering remain separate costs.

The threshold for tiny fragments was set to 0.001 of parent area:
Greene has 926 such pieces; HM has 1,082. All pieces remain in the output.
Before integrating any distance/descriptor pipeline, retain parent IDs and
assess fragmentation without treating pieces as independent sites.

Read [Step B overview](convex/partition/README.md),
[technical report](convex/partition/TECHNICAL_REPORT.md) and
[CLI/demo guide](convex/partition/CLI_DEMO.md).
Artifacts are isolated under
[step_b_2026_10_09](../../results/convex_partition/partition/step_b_2026_10_09/).
Branch/index/pre-existing-change and hash checks are recorded in that run's
evidence directory. Missing historical artifacts are disclosed separately;
this run does not regenerate or overwrite historical outputs.
