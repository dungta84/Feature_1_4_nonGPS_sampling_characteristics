# Milestone 2 execution report — 2026-10-21

M2 implementation and the declared unknown-geometry development pilot are
complete. Real query-image center localization and its accuracy are not
established. No final 112-query benchmark or DenseUAV comparison was run.

## Scope, source reuse and frozen parameters

All new code, configuration, tests, temporary files and outputs are under
`experiments/hcmut_feature 4/`. Existing `experiments/` and the external dataset are unchanged.
The original M1 bundle `full_867dd819c5` and preparation cache are hash-verified
and reused. There is no repeated full-R segmentation/GVD or per-gallery reference
extraction. No training or fine-tuning occurs.

Query extraction directly calls `experiments.algo_1.run_pipeline.run_pipeline`.
Fields, integral descriptor, candidates, CC medoids, and weighted matching use
the existing experimental implementation. New M2 adapters handle M1 indexing,
support eligibility, georeferencing/conditional centers, manifests, replay and
visualization. See [the implementation contract](milestone_2_specification.md)
for exact functions, axes, units, equations and limitations.

Frozen parameters: four rings, sixteen sectors, 128D raw S; R=80 working px;
query tau_s=80px; lambda_g=1, lambda_a=.5; no normalization. The reference
uses all M1 vertices with valid support, with no added CC-medoid suppression.
No parameter was selected using query errors or ground truth.

## Reference result

Bundle: [run_0bdfeb70d2](../outputs/m2_reference_db/run_0bdfeb70d2/).

| Measurement | Result |
|---|---:|
| Immutable M1 vertex IDs accounted | 4,408 |
| Included reference descriptors | 3,483 |
| Excluded: invalid sampled support | 908 |
| Excluded: insufficient image support | 17 |
| Included all-zero descriptors, flagged | 2 |
| Independent integration spot checks | 8 |
| Maximum spot-check absolute discrepancy | 6.8213e-13 working pixel-area units |
| Reference extraction wall time | 11.286 s |
| Peak main-process working set | 820,076,544 bytes (0.764 GiB) |
| Bundle size / compressed descriptor NPZ | 7,681,777 / 4,816,152 bytes |

Reference support is 16m at M1's 0.20m/px. Every descriptor row retains its M1
vertex_id, lower-left analysis pixels, native R upper-left pixel-edge coordinates
and EPSG:32648 E/N. All 925 exclusions remain in reference_candidates.csv.
Reference schema, frozen config, source/input hashes and manifest are included.

## Independent development pilot

One-query bundle: [run_65e0963602](../outputs/m2_queries/run_65e0963602/).
Three-query bundle: [run_47fcaf6ed1](../outputs/m2_queries/run_47fcaf6ed1/).

The first three ordinal JPEG paths were reserved before pixel decoding as
development: Map_1/DJI_0008.JPG, DJI_0041.JPG and DJI_0048.JPG. The remaining
109 queries were not decoded/processed in M2. These three must not later be
represented as independent held-out test queries. They are all in Map_1; this
is a deterministic engineering pilot, not a representative flight assessment.
No query metadata CSV, EXIF/XMP GPS, ground truth or DenseUAV predictions were
read. Predictions were frozen without any geographic-error calculation.

| Query | Hull sites | Raw numerical candidates | CC medoids | Usable descriptors | Support exclusions |
|---|---:|---:|---:|---:|---:|
| Map_1/DJI_0008.JPG | 255 | 457 | 1 | 1 | 0 |
| Map_1/DJI_0041.JPG | 169 | 289 | 7 | 3 | 4 |
| Map_1/DJI_0048.JPG | 144 | 244 | 5 | 2 | 3 |

Here raw numerical candidates means the existing pipeline's union of refined
unique candidates, not the sum of all grid seed attempts reported by M1.
All three produce a unique nearest descriptor minimum with matching_status
`matched`; overall status is `candidate_retrieval_only`. This does not establish
that any correspondence is geographically correct. Every query has
`estimated_query_center_utm=null`, with an explicit unknown-scale/heading reason.
Candidate location and query-center fields are separate. Top-5 records pair
hypotheses, not five independent image-center estimates.

The first image pipeline was reused in the batch, not recomputed. One-query
pilot elapsed 29.730s, peak 382,418,944 bytes. Three-query batch elapsed 52.751s,
including replay/visualization of the first query and extraction of the two new
queries; peak 394,326,016 bytes (0.367 GiB). The two newly extracted queries took
25.392s and 24.809s inside process_query. Times exclude import startup/final
manifest hashing. Per-process peaks are not aggregate system memory peaks.

Saved outputs include prediction CSV/JSONL, per-query candidate/match tables,
descriptors, frame and failure diagnostics, query/support/reference zoom figures,
and the original experimental pipeline's diagnostic geometry/figures. All three
query/reference overlays were visually inspected; no parameters were changed
following inspection. Their appearance does not prove correct correspondence.

## Verification and preserved failures

[Verification report](../outputs/m2_verification/run_fd8fea1ddc/verification.json):
all 4,408 M1 IDs accounted, descriptor NPZ/index correspondence, concatenated
blocks, reference UTM mapping, unchanged image bytes, manifests and deterministic
replay of all three query top-match lists passed. Eight reference and six usable
query descriptor integration checks agree with an independent accumulation.

[Final test run](../outputs/m2_tests/run_e61f27101d/pytest.log): **108 passed,
zero failures/errors/skips**, pytest elapsed 33.45s (JUnit suite time 33.407s).
It includes M1 real geometry/coordinate regression, existing numerical/CGAL
controls, existing descriptor/bin/matching tests, analytic center recovery at
five headings, unknown-geometry suppression, support checks, empty/tied matching,
Windows extended-path handling, strict kernel hashes and saved real M2 replay.

One non-failing PytestCacheWarning records a Windows access-denied rename while
creating its isolated node-ID cache. Logs/JUnit were written and all tests ran;
no environment permissions or historical cache files were changed. The initial
pre-extraction test run had 104 passes and one expected integration skip, resolved
by the final real-data test run.

The first batch attempt `run_346a3c7e75` stopped before query recomputation:
the existing pipeline returns a Windows extended path (`\\?\`), which the new
containment guard did not normalize. The adapter now calls the existing
canonical_path helper first. The incomplete attempt is preserved. Database and
first-query outputs were reused, with adapter source-hash changes recorded in
the resumed manifest. Critical descriptor, geometry/preprocessing kernels,
config and M1 sources remain strict. Tests verify this distinction and reject
changed kernels or artifact bytes. No original output bytes were patched.

## Scientific limitations

- Real query GSD and grid-north heading are unknown. The 1024px maximum-side
  resize is computational only. Nominal pipeline GSD=.20 fixes morphology
  parameters; it is not measured scale or physical descriptor equivalence.
  Image-frame angular sectors are not rotation invariant. Retrieval cannot be
  interpreted as geographic localization under these conditions.
- The optional independently calibrated north-up planar center model is tested
  analytically, but no such calibration was supplied for these real queries.
  Exact ties suppress a single center prediction. Even with calibration, a
  correct correspondence and planar/nadir assumptions would still be required.
- Existing tau_s CC clustering chains points through neighbors. Largest clusters
  contain 457/275/234 raw candidates, with diameters 1127.21/1004.92/1035.98px,
  despite tau_s=80px. This can collapse an image's evidence to one medoid. The
  behavior is preserved and reported; no metric-driven tau change was made.
- Two zero reference descriptors remain explicit. Empty/zero fields can create
  ambiguous matches. Distances and gaps are uncalibrated, with no acceptance
  threshold or claimed confidence probability.
- M1 is a sampled global 0.20m approximation, not certified native-resolution
  GVD. Crown hull overlap, white-padding influence on Otsu, semantic vegetation
  errors, strict support exclusions, cross-date changes, provisional query GPS
  and unknown map registration accuracy remain limitations.
- No localization accuracy, success rate or DenseUAV superiority/inferiority
  claim is supported by this M2 pilot. M3 has not been executed.

## Reproduction without expensive recomputation

From repository root:

```powershell
& '.\experiments\hcmut_feature 4\scripts\run_m2.ps1' verify --database 'experiments/hcmut_feature 4/outputs/m2_reference_db/run_0bdfeb70d2' --pilot 'experiments/hcmut_feature 4/outputs/m2_queries/run_47fcaf6ed1'
& '.\experiments\hcmut_feature 4\scripts\run_m2.ps1' test --database 'experiments/hcmut_feature 4/outputs/m2_reference_db/run_0bdfeb70d2' --pilot 'experiments/hcmut_feature 4/outputs/m2_queries/run_47fcaf6ed1'
```

Optional full pilot replay, reusing all three extracted query pipelines:

```powershell
& '.\experiments\hcmut_feature 4\scripts\run_m2.ps1' pilot --database 'experiments/hcmut_feature 4/outputs/m2_reference_db/run_0bdfeb70d2' --reuse 'experiments/hcmut_feature 4/outputs/m2_queries/run_47fcaf6ed1'
```

These commands create fresh run folders. They never rebuild the reference DB.
See README for fresh extraction commands, and the frozen specification for
optional non-GNSS calibration inputs. No commit or push was performed.
