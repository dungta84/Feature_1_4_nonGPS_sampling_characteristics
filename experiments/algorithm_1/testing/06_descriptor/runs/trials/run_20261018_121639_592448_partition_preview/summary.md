# Phase 06 partition preview

Command: `'C:\TuanNghia\Work\IVS\Task04_UAVSeg\Task01_Convex_and_Algo1\Feature_1_4_nonGPS_sampling_characteristics\.venv312\Scripts\python.exe' -B 'C:\TuanNghia\Work\IVS\Task04_UAVSeg\Task01_Convex_and_Algo1\Feature_1_4_nonGPS_sampling_characteristics\experiments\algorithm_1\phase_06_descriptor\code\run_partition_preview.py' --source-run experiments/algorithm_1/testing/phase_07_matching/runs/trials/run_20261018_121301_743442_parameter_sweep/phase_05_candidates --tau-s 100 --radius-px 20 --count 1`

Source: `C:\TuanNghia\Work\IVS\Task04_UAVSeg\Task01_Convex_and_Algo1\Feature_1_4_nonGPS_sampling_characteristics\experiments\algorithm_1\testing\phase_07_matching\runs\trials\run_20261018_121301_743442_parameter_sweep\phase_05_candidates`; tau_s=100 px; 14 retained candidates.
Generated: 1 candidates; outer radius 20 px.

![Partition overview](figure_partition_overview.png)

Lower-left image corner (0,0); pixel centers (col+.5,H-row-.5); +y up; CCW from +x
Half-open radii [0.0, 5.0, 10.0, 15.0, 20.0] px and 16 angular sectors; r>=20 -> -1; center theta=0; no snapping tolerance

| Candidate ID | Center (px) | Cells / nonempty | Inside pixels | Clipped | Validation |
|---|---|---|---|---|---|
| 3 | [36.60002736219691, 1042.4841457125026] | 64 / 64 | 1252 | False | PASS |

Each candidate folder: overlay.png, labels.npy (signed cell IDs, outside=-1),
labels_cell_plus_one.png (outside=0), cells.json (all 64 cells and independent membership checks).

Validation: zero unassigned/invalid inside, assigned outside, overlapping memberships,
membership errors or label mismatches. All checks cover every RGB pixel center.

Limitations: image-clipped disks; pixel-center sampling, no fractional coverage; fixed heading;
assumed GSD 0.1 m/px used only for input conversion; source RGB is not the exact manuscript image.
No Phi/g integrals, W_geom, W_app, S, matching or flight-accuracy evaluation.
