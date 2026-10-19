# Reference-to-query pixel localization

Status: **matched**.
Reference candidates: 41; query candidates: 3.

Reference database was built from RGB in this run; no historical cache.
Query mode: generated RGB crop; rectangle: [321, 398, 233, 299].
Parameters: tau=60, R=60, lambda_g=1.0, lambda_a=0.5.

Candidate match: {'query_id': 5, 'reference_id': 26, 'distance': 13.256080785655817, 'query_px_lower_left': [113.23591595207404, 122.24249309047934], 'query_px_upper_left': [113.23591595207404, 176.75750690952066], 'reference_px_lower_left': [247.73983911611774, 469.0366214384724], 'reference_px_upper_left': [247.73983911611774, 625.9633785615276]}.
Image-centre extension: {'reference_px_lower_left': [251.00392316404373, 496.294128347993], 'reference_px_upper_left': [251.00392316404373, 598.705871652007], 'footprint_ref_lower_left_xywh': [134.5039231640437, 346.7941283479931, 233, 299], 'assumptions': {'same_scale': True, 'relative_rotation_degrees': 0}, 'formula': 'reference_candidate + query_image_center - query_candidate', 'part_of_algorithm_1': False}.

Image-centre error: 193.398107454 px.

Outputs: prediction.json, evaluation/result.json, figures/localization.png,
reference/phase_05_candidates, reference/phase_06_descriptor, query/metrics.

- Reference coordinates are pixels; there is no georeference or GPS position.
- The numerical no-EDT nearest-hull candidate backend is not certified complete.
- A minimum distance is retrieval evidence, not a calibrated match-correctness threshold.
- The image-centre extension assumes equal scale and zero relative rotation.
- Same-source crop evaluation does not establish independent flight accuracy.
- Clipped support disks follow the existing disk-intersect-image descriptor policy.
