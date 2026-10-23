# Milestone 1 — Full-reference GVD and Voronoi vertices

## Goal

Construct and audit a **globally coherent, full-reference** Generalized Voronoi Diagram (GVD) candidate set on the 2025 HCMUT orthomosaic R. Output both unfiltered numerical candidates and retained vertices, tied to original R pixel positions and map coordinates. **This milestone does not compute descriptors or run matching.**

## Inputs (read-only)

- `Dataset/BK_Dien_Hong_Merged/BKHCM_Dien_Hong.png` (R, reported 24,708 × 29,878 px).
- Existing raster metadata and prep methods from `Dataset/HCMUT_DenseUAV_Eval_V2/tools/prepare_dataset.py` and `metadata/source_raster.json`.
- Existing candidate/segmentation code under `experiments/ref_query/` and relevant GVD algorithms elsewhere in repo.
- Manuscript definition: `d_i(x) = dist(x, C_i)` for compact regions `C_i`; interior order-three tie has **three distinct nearest sites** with equal minimum distance. Boundary-constrained pairwise sites, if used, are a distinct type.

## Work packages

### 1. Audit and freeze coordinate conventions

- Verify source file existence, hash, dimensions, channels, NoData/holes and geotags; record EPSG source and target.
- Determine what input segmentation and polygon/hull operations the existing pipeline actually performs; whether crowns/buildings are meaningful on mixed HCMUT scenes. Do not silently change the compact-site definition.
- Define canonical R pixel coordinates (pixel-edge and center mapping; y-down) and geometrical math coordinates (if y-up); test round trips to lat/lon and EPSG:32648.
- Create `docs/source_audit.md` plus immutable `configs/m1_reference.json` snapshot.

### 2. Representative pilot

- Pick a small in-bounds tile/ROI by a documented **reference-only**, non-GT selection rule; save polygon/mask, compact sets, distance fields/candidate visualizations.
- Validate at least one simple synthetic three-site geometry with analytically checkable order-three vertex; include nonconvex compact sites and a tile-boundary test.
- Quantify vertex tie residual `max(|d1-d2|, |d2-d3|, |d1-d3|)`, gap `d4-d3`, numerical resolution and zero-/near-degenerate handling.

### 3. Full-R compact sets

- Design a windowed/chunked implementation that does not allocate enormous full-resolution, K-channel distance arrays.
- Handle segmentation objects crossing tile boundaries, assign **global stable site IDs**, and document halo assumptions and merging.
- Export spatial geometry/masks and site metadata sufficient to reproduce candidate extraction.

### 4. Full-R GVD candidates

- Use distance-to-**sets**, not centroid-only point-site Voronoi unless explicitly labeled as a comparison baseline.
- Extract interior order-three and higher-order ties; optionally boundary-constrained pairwise ties **as separate records** if a meaningful boundary is specified and validated.
- Distinguish raw numerical candidate pixels/components, refined/clustered candidates, and rejected objects. Store all rejected reasons. `tau_s` may reduce retained count: do not claim the retained list is all raw vertices.
- Ensure global deduplication and consistency across tile edges. Document that a finite raster search is an **approximation** unless exhaustive validity is established.

### 5. Geographic conversion and QC

- For each retained vertex, save R pixel coords and lat/lon/UTM, using source raster transform plus CRS projection. Record quality flags, nearest site IDs, residual and gap.
- Verify points remap into reference extent; audit a sample against dataset gallery coordinate transforms.
- Generate a **downsampled** R overview and zoomed details showing site outlines, Voronoi boundaries and vertices; never present an arbitrary illustrative image as run output.

## Suggested output contract (all under `hcmut_feature 4/`)

```text
outputs/m1_gvd/<run_id>/
├── input_manifest.json
├── config_snapshot.json
├── sites/compact_sets.*                # structured representation
├── gvd/raw_candidates.csv
├── gvd/retained_vertices.csv
├── gvd/rejected_candidates.csv
├── geo/retained_vertices_utm.csv
├── qa/diagnostics.json
├── qa/tile_seam_audit.csv
├── figures/overview.png
├── figures/roi_details/
└── manifest.json
```

Suggested vertex fields: `vertex_id, type, r_x_px_edge, r_y_px_edge, site_ids, d1, d2, d3, d4, tie_residual, fourth_gap, tile_ids, status, reject_reason, easting_m, northing_m, latitude, longitude, source_hash`. Use stable IDs independent of output iteration order.

## Acceptance criteria

- [ ] Real source metadata/geotransform checked; R and outputs not altered in place.
- [ ] Synthetic analytical geometry and coordinate round-trip tests pass.
- [ ] Pilot output visually and numerically inspected.
- [ ] Full-R processing completes OR an explicit resource/completeness blocker is documented (no partial run mislabeled complete).
- [ ] Global site IDs, halo/seam verification, duplicate policy recorded.
- [ ] Raw and retained candidate counts and rejected reasons reported.
- [ ] Every exported retained vertex has reproducible global R pixel coordinates; georeference failures explicitly flagged.
- [ ] Summary includes runtime, peak RAM, algorithm limitations, and paths to figures.

## Out of scope

Descriptors, `database.npz` matching DB, cropping 393 gallery, query prediction, DenseUAV reruns, Recall@K and geographic accuracy benchmarking.
