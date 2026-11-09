# core

Shared Algorithm 1 localization code, moved out of `experiments/algo_1/` on 2026-11-09.
Import as `core.<module>` from the repository root, e.g. `from core.matching import rank_candidates`.

| Module | Role |
|---|---|
| `common` | Paths, JSON/hash helpers, descriptor config |
| `generate_query` | Crop a query from a reference image |
| `geometry`, `hull_distance`, `filter`, `spatial_nms`, `run_candidates` | GVD candidates and CC-medoid clustering (tau_s) |
| `bins`, `descriptor`, `run_descriptor` | 4 x 16 radial-angular partition and 128D S = W_geom + W_app |
| `database`, `matching` | Reference descriptor database and weighted Euclidean argmin |
| `localization`, `evaluation`, `visualization`, `run_localization` | Pixel prediction, crop-error evaluation, figures |
| `run_pipeline`, `run_end_to_end` | Reference build sweep and full reference-to-query run |

Admission rule: a module belongs here only if at least two projects import it
(`experiments/algo_1`, `experiments/ref_query`, `rung_sac`, `hcmut_feature 4`) and it has tests.
Tests are in `core/tests/` and in the phase `tests/` folders of `experiments/algo_1/`.

Dependencies: `gvd_uav` (production) and `experiments.trials.overlap_resolution`
(`load_geometries`, `family_report`, used by `filter` and `run_candidates`).
Run outputs still go to `experiments/algo_1/testing/<phase>/runs/`.
