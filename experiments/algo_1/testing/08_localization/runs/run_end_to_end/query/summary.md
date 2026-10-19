# Single-crop pixel localization

Status: **matched**; 3 query candidates × 41 reference entries.

Weights: lambda_g=1.0, lambda_a=0.5; tau=60 px; R=60 px. Raw 128D; no normalization.

- Query ID 5 -> reference ID 26; distance=13.256080786.
- Algorithm 1 candidate (lower-left pixel coordinates): [247.73983911611774, 469.0366214384724].
- Image-centre extension (upper-left pixel coordinates): [251.00392316404373, 598.705871652007].
- Candidate error: 193.398107454 px.
- Image-centre error: 193.398107454 px.

Runner-up means the second globally ranked query-reference pair.
Exact minimum ties are flagged; representative order is query ID, then reference ID.

Total time: 3.260977 s.

See prediction.json, metrics/matching.json, metrics/evaluation.json and figures/localization.png.

- Reference coordinates are pixels; there is no georeference or GPS position.
- The numerical no-EDT nearest-hull candidate backend is not certified complete.
- A minimum distance is retrieval evidence, not a calibrated match-correctness threshold.
- The image-centre extension assumes equal scale and zero relative rotation.
- Same-source crop evaluation does not establish independent flight accuracy.
- Clipped support disks follow the existing disk-intersect-image descriptor policy.
