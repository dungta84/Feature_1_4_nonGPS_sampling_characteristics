# Documentation index

2026-11-10: layout note. Shared Algorithm 1 code is in [core/](../core/README.md); the eight phase folders were removed on 2026-11-09 and their outputs stay under `experiments/algo_1/testing/`. Convex-partition, overlap and boundary-preprocessing experiments are under `experiments/trials/`. Link targets in the documents below were repaired to these locations; links to result folders the owner deleted on 2026-10-09 (`results/convex_partition/.../documentation_audit_2026_10_09`, `step_b_2026_10_09`, `preparation`) are left as written. Dated entries below keep their original wording.

2026-10-23: [HCMUT full-reference M3 completion](<../experiments/hcmut_feature 4/docs/milestone_3_completion.md>)
records the frozen 112-query Feature 4 candidate-position proxy benchmark,
failure diagnosis and validation. See its [reproduction contract](<../experiments/hcmut_feature 4/docs/milestone_3_reproduction.md>).
Corrected query-center localization and DenseUAV comparison remain deferred.

2026-10-19: [Algorithm 1 pixel pipeline](../experiments/algo_1/docs/END_TO_END_PIPELINE.md)
and Phase 01–08 source/paper audit
describe the current experiment. Earlier dated Task02 statuses below are preserved.

Experiment/output policy updated **2026-10-11**: see [experiments](../experiments/README.md) for current locations, fresh runs and regression artifacts. Algorithm 1 is organized in [eight experiment phases](../experiments/algo_1/README.md). Historical paths in dated reports describe their original execution locations. Production implementation/reorganization follows the owner's explicit finalization.

## Task01 - UAV Feature 4 (previous work)

The owner confirmed intentional deletion of the four historical Task01 documents
on 2026-10-09. Do not restore the folder. The references and dated migration
verification record below describe the prior documents and prior state.

- 10-day plan (intentionally deleted by owner; historical reference: `UAV_Feature4_10_Day_Plan.md`)
- 2 October report (intentionally deleted by owner; historical reference: `REPORT_2_OCTOBER.md`)
- 4 October report (intentionally deleted by owner; historical reference: `REPORT_4_OCTOBER.md`)
- 7 October progress report (intentionally deleted by owner; historical reference: `BAO_CAO_TIEN_DO_07_10_2026.md`)

## Task02 - Convex Partition and Algorithm 1 (current work)

- [README](Task01_Convex_and_Algo1/README.md): overview, stack and Step A/B/Algorithm 1 status.
- [DATA_PIPELINE](Task01_Convex_and_Algo1/convex/check_convex/DATA_PIPELINE.md): image-to-polygon provenance, datasets and limitations.
- [TECHNICAL_REPORT](Task01_Convex_and_Algo1/convex/check_convex/TECHNICAL_REPORT.md): CGAL API, complexity, tests and measurements.
- [CLI_DEMO](Task01_Convex_and_Algo1/convex/check_convex/CLI_DEMO.md): tested PowerShell, outputs and supervisor demonstration.
- [IMPLEMENTATION_PLAN](Task01_Convex_and_Algo1/IMPLEMENTATION_PLAN.md): convex partition and Algorithm 1 contracts, roadmap, acceptance and original 8 October commitments.

Consolidated to five documents on **2026-10-09** at the owner's request. Step A guides are now grouped under `Task01_Convex_and_Algo1/convex/check_convex/`; the overview and combined implementation plan remain at the Task02 root.
The English plan and both specifications are now incorporated in
IMPLEMENTATION_PLAN; the initial Step A and later test records are incorporated
in TECHNICAL_REPORT. Step A and [Step B convex partition](Task01_Convex_and_Algo1/convex/partition/README.md)
are implemented; Algorithm 1 remains deferred. Step B adds its report and CLI
under `convex/partition/`. The 8 October migration table below records paths and hashes **at that
earlier migration**, not the current file layout.

Step B uses the same three guide roles: [CLI_DEMO](Task01_Convex_and_Algo1/convex/partition/CLI_DEMO.md),
[DATA_PIPELINE](Task01_Convex_and_Algo1/convex/partition/DATA_PIPELINE.md) and
[TECHNICAL_REPORT](Task01_Convex_and_Algo1/convex/partition/TECHNICAL_REPORT.md).

## Shared documentation

- [Windows environment setup](WINDOWS_SETUP_NGHIA.md)
- [Paper hierarchy and discrepancies](PAPER_NOTES.md)

The owner intentionally deleted `BAN_GIAO_PROTOTYPE.md`; it is excluded from this structure and must not be automatically restored. Historical reports retain its filename as plain text; no link to the deleted file remains.

Current folder name: `docs/Task01_Convex_and_Algo1/`, retained at the owner's request.

## Migration verification - 2026-10-08

All five tracker documents and both specifications passed byte-for-byte SHA-256 checks immediately after moving. Historical comparisons excluding Markdown link targets also passed: only 2 targets in the October 2 report and 27 targets in the October 7 report changed. The 10-day plan, October 4 report and English task plan remain byte-identical. No historical prose, dates, measurements or tables were rewritten. The two handover links were subsequently converted to plain text at the owner's request, preserving their displayed filename and historical meaning.

All five tracker destinations were verified before removing the three empty tracker directories. Current specification headings/navigation reflect the Task01/Task02 hierarchy. Shared documents remain under `docs/`; no unique content was merged away. Protected source, tests, datasets, build configurations and results were not modified. The branch, Git index and pre-existing non-documentation changes were preserved.

| Old path | New path | SHA-256 before migration | SHA-256 after approved edits |
|---|---|---|---|
| `tracker_task/Task01/UAV_Feature4_10_Day_Plan.md` | `docs/Task01_UAV_Feature4/UAV_Feature4_10_Day_Plan.md` | `29f407c91e16c0a2bc8a74e6f91420e83023015b2d333329d6dbf7ae5144acc9` | `29f407c91e16c0a2bc8a74e6f91420e83023015b2d333329d6dbf7ae5144acc9` |
| `tracker_task/Task01/REPORT_2_OCTOBER.md` | `docs/Task01_UAV_Feature4/REPORT_2_OCTOBER.md` | `924329deabd7e724510a82e490b99618b38da787798cc975161726f7e8376065` | `eaa15eb6d6a7104f46c1415e4c9fca05ad62d3abac55f5d474888c5d7a698579` |
| `tracker_task/Task01/REPORT_4_OCTOBER.md` | `docs/Task01_UAV_Feature4/REPORT_4_OCTOBER.md` | `69fcaf33c8edb05f84155bb25929b8ced4f3247e79938707ff731adbe2444753` | `69fcaf33c8edb05f84155bb25929b8ced4f3247e79938707ff731adbe2444753` |
| `tracker_task/Task01/BAO_CAO_TIEN_DO_07_10_2026.md` | `docs/Task01_UAV_Feature4/BAO_CAO_TIEN_DO_07_10_2026.md` | `acef4cd810fdcdeb399016dcd7a17f02951d11a55a8fcceb082b63d4bcef3cb2` | `ead5e711a80e6ac3b5d198479ea1a91b6ce2cf9a45acfe57d4b3ee8369c2fbd7` |
| `tracker_task/Task02/UAV_Feature4_Task_Plan_English_2026-10-08.md` | `docs/Task02_Convex_and_Algo1/UAV_Feature4_Task_Plan_English_2026-10-08.md` | `19bf1122f4cabd97017f69a09401c7b713879feb96e974107314a8106854870b` | `19bf1122f4cabd97017f69a09401c7b713879feb96e974107314a8106854870b` |
| `docs/TASK1_CONVEX_SPEC.md` | `docs/Task02_Convex_and_Algo1/CONVEX_PARTITION_SPEC.md` | `eca88fac583d458de10e3223d125ed754aa76a7fffeb94c23ae4e75155a3e7bc` | `a851321674a1aa198f552d154d1cb0f926975d1b83d4c0dc790edc580520fb6d` |
| `docs/TASK2_ALGORITHM1_SPEC.md` | `docs/Task02_Convex_and_Algo1/ALGORITHM1_SPEC.md` | `1dddd1fc3b693e8a2a1587e4191560b2ea69efa4c29d4c493cc321381bd0470d` | `6d616f71298e298ece11b255e079c64bac2f7335e0b5fa89c5d750f9bc2d0da5` |

## Documentation link check

After converting both historical handover links to plain text, checked 14 Markdown files (all current docs, repository instructions and repository/workspace/LaTeX READMEs): 80 local link targets and their Markdown heading fragments. No missing targets or heading-anchor failures remain. Four external links were outside the local migration check and were not fetched. Working-tree `git diff --check` passed. The staged check reports preserved Markdown hard-break spaces in the historical progress report and English task plan, plus an existing blank line at the progress report's end; these were retained to preserve the documents.
