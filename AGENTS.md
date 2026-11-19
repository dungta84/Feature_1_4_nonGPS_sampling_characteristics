# Repository instructions

Rewritten 2026-11-10 to describe the current layout. Earlier dated sections (2026-10-09 to 2026-11-09) are in Git history.

## Commit workflow

- Every completed prompt or feature change ends with a Git commit of all task-related changes, after applicable validation. Do this without asking. If nothing changed, say so; never create an empty commit.
- Use the owner's Git author and committer identity from Git configuration. Never use an assistant identity or add AI co-author trailers.
- Review the staged diff first. Stage only intended source and docs. Preserve unrelated edits, secrets, local settings, environments and ignored outputs. Do not stage new `experiments/regression/runs/` directories.
- Under `experiments/`, commit only source code: code, tests, configuration JSON and hand-written docs (owner rule, 2026-11-19). Runs, figures, tables, arrays, logs and generated reports stay on the local disk; `.gitignore` blocks them. Untrack with `git rm --cached` only, so local files are never deleted.
- Report the actual commit hash and author. Push, change branch, or remove files and environments only when explicitly authorized.

## Scope and approvals

- Do not change geometry algorithms (C++ engine, Voronoi, Algorithm 1 behavior) or reconcile paper discrepancies without explicit approval. Relocation repairs to scripts, configs, tests and links are authorized.
- Develop and compare changes inside `experiments/` first. Change production (`cpp/`, `python/gvd_uav/`) only after the owner finalizes the approach.
- Do not modify input datasets or overwrite historical results. Preserve historical prose and dates in reports; only link-target repairs may change them.
- Intentional deletions, do not restore: `docs/Task01_UAV_Feature4/`, `docs/BAN_GIAO_PROTOTYPE.md`, the eight Algorithm 1 phase folders, `phases.json`, `run_phase.py`, `CONTRACT.md`.
- Convex work (Task02, documented in `docs/Task01_Convex_and_Algo1/`; folder name kept at the owner's request): Step A convexity detection and Step B partition are implemented. Greene is the primary O(n log n) geometric-operation backend; Hertel-Mehlhorn is a comparison without a full-call O(n log n) claim. Priority recorded 2026-10-08: convex deliverables first, then Algorithm 1 integration and UAV experiments.

## Sources and invariants

- Primary manuscript: `../Feature4_leaf_tree_non_GPS-2026100615h.pdf`. `../main.pdf` is supporting numerical evidence. Read `docs/PAPER_NOTES.md` before interpreting older comments or results.
- Preserve original region IDs on convex pieces. Pieces are not independent Voronoi sites. Keep input sites `C_k`, Voronoi cells `V_k` and descriptor bins `A_i` distinct.
- The manuscript uses a two-block 128D descriptor with weighted Euclidean matching (`core/`). The single-block normalized SABD prototype in `python/gvd_uav/` is legacy, not Algorithm 1 compliance.
- Approved flow (2026-10-16): Lab/Otsu crowns -> 106 convex hulls without EDT -> 171 candidates -> CC medoids tau_s=80 px -> 21 centers -> raw W_geom/W_app, 128D, R=80 px. Matching is outside this approved flow. See `experiments/algo_1/testing/APPROVED_FLOW.json`.
- Report units, tolerances, failures and limitations. Same-image crops do not establish flight accuracy.
- Rung Sac default (owner rule, 2026-11-12; database changed 2026-11-16): every Rung Sac test uses tau_s = 20 px, R = 80 px, lambda_g = 1, lambda_a = 0.5 and the valid-pixel Otsu reference database `experiments/rung_sac/runs/database/tau_s_20px_R_80px_valid_otsu/run` (275 vertices; rebuild with `build_database --valid-otsu`), unless the owner asks for different values. The earlier whole-image Otsu database (`experiments/algo_1/testing/06_descriptor/runs/trials/rung_sac/tau_s_20px_R_80px/run`) and the reports built on it (`experiments/rung_sac/old_otsu/`, runs in `experiments/rung_sac/runs/old_otsu/`) are history only.
- Rung Sac terms (owner rule, 2026-11-15): "query images" (ảnh query) are the 48 DJI images to localize; "image R" (ảnh R) is the large reference orthomosaic; "crop images" (ảnh crop) are the query-sized windows cut from image R around its Voronoi vertices. Use these names in reports and replies.

## Layout

- `cpp/`: C++17 CGAL engine and pybind11 bindings. `python/gvd_uav/`: production Python package. `tests/`: its regression suite.
- `core/`: shared Algorithm 1 code (see `core/README.md`); tests in `core/tests/`.
- `experiments/algo_1/`: `code/`, `configs/`, `tests/`, `docs/`, `tex-examples/`, `river_tree_research/`, `testing/`.
- `experiments/rung_sac/`, `experiments/rungvivu/`, `experiments/ref_query/`, `experiments/hcmut_feature 4/`: dataset projects. Run modules as `-m experiments.rung_sac.<module>`; run HCMUT through its `scripts/*.ps1`.
- `experiments/trials/`: `convex_partition/` (`check_convex/`, `partition/`), `overlap_resolution/`, `polygon_boundary_preprocessing/`.
- `docs/README.md` is the documentation index. See also `experiments/README.md`.

## Outputs

- All new experiment scripts, configs, figures, metrics and logs go under `experiments/`, in a fresh per-run subdirectory. Never overwrite an earlier run.
- Dataset outputs go inside that dataset's own project folder (owner rule, 2026-11-12). Rung Sac runs go under `experiments/rung_sac/runs/`, never under `experiments/algo_1/`.
- Every exported figure and table uses English for titles, axis labels, legends, column headers and notes (owner rule, 2026-11-13). Chat replies to the owner stay in Vietnamese. Earlier outputs keep their Vietnamese labels unless the owner asks for a re-export.
- Runs made before 2026-11-12 stay where they are under `experiments/algo_1/testing/` (Git-ignored; the Rung Sac bundles once tracked there were untracked on 2026-11-19 and remain on disk). Do not move them or add new runs there.
- HCMUT frozen manifests keep old source names, resolved through `experiments/hcmut_feature 4/configs/algo_1_relocation.json`. Update that file when changing a module HCMUT uses.

## Environment and tests

- Use `.venv312/Scripts/python.exe` from the repository root. The Python 3.14 `.venv` is not the verified environment.
- Follow `docs/WINDOWS_SETUP_NGHIA.md` for the MSVC/vcpkg build. Reinstall the editable package after moving the checkout or changing native sources. Do not patch `sys.path`, set `PYTHONPATH`, redirect `TEMP`/`TMP`, reuse `build_skbuild`, or set `SKBUILD_BUILD_DIR`.
- Run tests with `.venv312/Scripts/python.exe -B experiments/run_tests.py [paths]`. It writes logs and temp files to a fresh `experiments/regression/runs/` directory. Without paths it runs only `tests/`.
- Other suites: `core/tests`, `experiments/algo_1/tests`, `experiments/algo_1/river_tree_research/tests`, `experiments/rung_sac/tests`, `experiments/rungvivu/tests`, `experiments/ref_query/tests`, `experiments/trials/overlap_resolution`.
- HCMUT tests need the isolation set up by `experiments/hcmut_feature 4/scripts/run.ps1`. The RDP and ConvexHull trials are separate editable packages, installed with their `build_windows.cmd`; run each one's `tests/` on its own.
- Add meaningful tests when an implementation change is authorized.
