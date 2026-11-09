# Milestone 2 frozen implementation contract

Only M2 is authorized. The 112-query final benchmark and DenseUAV comparisons
belong to M3. All new code, caches, prepared RGBs and outputs remain under
`experiments/hcmut_feature 4/`. Existing experiments and datasets are imported/read only.
The user's project-specific no-commit/no-push instruction remains in force.

## Reuse and adaptations

- Reference: immutable `full_867dd819c5`, all 4,408 stable M1 vertex IDs. The
  globally prepared 0.20m RGB and valid mask are hash-checked and reused. Neither
  global segmentation nor GVD is rerun. Original R is checked against its hash.
- Fields: `experiments/algo_1/common.py:paper_example_fields` on RGB uint8.
- Descriptor: `experiments/algo_1/06_descriptor/code/descriptor.py:
  compute_integral_descriptor`, unchanged. It already limits sampling to a
  radius-support window, even with full-frame field arrays.
- Query: **call `experiments/algo_1/run_pipeline.py:run_pipeline` directly**,
  with explicit output pointing inside each fresh M2 query directory. It calls
  existing crown segmentation, hull construction, no-EDT numerical candidates,
  CC medoids and descriptor sweep. No copy/reimplementation of these kernels.
- Matching: `experiments/algo_1/07_matching/code/weighted_matching.py:
  rank_candidates`, unchanged exhaustive weighted search and exact-tie policy.
- Optional calibrated query preparation: `experiments/hcmut_v2_feature4/
  preprocessing.py:QueryFrame,prepare_rgb`; never old per-gallery databases.
- Newly authored adapters perform input/hash checks, M1 index mapping, support
  rejection, unknown-geometry bookkeeping, conditional center conversion,
  output/figure generation and pilot replay. These additions do not imply
  unmodified end-to-end equivalence to the older ref_query program.

`experiments/ref_query/database.py` calls the complete descriptor pipeline and
would repeat M1 if run directly on R. `locate.py` calls a same-scale localization
wrapper whose center extension does not establish unknown GSD/heading support.
Those entrypoints are audited, not invoked against this independent dataset.

## Mathematical specification and units

See `docs/PAPER_NOTES.md` in the repository: primary manuscript Definitions
2.10–2.13 and Section 3 define raw geometry/appearance blocks and positive
weighted Euclidean matching. Section 4.2 supplies the illustrative fields.

- `Phi = clip((2G-R-B-5)/87,0,1)` on raw 8-bit channels.
- `g = (.299R+.587G+.114B)/255`.
- Four rings with edges `[0,20,40,60,80]` working pixels, sixteen sectors each;
  counterclockwise from +x; lower-left image frame, +y up.
- Pixel-center quadrature, half-open `r<R`, area per sample = 1 working px2.
  `S=[W_geom,W_app]`, float64, 64+64=128D. No normalization or field thresholding.
- `d=sqrt(1*||delta W_geom||2^2 + .5*||delta W_app||2^2)`.
- R=80 and query tau_s=80 come from existing approved descriptor config, weights
  1/.5 from ref_query's example. These choices were frozen before query pixels
  or errors were inspected, are not universal paper constants, and have not
  been optimized on HCMUT.
- Reference R=80px corresponds to 16m at 0.20m/px. Both raw blocks are in working
  pixel-area units (appearance is gray-weighted area). No scale normalization.
- Reference selection retains all valid-support M1 vertices; no additional
  reference CC-medoid suppression. Query uses existing tau_s=80 CC medoids.
  The descriptor config carries tau provenance but the matching compatibility
  function intentionally excludes tau from descriptor-value compatibility.
  This asymmetric selection policy is explicit, not an extra hidden filter.
- Both reference and query descriptors require a full disk within the image.
  Any invalid sampled reference pixel rejects that descriptor; every exclusion
  remains in the full M1 ledger. This is stricter support eligibility than the
  kernel's disk-intersect-image mathematical integration, and does not change
  descriptor values of included candidates. Zero descriptors remain flagged.
- Segmentation uses Lab/Otsu logistic fields and watershed EDT internally; the
  integral descriptors use the separate paper-example fields above. No EDT is
  used as the nearest-hull GVD distance model.

## Unknown scale and heading

Without independent camera/flight calibration, the adapter uses an explicit
computational resize to maximum side 1024px, retaining aspect up to integer
rounding. It reads no EXIF/XMP/GPS/GT metadata. Nominal pipeline GSD=0.20 merely
fixes the existing morphology's pixel parameters. It is **not a measured query
GSD, scale correction or physical support equivalence**. The descriptor sectors
remain in the query's own image orientation. These matches are pixel-frame
retrieval diagnostics; their geographic correctness is unknown. Neither scale
search, rotation search nor GPS-derived alignment is silently introduced.

Query `estimated_query_center_utm` stays null in this mode. A best reference
candidate is not the query center; matching is not proof of localization.

## Optional independently established center model

A calibration JSON maps `Map_1/DJI_....JPG` to exactly these keys:

```json
{
  "source_gsd_m_per_px": 0.0,
  "heading_clockwise_grid_north_deg": 0.0,
  "source": "Replace with actual independent non-GNSS calibration provenance",
  "uses_gnss": false,
  "independently_verified": true,
  "nadir_planar_verified": true
}
```

The illustrative zero GSD deliberately fails validation: do not copy guessed
numbers into inference. Supply the map using `--calibrations <JSON>` only when
the physical inputs and near-nadir planar assumptions are justified. The
adapter validates the declaration; it cannot independently certify its truth.
Relative altitude, focal-equivalent EXIF and an unverified DJI yaw are not
accepted as established inputs. GPS fields are not accepted.

Existing QueryFrame rotates/scales into a centered north-up crop at reference
GSD without padded pixels. With q=(x,y) the matched working query candidate in
lower-left pixels and c=(W/2,H/2), the conditional center is:

`estimated_center_EN = matched_reference_vertex_EN + 0.20*(c-q)`.

The source image center maps exactly to this cropped working center. Analytic
tests cover cardinal and oblique headings, scale and axis signs. This model
requires a correct correspondence and planar geometry. Exact matching ties
retain hypotheses but suppress a single center prediction.

## Development pilot and preserved failures

Before opening query pixels, reserve the first three V2 JPEG paths in ordinal
order as development. Metadata CSVs, query GPS, GT and DenseUAV outputs are not
read. Record reservation in every pilot manifest; do not later call these
independent held-out test queries. No parameter changes are based on pilot
retrievals. All remaining 109 are untouched by M2. M3 must report the split
explicitly if producing an all-112 descriptive result.

Run a one-query pilot, then a three-query batch with `--reuse` pointing to the
one-query pilot. Reuse hashes are checked; the first query pipeline is not
recomputed. Cached descriptors are reranked deterministically, with independent
integration spot checks. Empty queries/databases and exact ties remain explicit;
distances/gaps are uncalibrated diagnostics without an invented success threshold.
Top-5 lists candidate pairs, potentially repeating a query or reference vertex;
they are not five independent center predictions.

All predictions are frozen before evaluation. No ground-truth evaluation is
implemented in this milestone. Unknown geometry is a scientific limitation,
not replaced with candidate coordinates masquerading as image-center positions.
