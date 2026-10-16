# Task02 - Convex Partition and Algorithm 1

Status audited **2026-10-09**. Task02 has two deliverables: convex processing
is Mr. Huu's immediate priority; Algorithm 1 and UAV experiments follow
Prof. An's latest manuscript. The owner intentionally deleted the historical
UAV Feature 4 documentation; it is not restored here.

| Stage | Actual status |
|---|---|
| Deliverable 1, Step A - convexity detection | Implemented: 106 valid crowns, 0 convex / 106 nonconvex; 20 independent convex controls. Dated Step A audit: 160 passed, 8 warnings, 15.20 s; current full suite including Step B: 306 passed. |
| Deliverable 1, Step B - convex partition | Implemented 2026-10-09: 106/106 accepted, Greene 4,115 pieces; HM comparison 4,417. All 20 convex controls unchanged; full suite 306 passed, 8 existing warnings. |
| Deliverable 2 - Algorithm 1, generalized Voronoi and UAV experiments | Deferred; the legacy normalized SABD prototype is not the new two-block Algorithm 1. |

## Folder organization

Step A guides live in `convex/check_convex/`. Keep the Task02 overview
and combined roadmap here; `convex/partition/` contains the Step B execution
report and supervisor demo.

```text
Task01_Convex_and_Algo1/
├── README.md
├── IMPLEMENTATION_PLAN.md
└── convex/
    ├── check_convex/
    │   ├── CLI_DEMO.md
    │   ├── DATA_PIPELINE.md
    │   └── TECHNICAL_REPORT.md
    └── partition/
        ├── README.md
        ├── DATA_PIPELINE.md
        ├── TECHNICAL_REPORT.md
        └── CLI_DEMO.md
```

## Read these five documents

| File | Main content | When to use |
|---|---|---|
| [README.md](README.md) | Task02 overview, brief stack and stage status | First entry into Task02 |
| [DATA_PIPELINE.md](convex/check_convex/DATA_PIPELINE.md) | Image → segmentation → polygon → CGAL; dataset inventory, provenance and limitations | Understand the data |
| [TECHNICAL_REPORT.md](convex/check_convex/TECHNICAL_REPORT.md) | Native algorithm/API, diagnostics, complexity, tests and measured timings | Research reporting |
| [CLI_DEMO.md](convex/check_convex/CLI_DEMO.md) | Tested PowerShell, input/output, figures, troubleshooting and 3–5 minute demo | Demonstrate to Mr. Huu |
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) | Step B and Algorithm 1 roadmap, contracts, acceptance and dated commitments | Plan the remaining work |

## Brief technology stack

Step B evidence: [overview](convex/partition/README.md),
[data pipeline](convex/partition/DATA_PIPELINE.md),
[technical report](convex/partition/TECHNICAL_REPORT.md) and
[PowerShell/demo guide](convex/partition/CLI_DEMO.md). The five-document
consolidation below records the earlier Step A organization; Step B guides
were added after implementation was authorized.

Python 3.12.13 orchestrates GeoJSON and reports through pybind11. C++17,
MSVC 19.51.36260.0 and CGAL 6.2.1-I-900/EPECK validate/classify polygons.
The editable Release build uses CMake/scikit-build-core; NumPy carries
coordinates, Pillow/Matplotlib render figures, and pytest tests the code.
SciPy/scikit-image/Shapely belong to the historical segmentation/export
pipeline; Shapely is not the convexity classifier.
Live versions versus saved build evidence are in the technical report.
Standalone CMake is absent from the audited plain PowerShell PATH; the
installed extension imports/tests work. See [Windows setup](../WINDOWS_SETUP_NGHIA.md).

## Input and evidence

Results now mirror the two stages:
`experiments/convex_partition/check_convex/` for classification, and
`experiments/convex_partition/partition/` for partition pieces, benchmarks,
before/after figures and preparation evidence. Partition convex controls stay
in the partition stage. See [the output index](../../experiments/convex_partition/README.md).

Classification reads `experiments/algorithm_1/testing/phase_08_localization/results/output_steps/C_k_crowns.geojson` and the
unchanged `examples/rung-ngap-man-can-gio-viviu-14.jpg` for its overlay.
It does not rerun segmentation or compute localization candidates.
The 876×1095 image uses domain `(0,87.6,0,109.5)`, x right/y up, with
**assumed** 0.10 m/px; independent georeferencing is unavailable.
Synthetic controls use a white canvas with no aerial provenance.

Prior audit evidence remains at
[documentation_audit_2026_10_09/](../../results/convex_partition/check_convex/documentation_audit_2026_10_09/).
Original Step A and earlier synthetic demo outputs are preserved separately.
DATA_PIPELINE records the historical 8,205-versus-8,203 vertex gap, unlogged
historical repair possibilities, missing exact segmentation reproduction
and the aerial vertex-demo generator gap. CLI_DEMO records the fixed
image/domain and synthetic metadata limitations.

Read [AGENTS.md](../../AGENTS.md) and [PAPER_NOTES.md](../PAPER_NOTES.md)
before subsequent implementation. Preserve original parent IDs on pieces;
pieces are not new Voronoi sites. Geometry discrepancies require approval
before behavior changes. The primary paper governs Algorithm 1.

## Consolidation record (2026-10-09)

Nine former documents were merged into these five at the owner's request.
Unique provenance, diagnostic details, dated tests/benchmarks, supervisor
commitments, acceptance criteria and unresolved decisions remain.

| Former path inside Task02 | Current home |
|---|---|
| `Feature1_Convexity_Detection/README.md` | README.md; audit coverage in convex/check_convex/TECHNICAL_REPORT.md |
| `Feature1_Convexity_Detection/DATA_PIPELINE.md` | convex/check_convex/DATA_PIPELINE.md |
| `Feature1_Convexity_Detection/CONVEXITY_TECHNICAL_REPORT.md` | convex/check_convex/TECHNICAL_REPORT.md; dataset inventory in convex/check_convex/DATA_PIPELINE.md |
| `CONVEXITY_STEP_A.md` | convex/check_convex/TECHNICAL_REPORT.md, including the 2026-10-08 initial run |
| `Feature1_Convexity_Detection/CLI_DEMO.md`, `CONVEXITY_CLI_DEMO.md` | convex/check_convex/CLI_DEMO.md; older execution evidence in convex/check_convex/TECHNICAL_REPORT.md |
| `CONVEX_PARTITION_SPEC.md`, `ALGORITHM1_SPEC.md`, `UAV_Feature4_Task_Plan_English_2026-10-08.md` | IMPLEMENTATION_PLAN.md |

Task01's four historical documents and intentional handover deletion are
preserved. This consolidation does not rerun tests, rebuild/install, modify
algorithms or datasets, regenerate results, stage changes, commit or push.

Later layout note (2026-10-09): the current folder is `docs/Task01_Convex_and_Algo1/`.
The Task02 labels above describe the previously agreed work hierarchy.
The owner subsequently confirmed deletion of the four historical UAV Feature 4
documents; the dated consolidation record describes their earlier state.
