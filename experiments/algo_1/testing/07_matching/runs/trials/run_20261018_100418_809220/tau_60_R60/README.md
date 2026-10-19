# Phase 07: tau_s=60 px, R=60 px

Same-source synthetic query crop.

41 cached reference descriptors; exactly 3 independently computed crop descriptors.
No normalization, ranking, localization or georeference. Full support disks fit the crop.

Source configuration, hashes, candidate types/IDs and ordering: database/metadata.json.
Crop and both coordinate conventions: query_crop_001/crop_metadata.json.
Measured block sums/norms and comparisons: reports/descriptor_validation.csv.
Summary and timing: reports/experiment_summary.json.

Run: `.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_07_matching.code.run_single_crop`
