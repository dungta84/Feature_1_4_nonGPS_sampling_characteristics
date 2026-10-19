# Single-crop pixel localization

Status: **matched**; 3 query candidates × 5 reference entries.

Weights: lambda_g=1.0, lambda_a=0.5; tau=60 px; R=60 px. Raw 128D; no normalization.

- Query ID 2 -> reference ID 4; distance=39.278733191.
- Algorithm 1 candidate (lower-left pixel coordinates): [135.207236594421, 161.31688538698236].
- Image-centre extension (upper-left pixel coordinates): [137.87157829661288, 169.88869452775717].
- Candidate error: 3.961475036 px.
- Image-centre error: 3.961475036 px.

Runner-up means the second globally ranked query-reference pair.
Exact minimum ties are flagged; representative order is query ID, then reference ID.

Total time: 2.039874 s.

See prediction.json, metrics/matching.json, metrics/evaluation.json and figures/localization.png.

- Reference coordinates are pixels; there is no georeference or GPS position.
- The numerical no-EDT nearest-hull candidate backend is not certified complete.
- A minimum distance is retrieval evidence, not a calibrated match-correctness threshold.
- The image-centre extension assumes equal scale and zero relative rotation.
- Same-source crop evaluation does not establish independent flight accuracy.
- Clipped support disks follow the existing disk-intersect-image descriptor policy.
