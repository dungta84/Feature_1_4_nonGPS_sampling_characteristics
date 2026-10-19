# Reference-to-query pixel localization

Status: **no_reference_candidates**.
Reference candidates: 0; query candidates: None.

Reference database was built from RGB in this run; no historical cache.
Query mode: generated RGB crop; rectangle: [35, 40, 60, 80].
Parameters: tau=60, R=60, lambda_g=1.0, lambda_a=0.5.

Outputs: prediction.json, evaluation/result.json, figures/localization.png,
reference/phase_05_candidates, reference/phase_06_descriptor, query/metrics.

- Reference coordinates are pixels; there is no georeference or GPS position.
- The numerical no-EDT nearest-hull candidate backend is not certified complete.
- A minimum distance is retrieval evidence, not a calibrated match-correctness threshold.
- The image-centre extension assumes equal scale and zero relative rotation.
- Same-source crop evaluation does not establish independent flight accuracy.
- Clipped support disks follow the existing disk-intersect-image descriptor policy.
