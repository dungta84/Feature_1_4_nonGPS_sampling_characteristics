# Worst-case complexity and correctness

Let K be the number of original regions, N = H×W the global raster size,
N_k the number of pixels in region k's hull bounding rectangle, A = ΣN_k,
and V the input polygon boundary complexity. Always A ≤ KN. Let E denote
the edge complexity entering a particular vector overlay, and I its intersection
events; dense arrangements may have I = O(E²).

## Resolution bounds

| Stage | Time | Additional working memory |
|---|---|---|
| Multi-source FIFO BFS per rectangle | Θ(N_k) | O(N_k) distances and queue |
| Exact Euclidean EDT per rectangle | O(N_k) in fixed dimension | O(N_k) |
| Eligible candidate updates over all rectangles | O(A) | O(N) best/second-best/owner arrays |
| Primary policy and original locking | O(N) | O(N) |
| Each complete resolver | O(N + A), worst case O(KN) for K≥1 | O(N + max N_k), excluding prepared input |

The initial/global array work costs O(N), even for a small total cropped area;
therefore `O(A)` alone is not a bound on the complete shipped call. An empty
family costs O(N) when an explicit nonempty grid is supplied. Queue counters
verify that each ROI pixel is enqueued once; each valid grid edge is checked in
both directions. EDT calls are counted, but SciPy's internal operations are not.

Prepared input stores seed and eligibility masks totaling O(A), in addition to
O(N) original labels and coverage. Including prepared raster input, peak raster
storage is O(N + A). No K×N distance tensor is stored.

A single unrestricted global label propagation/feature transform can be linear
in N, but it cannot in general retain the nearest **eligible** winner and runner-up
for overlapping hulls. A noncovering region may be globally closest. Discarding
its propagated label does not recover the suppressed competing region. Both
implementations retain distinct-region candidates rather than claim that shortcut.

## Why the assignment is correct

For BFS, simultaneous zero-distance seed initialization and FIFO traversal visit
each rectangle pixel at minimum four-neighbor path length. Without obstacles,
this is the minimum Manhattan distance to that region's original seed pixels.
A shortest path between two rectangle pixels fits inside their coordinate
rectangle, so cropping to the hull bounding rectangle does not change that metric.

EDT returns minimum Euclidean distance to seed centers. All seeds for the region
are in its rectangle; cropping introduces no additional seeds or artificial
background targets because the transform input is the inverted seed mask.
Both methods measure distance to original segmentation samples, never centroids.

Sorted region processing and streamed minima retain the nearest two distinct
eligible IDs. Full-policy exact ties retain the smaller ID; threshold policies
mark ambiguous expansion only. Protected pixels are overwritten with their
original owner after candidate assignment.

For vector export, additions are restricted to the owning hull and have the union
of every original removed. Different labels' pixel cells have disjoint interiors.
Intersection/subtraction cannot create positive-area overlap. Inserting the
unchanged, originally disjoint originals then preserves all original geometry
without positive-area conflicts, subject to the stated GEOS area tolerance.

## Costs excluded from resolver timing

- Preparation: raster-array work O(N + A), plus point-in-polygon tests and source
  validation. A conservative naive containment bound is O(A×V); STRtree prunes
  practical pair checks but worst-case candidate pairs remain O(K²). Polygon
  intersection/union work depends on boundary/intersection complexity.
- Export: this implementation scans full label masks for every ID, O(KN), then
  unions horizontal-run cells and performs hull/original overlays. Geometry
  operation counts and output complexity depend on E and I. GEOS gives no
  end-to-end linear-grid guarantee; do not extend EDT's O(N_k) bound to export.
- Validation: O(KN) mask checks, plus distinct-ID membership checking and vector
  overlaps/area operations. Membership may sort arrays for widely spaced IDs.
  Pair candidates can be O(K²); intersection cost is additional.
- Local junctions: sorting nine neighbor IDs per pixel is O(N). Per-tuple
  clustering allocates/scans the global grid; with T distinct junction tuples,
  the implementation costs O(TN + J), where J is the number of junction pixels.
- Exterior diagnostics: K whole-domain EDTs and four-minimum updates cost O(KN)
  raster time and O(N) streamed working memory. Polygon outside tests, per-tuple
  clustering and O(K) continuous distance checks for each witness are additional.
- Plotting/serialization: depend on output vertices, image dimensions, compression
  and filesystem performance. They are measured separately, not assigned a
  misleading linear-grid bound.

As geometry arrangement events can be quadratic in E, and the shipped pipeline
uses general GEOS operations, **O(KN) is the raster resolver bound, not a certified
bound for the complete benchmark/export pipeline**. Scaling measurements support
runtime observations; they do not prove a worst-case asymptotic bound.

## References and limitations

SciPy documents an [exact Euclidean transform of sampled binary input](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.distance_transform_edt.html).
The installed SciPy implementation uses the Maurer/Qi/Raghavan feature-transform
method; its exact implementation source can be inspected in
[ni_morphology.c](https://github.com/scipy/scipy/blob/v1.18.1/scipy/ndimage/src/ni_morphology.c).
[Felzenszwalb and Huttenlocher](https://www.cs.cornell.edu/dph/papers/dt.pdf)
also establish linear-time distance-transform algorithms in fixed-dimensional
grids; their algorithm is supporting theory, not a claim about SciPy's backend.

Raster EDT is exact to **sample centers**, not exact continuous polygon distance.
BFS uses a different metric and has orientation bias. The same physical ambiguity
width does not make BFS and EDT partitions equivalent. Shared output boundaries
and multipart regions are intentional. Junction witnesses use explicit tolerances;
they do not establish candidate stability or compatibility with the existing CGAL
wrapper's strict region-separation contract.
