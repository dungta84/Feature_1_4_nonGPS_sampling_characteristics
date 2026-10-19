# Independent crop candidate experiment ? 2026-10-18

Run from the repository root:

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.run_pipeline --image examples/rung-ngap-man-can-gio-viviu-14.jpg --crop 458 421 233 299 --tau-s 60 --radii 60
```

Input: the lossless 233x299 Phase 07 crop from run_20261018_100519_969464.
Inference uses crop RGB only. Lab/Otsu watershed parameters and assumed GSD
0.1 m/px come from the existing full-image lab_hull_edt config. No EDT stage is
executed: independently create regions, convex hulls, call the original numerical
nearest-hull search at 2,1,0.5 px, apply the full-image union/dedup rule and the
original strict-distance connected-component/original-medoid filter at tau=60.
Original crop region IDs are preserved; candidate IDs belong to the crop run.
Otsu is estimated on the crop, as required by the same algorithm.

Fresh output: testing/phase_07_matching/runs/trials/<timestamp>_independent_crop_tau60/.
Outputs include RGB, original/separated labels, original and hull GeoJSON,
multigrid ownership arrays, solver attempts, raw candidates, cluster membership,
CSV coordinates in crop and reference frames, segmentation/hull/vertex figures,
reference proximity diagnostics, summary, command and completion manifest.
Reference coordinates are read only after inference and used for evaluation.
No descriptor, matching or localization is performed. R60 full-disk eligibility
is recorded separately; boundary-near vertices are not discarded.

Initial result: 7 hulls, 4 validated raw vertices, 3 medoids. The raw candidate
near reference 96 differs by 0.6699 px but is removed: its two-member component
selects another original medoid. Other reference positions 105 and 115 have
nearest crop vertices 4.4153 and 3.5847 px away. This demonstrates detection on
this crop, not unchanged retained points or reliability across arbitrary crops.
The numerical backend is not a certified complete GVD.

Relocation fixes only: imports in run_lab_hull_edt.py, run_lab_hull_no_edt.py and
filter_candidates.py now point to experiments.trials.overlap_resolution;
geometry and filtering algorithms are unchanged.

Owner-requested output relocation (2026-10-18): existing run moved into Phase 07 matching trials with every file hash preserved. Future runs default to the same output parent. Reusable source stays in Phase 05.

2026-10-18 consolidation: the old standalone crop runner is retained as source text in docs/source_history_20261018; use the pipeline command above. New run layout is documented in ../../docs/REUSABLE_PIPELINE.md. Earlier measured results above remain the original experiment.
