# Feature 4 Progress Report — 2 October 2026

**Owner:** Trần Tuấn Nghĩa  
**Project:** GNSS-denied forest-canopy UAV localization  
**Branch:** `nghia/feature4-localization`  
**Session status:** Finished for today  
**Target completion:** 11 October 2026

## 1. Completed Work and Current Progress

### Existing project foundation

The repository audit confirmed that `gvd_uav` already provides canopy/river
segmentation, canopy polygon construction, CGAL generalized Voronoi and interface
candidates, SABD descriptors, matching and query-centre estimation. These components
will be reused and extended within the existing package.

The [original 10-day plan](UAV_Feature4_10_Day_Plan.md) was read completely and moved
into `tracker_task/` without changing its contents.

### Work completed today

- Configured and verified the Windows C++ toolchain: MSVC x64 and Windows SDK.
- Configured Python **3.12.13** in the personal `.venv312` environment.
- Configured vcpkg and installed CGAL **6.2.1** with `x64-windows-static-md`.
- Successfully built `gvd_uav` and its CGAL/pybind11 extension; import reports
  CGAL version `6.2.1-I-900`.
- Verified the original **57 tests**.
- Added personal [requirements.txt](../requirements.txt) and
  [Windows setup notes](../docs/WINDOWS_SETUP_NGHIA.md), preserving the owner's
  build configuration and dependency declarations.
- Implemented `image_io.generate_query()` using the existing `load_rgb` utility.
  It crops decoded RGB directly, checks bounds, supports non-square windows,
  saves lossless PNG and writes a JSON ground-truth sidecar.
- Added `examples/generate_query.py` and **22 crop-generator test cases**.
- Verified the full suite: **79 passed in 11.88 seconds**. Six dependency
  deprecation warnings occurred in existing tests; no test failures.
- Created the personal Git branch while preserving existing work.

Crop metadata contains `x0`, `y0`, `width`, `height`, `center_x`, `center_y`.
It is reserved for evaluation and must not be supplied to localization.

### Current status at session end

| Area | Status |
|---|---|
| Architecture review and local environment | Complete |
| RGB crop generation, metadata, CLI and tests | Complete |
| Existing segmentation, geometry and SABD algorithms | Available for reuse |
| Personal fixed-heading localization path | Not implemented yet |
| Candidate-level Top-5 output | Not implemented yet |
| Integrated GT evaluation and result visualization | Pending |
| Full personal translation-only prototype | Not yet verified |

No active environment blocker remains. The temporary-directory `WinError 32` was
addressed by setting `SKBUILD_BUILD_DIR=%CD%\build_skbuild`. At the original session
close, work was uncommitted. A follow-up request authorized final review, a scoped
commit and publication of the personal branch. Local environments, build
directories, tool installations and generated artifacts are excluded by the new
`.gitignore`; historical tracked outputs remain unchanged.

## 2. What to Do Tomorrow — 3 October 2026

**Next task:** Implement and verify the fixed-heading translation-only localization
path and candidate-level Top-5 output using the existing pipeline.

Work in this order:

1. Review the uncommitted files and define the exact APIs to extend and the tests
   that will prove the next changes work. Preserve the owner's configuration.
2. Generate plain RGB queries at several locations, including a non-square crop.
   Inspect the crop/metadata and prepare a GT footprint visualization separately
   from the localization inputs.
3. Run reference and query segmentation independently with explicit Lab/Otsu and
   watershed settings. Inspect canopy/river masks, region counts and candidates
   before judging matching results.
4. Add a strict zero-heading path to the existing pose matcher. Skip both coarse
   heading search and fine refinement; a zero heading prior alone is insufficient.
5. Return the selected `x_q*` and candidate-level Top-5 `x_ref*` with IDs, types,
   coordinates and L2 distances. Specify deterministic ordering and behaviour when
   fewer than five reference candidates exist.
6. Reuse existing query-centre estimation from the matched-point offset. Add tests
   for fixed heading, Top-5 ordering and a known translation; run the full suite.
7. If the matching path passes, connect evaluation and visualization for one crop.
   Read the GT sidecar only after localization, then report centre error and show
   selected points, Top-5, GT footprint and predicted footprint.

Target flow:

```text
Plain RGB crop
→ independent query processing
→ fixed-heading localization
→ selected x_q*
→ candidate-level Top-5 x_ref*
→ predicted query centre
→ GT evaluation
→ visualization
```

### Baseline to use

| Setting | Value |
|---|---|
| Python | 3.12.13 |
| Reference / query | RGB reference map / plain RGB crop |
| GSD | 0.10 m/px |
| Query segmentation | Independent; local query frame |
| Canopy segmentation | Lab/Otsu + watershed crowns |
| River segmentation | Existing `segment_rgb` river detection |
| Candidates | Generalized Voronoi + canopy-river interface |
| SABD radius | 6 m |
| Nr / Ntheta / dimension | 4 / 16 / 64 |
| Normalization / distance | L1 / L2 |
| Heading | Fixed 0 degrees |
| Scale | Known; no scale search |
| Reference matches returned | Top-5, candidate-level |

Use `veg_threshold=None` separately on both images; do not copy the reference
segmentation or its calibrated Otsu threshold into query processing. Radius 6 m
follows the existing real-image experiments. The Can Gio GSD of 0.10 m/px is an
assumed experimental scale, not measured georeferencing.

Confirm the proposed matching policy before implementation: keep all filtered
reference candidates and top 10 ranked query candidates, select the query candidate
participating in the best pairwise match, and return its five nearest reference
candidates.

Coordinate checks: sidecar centres use upper-left pixel-edge coordinates. For
reference height H and GSD g, GT world centre is `(center_x*g, (H-center_y)*g)`.
Existing `LocalizationResult.position_px` uses pixel-centre indices; add 0.5 per
axis before comparing to the sidecar centre. At heading zero, reuse
`predicted_centre = x_ref* + (query_centre_local - x_q*)`.

Tomorrow's minimum completion evidence: fixed heading remains exactly zero,
candidate-level Top-5 and selected query point are returned, centre-offset tests
pass, and the full suite has no regressions. Record one crop's output and any
segmentation failures. Do not claim end-to-end accuracy until evaluated against GT.
The one-crop evaluation/visualization is the next target if integration is ready;
10–20 crop evaluation and robustness follow after that.

Restart commands from the Feature directory:

```powershell
.\.venv312\Scripts\python.exe -c "import gvd_uav; print(gvd_uav.CGAL_VERSION)"
.\.venv312\Scripts\python.exe -B -m pytest -v -p no:cacheprovider
git branch --show-current
git status --short
```

No localization implementation is performed as part of this report update.
The follow-up publication request covers today's reviewed source/documentation
and `.gitignore`, not tomorrow's implementation.

## 3. Short Report for My Boss

**Feature 4 — Daily Progress, 2 October 2026**  
**Owner:** Trần Tuấn Nghĩa

Today I completed the repository review and verified the Windows development
environment. The existing canopy/SABD implementation and CGAL extension now build
and import successfully. I also implemented a plain RGB query-crop generator with
bounds checking, non-square crop support, lossless PNG output and ground-truth JSON
metadata. The full test suite passes: **79 tests**, including 22 new crop-generator
cases. Personal setup documentation and a separate working branch are in place;
the repository owner's build configuration remains unchanged.

The environment and crop-generation stages are complete. The personal
translation-only localization prototype still needs strict zero-heading matching,
candidate-level Top-5 output, GT evaluation and visualization. Tomorrow I will
verify independent segmentation and extend the existing matching path, with tests
for the selected query point, Top-5 results and query-centre estimation. There are
no active environment blockers. Target completion remains **11 October 2026**.
