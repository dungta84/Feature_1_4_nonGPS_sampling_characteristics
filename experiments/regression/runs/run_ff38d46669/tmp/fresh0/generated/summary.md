# Reference-to-query pixel localization

Status: **matched**.
Reference candidates: 5; query candidates: 3.

Reference database was built from RGB in this run; no historical cache.
Query mode: generated RGB crop; rectangle: [20, 20, 233, 299].
Parameters: tau=60, R=60, lambda_g=1.0, lambda_a=0.5.

Candidate match: {'query_id': 2, 'reference_id': 4, 'distance': 39.278733190862, 'query_px_lower_left': [113.83565829780811, 141.7055799147395], 'query_px_upper_left': [113.83565829780811, 157.2944200852605], 'reference_px_lower_left': [135.207236594421, 161.31688538698236], 'reference_px_upper_left': [135.207236594421, 177.68311461301764]}.
Image-centre extension: {'reference_px_lower_left': [137.87157829661288, 169.11130547224283], 'reference_px_upper_left': [137.87157829661288, 169.88869452775717], 'footprint_ref_lower_left_xywh': [21.371578296612896, 19.61130547224286, 233, 299], 'assumptions': {'same_scale': True, 'relative_rotation_degrees': 0}, 'formula': 'reference_candidate + query_image_center - query_candidate', 'part_of_algorithm_1': False}.

Image-centre error: 1.425591267 px.

Outputs: prediction.json, evaluation/result.json, figures/localization.png,
reference/phase_05_candidates, reference/phase_06_descriptor, query/metrics.

- Reference coordinates are pixels; there is no georeference or GPS position.
- The numerical no-EDT nearest-hull candidate backend is not certified complete.
- A minimum distance is retrieval evidence, not a calibrated match-correctness threshold.
- The image-centre extension assumes equal scale and zero relative rotation.
- Same-source crop evaluation does not establish independent flight accuracy.
- Clipped support disks follow the existing disk-intersect-image descriptor policy.
