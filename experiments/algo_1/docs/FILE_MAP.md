# Phase → file → hàm

## Current pixel pipeline — 2026-10-19

Entry point: [run_end_to_end.py](../run_end_to_end.py);
[commands](END_TO_END_PIPELINE.md), [source inventory / paper audit](PIPELINE_CODE_AUDIT.md).
This path builds the reference database from RGB in the same run, then processes
the query independently. The earlier table below is retained as organization history.

| Phase | Current implementation in this route |
|---|---|
| 01 | `run_end_to_end.crop_rectangle`, `image_io.generate_query`; plain RGB inputs |
| 02 | `image_io.segment_rgb`; descriptor fields from `common.paper_example_fields` |
| 03 | `canopy_regions.find_canopy_regions` and original-ID convex hulls |
| 04 | `hull_distance_candidates.nearest_hull_labels`, continuous hull distances; `geometry.validate_vertices` |
| 05 | `union_candidates`, `filter_candidates.cluster_candidates/revalidate`, `run_candidates` |
| 06 | `bins`, `descriptor.compute_integral_descriptor`, `run_integral_descriptor.run_sweep` |
| 07 | `reference_database.write_database/load_database`, `weighted_matching.rank_candidates` |
| 08 | `run_algorithm_1.run_localization`, `localization.localize_match`, `evaluation.evaluate_crop` |

No extra standalone module is required merely to give each logical phase a file.
Numerical ownership/refinement is not a certified complete GVD; no prescribed Gamma,
georeference or independent flight accuracy is established.

## Earlier organization table

Các link production dưới đây trỏ tới nguồn hiện tại; code production chưa được tách thành các phase. File trong cột “Triển khai tiếp” là tên/vị trí dự kiến, chưa phải implementation đã hoàn tất.

| Phase | Production file / hàm hiện tại | Code đã sắp xếp trong experiment | Triển khai tiếp trong `phase_XX/code/` |
|---|---|---|---|
| 01 Input | [image_io.py](../../../python/gvd_uav/image_io.py): `load_rgb`, `generate_query`; [data_types.py](../../../python/gvd_uav/data_types.py): `GeoRaster.pixel_to_world`; [reference_map.py](../../../python/gvd_uav/reference_map.py): `DroneParams.gsd` | [generate_query.py](../phase_01_input/code/generate_query.py) | `prepare_input.py` |
| 02 Segmentation / fields | [image_io.py](../../../python/gvd_uav/image_io.py): `segment_rgb`, `excess_green`, `SegmentationParams`, `SegmentedImage` | [compare_segmentations.py](../phase_02_segmentation/code/compare_segmentations.py), `configs/default.json` | `segmentation.py`, `fields.py` |
| 03 C_k | [canopy_regions.py](../../../python/gvd_uav/canopy_regions.py): `find_canopy_regions`, `region_geometry`; [uav_localization.py](../../../python/gvd_uav/uav_localization.py): `separate_touching`, `masks_to_regions` | [audit_compact_sets.py](../phase_03_compact_sets/code/audit_compact_sets.py), historical audit `runs/` | `compact_sets.py`, `validate_regions.py` |
| 04 GVD | [region_voronoi.py](../../../python/gvd_uav/region_voronoi.py): `generalized_voronoi_of_regions`; [voronoi_wrapper.py](../../../python/gvd_uav/voronoi_wrapper.py): `region_voronoi_vertices`; [native engine](../../../cpp/generalized_voronoi_engine.cpp) | Standalone Algorithm 1 task chưa có; legacy consistency test ở phase 08 | `generalized_voronoi.py`, `validate_ownership.py` |
| 05 Candidates | [uav_localization.py](../../../python/gvd_uav/uav_localization.py): `extract_candidates`, `interface_candidates`, `stability_filter`, `inside_domain` | `docs/CONTRACT.md`, `configs/phase.json` | `interior_candidates.py`, `boundary_candidates.py`, `candidate_validation.py` |
| 06 Descriptor | [uav_localization.py](../../../python/gvd_uav/uav_localization.py): `cell_index`, `sabd`, `normalize`; [data_types.py](../../../python/gvd_uav/data_types.py): `SABDConfig` | `docs/CONTRACT.md`, `configs/phase.json` | `bins.py`, `integral_blocks.py`, `descriptor.py` |
| 07 Matching | [uav_localization.py](../../../python/gvd_uav/uav_localization.py): `build_reference_database`, `match_descriptors`; [reference_map.py](../../../python/gvd_uav/reference_map.py): `ReferenceMap.build/save/load`; [pose.py](../../../python/gvd_uav/pose.py): `build_map_database` | `docs/CONTRACT.md`, `configs/phase.json` | `reference_database.py`, `weighted_matching.py` |
| 08 Position / evaluation | [reference_map.py](../../../python/gvd_uav/reference_map.py): `ReferenceMap.localize/overlay`; [pose.py](../../../python/gvd_uav/pose.py): `match_pose`, `localize_pose`, `localize_unknown_scale` | [evaluate_fixed_heading.py](../phase_08_localization/code/evaluate_fixed_heading.py), `run_pipeline_steps.py`, `run_real_image.py`, `run_crop_rotate_scale.py`, `run_uav_localization.py`, `run_voronoi_consistency.py` | `localization.py`, `evaluation.py`, `run_algorithm_1.py` |

`extract_candidates` hiện còn gọi descriptor/filter legacy; `ReferenceMap.build` ghép nhiều phase. Bảng này thể hiện trách nhiệm logic, không khẳng định các hàm hiện tại đã độc lập theo phase hay đúng Algorithm 1 mới.

Các khác biệt cần xử lý khi triển khai: single-block normalized SABD → raw two-block descriptor; river-interface samples → nearest pairwise ties trên prescribed Γ; image-center pose → matched reference candidate map position. Không tự thay những hành vi này trong lần sắp xếp folder.

Nguồn: [PAPER_NOTES](../../../docs/PAPER_NOTES.md) và [Algorithm 1 roadmap](../../../docs/Task01_Convex_and_Algo1/IMPLEMENTATION_PLAN.md#algorithm-1-decisions-and-validation); manuscript Section 3, physical pp. 8–10.

2026-10-18: [Current reusable phases 01-07, code consolidation and CLI guide](REUSABLE_PIPELINE.md). Earlier tables describe the original organization.
