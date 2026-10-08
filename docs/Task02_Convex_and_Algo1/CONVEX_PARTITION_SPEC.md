# Task02 - Deliverable 1: Convexity detection and convex partition

Status: specification only, prepared 2026-10-08. No classifier or partition implementation has been added.

## Priority and source

This is the highest-priority deliverable. The supervisor request is a before image identifying convex/non-convex regions and an after image partitioning exactly those same regions. M1 reporting is Friday evening, 9 October 2026, according to [UAV_Feature4_Task_Plan_English_2026-10-08.md](UAV_Feature4_Task_Plan_English_2026-10-08.md) (A0-A3). Convex partition is a separate preprocessing investigation; the primary manuscript does not require it for Algorithm 1.

## Input contract

- Read existing preprocessed polygon regions or derive working copies from the existing segmentation/GeoJSON artifacts; record provenance, file hash, region definition and background image. Do not change source datasets.
- Every original region has a unique, stable `region_id`, rings, coordinate units, axis convention, and domain/extent. Existing `Region` stores `(n,2)` float64 rings without a repeated closing vertex, plus hole flags, and can represent multiple components.
- Validate finite coordinates, at least three distinct vertices, positive area, simple rings, winding, ring closure, repeated/collinear vertices, hole containment, components and region IDs. Record each input's status; never silently drop or repair an invalid polygon.
- Initial partition target: a valid simple polygon without holes. Normalize CW input to CCW on a documented working copy. Removing a redundant closing vertex must be recorded and must not change the represented set.
- Holes and multiple components must receive explicit supported/unsupported status. A later multi-component implementation must preserve the parent ID and validate the whole union. Never fill holes or pass all rings as one simple polygon. Self-intersections, non-finite coordinates and degenerate area are explicit failures.
- Coordinate units are supplied, not inferred as ground truth. Existing world coordinates use x right, y up, and pixel centers `((c+0.5)*gsd, (H-r-0.5)*gsd)` relative to a lower-left origin. Pixel inputs require an explicit conversion/overlay convention.

## Planned operation and outputs

1. Validate each region and record convex/non-convex/invalid/unsupported status. Convexity detection should be linear in vertex count once simplicity is established; measure validation separately.
2. Return an unchanged geometry for valid convex input. Evaluate `CGAL::approx_convex_partition_2` for non-convex simple polygons; no implementation is authorized in this preparation task.
3. Export every piece with `parent_region_id`, deterministic `piece_id`, vertices, area, units and algorithm/version metadata. Preserve the original site identity even when it has multiple pieces.
4. Export classifications and validation diagnostics as JSON/CSV; partition polygons as JSON or GeoJSON; benchmark/fragmentation tables; test logs; and a concise summary.

Suggested records:

- Region: `region_id, status, reason, n_vertices, area, winding, n_holes, n_components, is_convex` (null when invalid/unsupported).
- Piece: `parent_region_id, piece_id, vertices, area, is_convex`.
- Run: input hashes, backend/CGAL version, coordinate system, kernel/predicates, tolerances, elapsed stage times and failures.

Future artifacts belong in `results/convex_partition/figures/` and `results/convex_partition/metrics/`. Preparation logs in metrics are not partition results.

## Geometric acceptance

- Each accepted piece is simple, nonempty, CCW and convex. Collinear boundary vertices do not make an otherwise convex positive-area polygon non-convex.
- Piece interiors do not overlap. The union reconstructs the original region, including holes when supported. Total area is preserved.
- Record symmetric-difference area, total overlap area, area-sum error and maximum boundary discrepancy. Declare absolute/relative tolerances with coordinate units before evaluating; do not select tolerances to conceal failures.
- Use CGAL `convex_partition_is_valid_2`/`partition_is_valid_2` when compatible, plus independent union/area checks. Area equality alone cannot prove absence of gaps or overlaps.
- Valid convex input returns one geometrically identical piece. Parent IDs survive all exports; invalid/unsupported inputs have diagnostics and cannot masquerade as successful partitions.
- Fixtures must cover triangle/rectangle, mild and deep concavity, narrow necks, many reflex vertices, CW/CCW, collinear edges, repeated closure/vertices, tiny and nearly degenerate geometry, holes/multi-components, self-intersection and NaN/Inf. Hand-verified cases and independent geometry checks should exercise behavior, not mirror the implementation.

## Visualization acceptance

- `01_regions_original.png`: source geometry and IDs.
- `02_regions_classified.png`: convex and non-convex regions in distinct colors; invalid/unsupported status visible in the legend/report.
- `03_regions_convex_partitioned.png`: same input regions, visible piece boundaries, colors grouped by parent region.
- Optional `04_before_after_comparison.png`: side-by-side summary.

Before/after panels must share extent, units, scale, axis orientation and background. Include legends, parent IDs, region/piece counts and a scale indication. Preserve useful shape distinctions; report tiny fragments rather than hiding them or changing segmentation to improve the figure.

## Performance and fragmentation measurements

Measure validation, convexity, partition, verification and export separately using C++ `std::chrono::steady_clock` or an equivalent monotonic clock. Record per-region vertex count n, reflex count, piece count, elapsed times, warmups/repetitions, median and spread, hardware, compiler, Release configuration and CGAL version. Benchmark increasing n and adverse concave shapes as well as real inputs; measure Python binding overhead separately where relevant.

Report smallest/median/max piece area, piece-area fractions, tiny-piece counts under a declared threshold, and optionally minimum width/aspect ratio. Fragmentation may weaken later descriptor discrimination; it is not a reason to merge or relabel original sites without approval.

CGAL 6.2.1 documents Hertel-Mehlhorn postprocessing as O(n) time/space **given a triangulation**. That is not a bound for the entire call including triangulation, validation and bindings. Do not label the complete pipeline O(n) or O(n log n) without a justified triangulation bound. Greene's alternative has a documented O(n log n) stage given a monotone partition. No runtime has been measured for Task02 deliverable 1 yet.

References: [CGAL partition user manual](https://doc.cgal.org/6.2.1/Partition_2/index.html), [function preconditions and validation APIs](https://doc.cgal.org/6.2.1/Partition_2/group__PkgPartition2Ref.html).

## Completion evidence

At least the classified before image and partitioned after image, parent-labelled geometry, correctness tests, failures/unsupported cases, performance/fragmentation tables and a reproducible command. Retain the distinction between actual results and planned outputs. Algorithm 1 and Voronoi-engine changes are outside Task02 deliverable 1.
