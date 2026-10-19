# Single-crop pixel localization

Status: **matched**; 3 query candidates × 41 reference entries.

Weights: lambda_g=1.0, lambda_a=0.5; tau=60 px; R=60 px. Raw 128D; no normalization.

- Query ID 3 -> reference ID 115; distance=130.721037241.
- Algorithm 1 candidate (lower-left pixel coordinates): [609.6625658161987, 593.3263477721665].
- Image-centre extension (upper-left pixel coordinates): [576.9619165572011, 573.105529644902].
- Candidate error: 3.584664261 px.
- Image-centre error: 3.584664261 px.

Runner-up means the second globally ranked query-reference pair.
Exact minimum ties are flagged; representative order is query ID, then reference ID.

Total time: 2.750533 s.

See prediction.json, metrics/matching.json, metrics/evaluation.json and figures/localization.png.

- Reference coordinates are pixels; there is no georeference or GPS position.
- The numerical no-EDT nearest-hull candidate backend is not certified complete.
- A minimum distance is retrieval evidence, not a calibrated match-correctness threshold.
- The image-centre extension assumes equal scale and zero relative rotation.
- Same-source crop evaluation does not establish independent flight accuracy.
- Clipped support disks follow the existing disk-intersect-image descriptor policy.
