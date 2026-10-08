# UAV Feature 4 — Convex Processing & Algorithm 1 Implementation Plan

> **Updated:** 8 October 2026  
> **Owner:** Tran Tuan Nghia  
> **Supervision / coordination:** Prof. Phan Thanh An, Mr. Pham Thanh Huu, Mr. Tran Anh Dung  
> **Primary sources:** `Feature4_leaf_tree_non_GPS-2026100615h.pdf` (18 pages) and project messages exchanged on 7–8 October 2026.  
> **Status:** Planned. No task is marked complete because execution evidence has not been supplied in this conversation.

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

### A0 — Inspect and validate polygon inputs

- **Input:** Already-preprocessed polygon regions described by Mr. Huu; existing segmentation/contour data in the repository; background image or overlays.
- **Tasks:**
  - [ ] Identify coordinate units (pixels/meters), CW/CCW winding, closed rings, holes, multiple components, self-intersections and collinear vertices.
  - [ ] Validate simplicity, non-emptiness, minimum vertex count, orientation and stable source-region IDs.
  - [ ] Assemble test cases: convex, mildly concave, deeply concave, collinear edges, tiny polygons and deliberately invalid inputs.
- **Tools:** C++17, CGAL polygon validation/geometry, existing repository; optionally Python, OpenCV, Matplotlib.
- **Output:** Validated `input_regions`, polygon test fixtures, `01_regions_original.png`.
- **Acceptance:** Valid polygons retain stable region IDs; invalid geometry is flagged explicitly, not silently altered or allowed to crash the pipeline.

### A1 — Convexity detection

- **Input:** Validated polygons from A0.
- **Tasks:**
  - [ ] Identify an appropriate CGAL API or consecutive-edge cross-product/orientation test.
  - [ ] Implement `is_convex` and classify each polygon `convex` or `non-convex`.
  - [ ] Test collinear vertices, both orientations, very small polygons and near-degenerate geometry.
  - [ ] Analyze complexity **in terms of vertex count `n` per polygon**. Aim for `O(n)` or `O(n log n)` as discussed with Mr. Huu. Distinguish theoretical bounds from measured runtime.
- **Tools:** CGAL (`Polygon_2::is_convex()` where supported), C++ unit tests/GoogleTest or existing test suite, `std::chrono` benchmark.
- **Output:** Per-region classifications, `02_regions_classified.png`, test results, runtime table.
- **Acceptance:** Correct against hand-verified synthetic fixtures; every region is classified; complexity is explained.

### A2 — Convex partition

- **Input:** Non-convex polygons from A1; convex polygons remain unchanged.
- **Tasks:**
  - [ ] Evaluate `CGAL::approx_convex_partition_2` as proposed by Mr. Huu.
  - [ ] Check the actual CGAL version's input preconditions and properly handle holes/multi-components; do not assume non-simple polygons are supported.
  - [ ] Preserve `parent_region_id = k` on each convex piece `P_k1, ..., P_km`.
  - [ ] Verify every piece is convex; piece interiors do not overlap; their union reconstructs the original polygon within a documented tolerance; total area is preserved within tolerance.
  - [ ] Record pieces per region, smallest piece area, area distribution, and optionally minimum width/other useful shape statistics.
  - [ ] **Verify the actual complexity from CGAL documentation or algorithm references.** Do not assume `approx_convex_partition_2` is `O(n log n)` just because an AI suggestion or message said so. If quadratic behavior is observed, investigate alternatives or the direct non-convex route.
- **Tools:** CGAL Partition_2, appropriate validity/convexity checks (including `is_valid_partition_2` if compatible), C++, benchmarks, Python/OpenCV/Matplotlib.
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

## 4. Suggested repository deliverable layout

**These paths are proposed conventions, not filenames mandated by the supervisors.**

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
