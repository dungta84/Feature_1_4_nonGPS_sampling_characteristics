# Single-crop pixel localization

Status: **matched**; 12 query candidates × 71 reference entries.

Weights: lambda_g=1.0, lambda_a=0.5; tau=60 px; R=60 px. Raw 128D; no normalization.

- Query ID 9 -> reference ID 174; distance=9.884887659.
- Algorithm 1 candidate (lower-left pixel coordinates): [872.8934371205737, 647.9449330141259].
- Image-centre extension (upper-left pixel coordinates): [999.7656372201257, 561.6221401566058].
- Candidate error: 0.444639150 px.
- Image-centre error: 0.444639150 px.

Runner-up means the second globally ranked query-reference pair.
Exact minimum ties are flagged; representative order is query ID, then reference ID.

Total time: 9.127333 s.

See prediction.json, metrics/matching.json, metrics/evaluation.json and figures/localization.png.

- Reference coordinates are pixels; there is no georeference or GPS position.
- The numerical no-EDT nearest-hull candidate backend is not certified complete.
- A minimum distance is retrieval evidence, not a calibrated match-correctness threshold.
- The image-centre extension assumes equal scale and zero relative rotation.
- Same-source crop evaluation does not establish independent flight accuracy.
- Clipped support disks follow the existing disk-intersect-image descriptor policy.
