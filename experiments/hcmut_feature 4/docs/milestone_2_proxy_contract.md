# M2 output clarification — candidate-position proxy

The owner confirmed that positions for all 112 queries and the geographic
metadata of R already exist. No new collection of query positions is required.
They remain evaluation-only inputs: M2 inference must not read query GPS/GT.
The first three V2 images are explicitly approved as development.

M2 exports the matched full-R reference vertex as the predicted candidate
position. Query-center geometry is optional and is not a prerequisite for this
output. Unknown query scale/heading remain explicit limitations. M3 is not
authorized by this clarification and has not been started.

## Current output schema

Fresh versioned bundle:
[run_99b82bc2cd](../outputs/m2_queries/run_99b82bc2cd/).

- `predicted_candidate_position`: `[easting_m,northing_m]` of the best matched
  reference vertex, in EPSG:32648. Null if no match. Exact minimum ties remain
  flagged; their first pair is only the deterministic diagnostic choice.
- `estimated_query_center`: null for all three real queries, because a reliable
  candidate-to-center transform is unavailable. A candidate is never copied
  into this center field.
- `reference_vertex_id`, reference manifest SHA, query image SHA, per-query
  candidates/descriptors, top matches, exact-tie diagnostics, status and reason
  preserve the data required for later audit/evaluation.
- `evaluation_error_semantics` identifies any future comparison against query
  GT as **proxy localization error**, not corrected image-center error.
- `proxy_localization_error_m=null` and `evaluation_performed=false`: no GT has
  been read and no geographic error is computed in M2.
- Legacy `matched_reference_vertex_utm` and `estimated_query_center_utm` aliases
  remain for compatibility. JSON null values serialize as empty CSV cells.

See [prediction_schema.json](../outputs/m2_queries/run_99b82bc2cd/prediction_schema.json),
[prediction CSV](../outputs/m2_queries/run_99b82bc2cd/predictions.csv) and
[complete prediction JSONL](../outputs/m2_queries/run_99b82bc2cd/predictions.jsonl).

The export replay reused **all three query pipelines** and the same 3,483-row
reference database. No reference/query segmentation, GVD or descriptor extraction
was rerun. Cached descriptors were loaded, reranked, checked and serialized with
the clarified fields. Frozen parameters and all predicted reference vertices
are unchanged; the old runs remain intact. Replay took 2.574 seconds inside
the pilot function, excluding import startup/final manifest hashing.

The reserved development images remain Map_1/DJI_0008.JPG, DJI_0041.JPG and
DJI_0048.JPG. This schema update does not process any of the other 109 images.

Validation: [114 tests passed](../outputs/m2_tests/run_f1e25cb788/pytest.log)
in 34.83s, zero failures/errors/skips. New tests cover explicit candidate/center
separation, unavailable/ambiguous outputs and rejection of malformed UTM values;
saved real-data verification checks the v2 fields against replayed matches.

## Deferred evaluation meaning

If authorized in M3, the projected Euclidean distance between this candidate's
E/N and existing query GT E/N may be reported as `proxy_localization_error_m`.
It includes the candidate's offset from the query center and any matching/map/GT
uncertainty. It is not a measured error of an independently recovered image
center. Existing provisional GPS ground truth and cross-date registration
uncertainty must remain explicit in that future evaluation.

No dataset, previous benchmark or old run was modified. All new code and output
are under `experiments/hcmut_feature 4/`. No commit or push was performed.

## Verify/replay without extraction

```powershell
& '.\experiments\hcmut_feature 4\scripts\run_m2.ps1' verify --database 'experiments/hcmut_feature 4/outputs/m2_reference_db/run_0bdfeb70d2' --pilot 'experiments/hcmut_feature 4/outputs/m2_queries/run_99b82bc2cd'
& '.\experiments\hcmut_feature 4\scripts\run_m2.ps1' test --database 'experiments/hcmut_feature 4/outputs/m2_reference_db/run_0bdfeb70d2' --pilot 'experiments/hcmut_feature 4/outputs/m2_queries/run_99b82bc2cd'
```
