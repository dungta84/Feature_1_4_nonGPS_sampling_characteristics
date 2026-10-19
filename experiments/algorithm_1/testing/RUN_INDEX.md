# Mục lục kết quả Algorithm 1

[Hướng dẫn testing](README.md)

[Flow đã duyệt](docs/APPROVED_FLOW.md) · [Flow manifest](APPROVED_FLOW.json)

Output chính: tau_s=80 px, R=80 px; W_geom + W_app -> S=128D cho 21 điểm.
Trials là lịch sử/thử nghiệm, không thuộc output chính.

## phase_01_input

| Nhóm / lượt | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| Chưa có output riêng của flow chính | - | - |

## phase_02_segmentation

| Nhóm / lượt | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| Chưa có output riêng của flow chính | - | - |

## phase_03_compact_sets

| Nhóm / lượt | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| [runs/run_20261016_105021_979654_approved_flow](phase_03_compact_sets/runs/run_20261016_105021_979654_approved_flow/) | [metrics/summary.json](phase_03_compact_sets/runs/run_20261016_105021_979654_approved_flow/metrics/summary.json) · [summary.md](phase_03_compact_sets/runs/run_20261016_105021_979654_approved_flow/summary.md) | [figures/input.jpg](phase_03_compact_sets/runs/run_20261016_105021_979654_approved_flow/figures/input.jpg) |

<details>
<summary>Trials / lịch sử (2 bộ)</summary>

| Lượt thử | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| [runs/trials/segmentation_comparison](phase_03_compact_sets/runs/trials/segmentation_comparison/) | [README.md](phase_03_compact_sets/runs/trials/segmentation_comparison/README.md) · [sources/baseline/metrics/audit.json](phase_03_compact_sets/runs/trials/segmentation_comparison/sources/baseline/metrics/audit.json) · [sources/hsv_crowns/metrics/compact_sets_metrics.json](phase_03_compact_sets/runs/trials/segmentation_comparison/sources/hsv_crowns/metrics/compact_sets_metrics.json) · [sources/hsv_crowns/summary.md](phase_03_compact_sets/runs/trials/segmentation_comparison/sources/hsv_crowns/summary.md) | [figures/four_segmentations_comparison.png](phase_03_compact_sets/runs/trials/segmentation_comparison/figures/four_segmentations_comparison.png) · [sources/hsv_crowns/figures/hsv_crowns_comparison.png](phase_03_compact_sets/runs/trials/segmentation_comparison/sources/hsv_crowns/figures/hsv_crowns_comparison.png) · [figures/segmentation_overview.png](phase_03_compact_sets/runs/trials/segmentation_comparison/figures/segmentation_overview.png) |
| [runs/trials/run_20261014_213914_123480](phase_03_compact_sets/runs/trials/run_20261014_213914_123480/) | [compact_sets_metrics.json](phase_03_compact_sets/runs/trials/run_20261014_213914_123480/compact_sets_metrics.json) · [summary.md](phase_03_compact_sets/runs/trials/run_20261014_213914_123480/summary.md) | [compact_sets_comparison.png](phase_03_compact_sets/runs/trials/run_20261014_213914_123480/compact_sets_comparison.png) · [segmentation_comparison.png](phase_03_compact_sets/runs/trials/run_20261014_213914_123480/segmentation_comparison.png) · [components/Phi.png](phase_03_compact_sets/runs/trials/run_20261014_213914_123480/components/Phi.png) |

</details>

## phase_04_gvd

| Nhóm / lượt | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| Chưa có output riêng của flow chính | - | - |

## phase_05_candidates

| Nhóm / lượt | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| [runs/run_20261016_105021_979654_approved_flow](phase_05_candidates/runs/run_20261016_105021_979654_approved_flow/) | [metrics/summary.json](phase_05_candidates/runs/run_20261016_105021_979654_approved_flow/metrics/summary.json) · [summary.md](phase_05_candidates/runs/run_20261016_105021_979654_approved_flow/summary.md) | [figures/cc_medoid_convex_hull_tau_s_80px.png](phase_05_candidates/runs/run_20261016_105021_979654_approved_flow/figures/cc_medoid_convex_hull_tau_s_80px.png) · [figures/raw_candidates_no_edt.png](phase_05_candidates/runs/run_20261016_105021_979654_approved_flow/figures/raw_candidates_no_edt.png) |

<details>
<summary>Trials / lịch sử (6 bộ)</summary>

| Lượt thử | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| [runs/trials/run_20261015_100607_826001_cc_medoid_convex_hull_no_edt](phase_05_candidates/runs/trials/run_20261015_100607_826001_cc_medoid_convex_hull_no_edt/) | [metrics/summary.json](phase_05_candidates/runs/trials/run_20261015_100607_826001_cc_medoid_convex_hull_no_edt/metrics/summary.json) · [summary.md](phase_05_candidates/runs/trials/run_20261015_100607_826001_cc_medoid_convex_hull_no_edt/summary.md) | [figures/cc_medoid_convex_hull_comparison.png](phase_05_candidates/runs/trials/run_20261015_100607_826001_cc_medoid_convex_hull_no_edt/figures/cc_medoid_convex_hull_comparison.png) · [figures/cc_medoid_convex_hull_tau_s_100px.png](phase_05_candidates/runs/trials/run_20261015_100607_826001_cc_medoid_convex_hull_no_edt/figures/cc_medoid_convex_hull_tau_s_100px.png) · [figures/cc_medoid_convex_hull_tau_s_120px.png](phase_05_candidates/runs/trials/run_20261015_100607_826001_cc_medoid_convex_hull_no_edt/figures/cc_medoid_convex_hull_tau_s_120px.png) |
| [runs/trials/run_20261015_094735_784843_hull_distance_no_edt](phase_05_candidates/runs/trials/run_20261015_094735_784843_hull_distance_no_edt/) | [metrics/summary.json](phase_05_candidates/runs/trials/run_20261015_094735_784843_hull_distance_no_edt/metrics/summary.json) · [summary.md](phase_05_candidates/runs/trials/run_20261015_094735_784843_hull_distance_no_edt/summary.md) | [figures/candidates_no_edt.png](phase_05_candidates/runs/trials/run_20261015_094735_784843_hull_distance_no_edt/figures/candidates_no_edt.png) |
| [runs/trials/run_20261015_094019_949714_lab_hull_no_edt](phase_05_candidates/runs/trials/run_20261015_094019_949714_lab_hull_no_edt/) | [metrics/summary.json](phase_05_candidates/runs/trials/run_20261015_094019_949714_lab_hull_no_edt/metrics/summary.json) · [summary.md](phase_05_candidates/runs/trials/run_20261015_094019_949714_lab_hull_no_edt/summary.md) | [figures/hulls_no_edt.png](phase_05_candidates/runs/trials/run_20261015_094019_949714_lab_hull_no_edt/figures/hulls_no_edt.png) |
| [runs/trials/run_20261015_091928_189797_spatial_nms](phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/) | [metrics/summary.json](phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/metrics/summary.json) · [summary.md](phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/summary.md) | [figures/nms_comparison.png](phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/figures/nms_comparison.png) · [figures/cc_medoid_vs_nms_60px.png](phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/figures/cc_medoid_vs_nms_60px.png) · [figures/nms_tau_120px.png](phase_05_candidates/runs/trials/run_20261015_091928_189797_spatial_nms/figures/nms_tau_120px.png) |
| [runs/trials/run_20261014_224719_348455_candidate_clustering](phase_05_candidates/runs/trials/run_20261014_224719_348455_candidate_clustering/) | [metrics/summary.json](phase_05_candidates/runs/trials/run_20261014_224719_348455_candidate_clustering/metrics/summary.json) · [summary.md](phase_05_candidates/runs/trials/run_20261014_224719_348455_candidate_clustering/summary.md) | [figures/candidate_filter_comparison.png](phase_05_candidates/runs/trials/run_20261014_224719_348455_candidate_clustering/figures/candidate_filter_comparison.png) · [figures/personal-images/personal_image.JPG](phase_05_candidates/runs/trials/run_20261014_224719_348455_candidate_clustering/figures/personal-images/personal_image.JPG) · [figures/personal-images/pixel.png](phase_05_candidates/runs/trials/run_20261014_224719_348455_candidate_clustering/figures/personal-images/pixel.png) |
| [runs/trials/run_20261014_222936_729740_lab_hull_edt](phase_05_candidates/runs/trials/run_20261014_222936_729740_lab_hull_edt/) | [metrics/summary.json](phase_05_candidates/runs/trials/run_20261014_222936_729740_lab_hull_edt/metrics/summary.json) · [summary.md](phase_05_candidates/runs/trials/run_20261014_222936_729740_lab_hull_edt/summary.md) | [figures/pipeline_comparison.png](phase_05_candidates/runs/trials/run_20261014_222936_729740_lab_hull_edt/figures/pipeline_comparison.png) · [figures/voronoi_candidates.png](phase_05_candidates/runs/trials/run_20261014_222936_729740_lab_hull_edt/figures/voronoi_candidates.png) |

</details>

## phase_06_descriptor

| Nhóm / lượt | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| [runs/run_20261016_105021_979654_approved_flow](phase_06_descriptor/runs/run_20261016_105021_979654_approved_flow/) | [metrics/summary.json](phase_06_descriptor/runs/run_20261016_105021_979654_approved_flow/metrics/summary.json) · [summary.md](phase_06_descriptor/runs/run_20261016_105021_979654_approved_flow/summary.md) | [figures/overview_R80.png](phase_06_descriptor/runs/run_20261016_105021_979654_approved_flow/figures/overview_R80.png) · [figures/candidate_104.png](phase_06_descriptor/runs/run_20261016_105021_979654_approved_flow/figures/candidate_104.png) · [figures/candidate_107.png](phase_06_descriptor/runs/run_20261016_105021_979654_approved_flow/figures/candidate_107.png) |

<details>
<summary>Trials / lịch sử (8 bộ)</summary>

| Lượt thử | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| [runs/trials/run_20261018_121639_592448_partition_preview](phase_06_descriptor/runs/trials/run_20261018_121639_592448_partition_preview/) | [summary.json](phase_06_descriptor/runs/trials/run_20261018_121639_592448_partition_preview/summary.json) · [summary.md](phase_06_descriptor/runs/trials/run_20261018_121639_592448_partition_preview/summary.md) | [figure_partition_overview.png](phase_06_descriptor/runs/trials/run_20261018_121639_592448_partition_preview/figure_partition_overview.png) · [candidate_3/labels_cell_plus_one.png](phase_06_descriptor/runs/trials/run_20261018_121639_592448_partition_preview/candidate_3/labels_cell_plus_one.png) · [candidate_3/overlay.png](phase_06_descriptor/runs/trials/run_20261018_121639_592448_partition_preview/candidate_3/overlay.png) |
| [runs/trials/run_20261018_100222_334549/tau_60_R60](phase_06_descriptor/runs/trials/run_20261018_100222_334549/tau_60_R60/) | [summary.md](phase_06_descriptor/runs/trials/run_20261018_100222_334549/tau_60_R60/summary.md) | [candidate_visualization.png](phase_06_descriptor/runs/trials/run_20261018_100222_334549/tau_60_R60/candidate_visualization.png) · [descriptor_visualization.png](phase_06_descriptor/runs/trials/run_20261018_100222_334549/tau_60_R60/descriptor_visualization.png) |
| [runs/trials/run_20261018_100213_853199/tau_60_R60](phase_06_descriptor/runs/trials/run_20261018_100213_853199/tau_60_R60/) | [summary.md](phase_06_descriptor/runs/trials/run_20261018_100213_853199/tau_60_R60/summary.md) | [candidate_visualization.png](phase_06_descriptor/runs/trials/run_20261018_100213_853199/tau_60_R60/candidate_visualization.png) · [descriptor_visualization.png](phase_06_descriptor/runs/trials/run_20261018_100213_853199/tau_60_R60/descriptor_visualization.png) |
| [runs/trials/run_20261016_105520_533456_flow_audit](phase_06_descriptor/runs/trials/run_20261016_105520_533456_flow_audit/) | [summary.json](phase_06_descriptor/runs/trials/run_20261016_105520_533456_flow_audit/summary.json) | - |
| [runs/trials/run_20261016_105429_716834_integral_tau80](phase_06_descriptor/runs/trials/run_20261016_105429_716834_integral_tau80/) | [metrics/summary.json](phase_06_descriptor/runs/trials/run_20261016_105429_716834_integral_tau80/metrics/summary.json) · [summary.md](phase_06_descriptor/runs/trials/run_20261016_105429_716834_integral_tau80/summary.md) | [figures/overview_R80.png](phase_06_descriptor/runs/trials/run_20261016_105429_716834_integral_tau80/figures/overview_R80.png) · [figures/candidate_104.png](phase_06_descriptor/runs/trials/run_20261016_105429_716834_integral_tau80/figures/candidate_104.png) · [figures/candidate_107.png](phase_06_descriptor/runs/trials/run_20261016_105429_716834_integral_tau80/figures/candidate_107.png) |
| [runs/trials/run_20261016_105200_209287_flow_audit](phase_06_descriptor/runs/trials/run_20261016_105200_209287_flow_audit/) | [summary.json](phase_06_descriptor/runs/trials/run_20261016_105200_209287_flow_audit/summary.json) | - |
| [runs/trials/run_20261016_102125_241657_integral_tau80](phase_06_descriptor/runs/trials/run_20261016_102125_241657_integral_tau80/) | [metrics/summary.json](phase_06_descriptor/runs/trials/run_20261016_102125_241657_integral_tau80/metrics/summary.json) · [summary.md](phase_06_descriptor/runs/trials/run_20261016_102125_241657_integral_tau80/summary.md) | [figures/overview_R80.png](phase_06_descriptor/runs/trials/run_20261016_102125_241657_integral_tau80/figures/overview_R80.png) · [figures/overview_R120.png](phase_06_descriptor/runs/trials/run_20261016_102125_241657_integral_tau80/figures/overview_R120.png) · [figures/overview_R160.png](phase_06_descriptor/runs/trials/run_20261016_102125_241657_integral_tau80/figures/overview_R160.png) |
| [runs/trials/run_20261016_102034_020258_integral_tau80](phase_06_descriptor/runs/trials/run_20261016_102034_020258_integral_tau80/) | [metrics/summary.json](phase_06_descriptor/runs/trials/run_20261016_102034_020258_integral_tau80/metrics/summary.json) · [summary.md](phase_06_descriptor/runs/trials/run_20261016_102034_020258_integral_tau80/summary.md) | [figures/overview_R80.png](phase_06_descriptor/runs/trials/run_20261016_102034_020258_integral_tau80/figures/overview_R80.png) · [figures/overview_R120.png](phase_06_descriptor/runs/trials/run_20261016_102034_020258_integral_tau80/figures/overview_R120.png) · [figures/overview_R160.png](phase_06_descriptor/runs/trials/run_20261016_102034_020258_integral_tau80/figures/overview_R160.png) |

</details>

## phase_07_matching

| Nhóm / lượt | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| Chưa có output riêng của flow chính | - | - |

<details>
<summary>Trials / lịch sử (9 bộ)</summary>

| Lượt thử | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| [runs/trials/run_20261018_121327_264237/tau_80_R80](phase_07_matching/runs/trials/run_20261018_121327_264237/tau_80_R80/) | [README.md](phase_07_matching/runs/trials/run_20261018_121327_264237/tau_80_R80/README.md) | [query_crop_001/visualizations/reference_crop_comparison.png](phase_07_matching/runs/trials/run_20261018_121327_264237/tau_80_R80/query_crop_001/visualizations/reference_crop_comparison.png) · [query_crop_001/crop.png](phase_07_matching/runs/trials/run_20261018_121327_264237/tau_80_R80/query_crop_001/crop.png) · [query_crop_001/visualizations/crop_with_vertices.png](phase_07_matching/runs/trials/run_20261018_121327_264237/tau_80_R80/query_crop_001/visualizations/crop_with_vertices.png) |
| [runs/trials/run_20261018_121325_448783/tau_60_R60](phase_07_matching/runs/trials/run_20261018_121325_448783/tau_60_R60/) | [README.md](phase_07_matching/runs/trials/run_20261018_121325_448783/tau_60_R60/README.md) | [query_crop_001/visualizations/reference_crop_comparison.png](phase_07_matching/runs/trials/run_20261018_121325_448783/tau_60_R60/query_crop_001/visualizations/reference_crop_comparison.png) · [query_crop_001/crop.png](phase_07_matching/runs/trials/run_20261018_121325_448783/tau_60_R60/query_crop_001/crop.png) · [query_crop_001/visualizations/crop_with_vertices.png](phase_07_matching/runs/trials/run_20261018_121325_448783/tau_60_R60/query_crop_001/visualizations/crop_with_vertices.png) |
| [runs/trials/run_20261018_121308_133203_parameter_sweep](phase_07_matching/runs/trials/run_20261018_121308_133203_parameter_sweep/) | [phase_05_candidates/metrics/summary.json](phase_07_matching/runs/trials/run_20261018_121308_133203_parameter_sweep/phase_05_candidates/metrics/summary.json) · [phase_05_candidates/summary.md](phase_07_matching/runs/trials/run_20261018_121308_133203_parameter_sweep/phase_05_candidates/summary.md) · [phase_06_descriptor/metrics/summary.json](phase_07_matching/runs/trials/run_20261018_121308_133203_parameter_sweep/phase_06_descriptor/metrics/summary.json) · [summary.json](phase_07_matching/runs/trials/run_20261018_121308_133203_parameter_sweep/summary.json) | [phase_01_input/crop.png](phase_07_matching/runs/trials/run_20261018_121308_133203_parameter_sweep/phase_01_input/crop.png) · [phase_05_candidates/figures/candidates_no_edt.png](phase_07_matching/runs/trials/run_20261018_121308_133203_parameter_sweep/phase_05_candidates/figures/candidates_no_edt.png) · [phase_05_candidates/figures/crop_anh_goc_tau60.png](phase_07_matching/runs/trials/run_20261018_121308_133203_parameter_sweep/phase_05_candidates/figures/crop_anh_goc_tau60.png) |
| [runs/trials/run_20261018_121301_743442_parameter_sweep](phase_07_matching/runs/trials/run_20261018_121301_743442_parameter_sweep/) | [phase_05_candidates/metrics/summary.json](phase_07_matching/runs/trials/run_20261018_121301_743442_parameter_sweep/phase_05_candidates/metrics/summary.json) · [phase_05_candidates/summary.md](phase_07_matching/runs/trials/run_20261018_121301_743442_parameter_sweep/phase_05_candidates/summary.md) · [phase_06_descriptor/metrics/summary.json](phase_07_matching/runs/trials/run_20261018_121301_743442_parameter_sweep/phase_06_descriptor/metrics/summary.json) · [summary.json](phase_07_matching/runs/trials/run_20261018_121301_743442_parameter_sweep/summary.json) | [phase_05_candidates/figures/candidates_no_edt.png](phase_07_matching/runs/trials/run_20261018_121301_743442_parameter_sweep/phase_05_candidates/figures/candidates_no_edt.png) · [phase_05_candidates/figures/tau_100.png](phase_07_matching/runs/trials/run_20261018_121301_743442_parameter_sweep/phase_05_candidates/figures/tau_100.png) · [phase_05_candidates/figures/tau_120.png](phase_07_matching/runs/trials/run_20261018_121301_743442_parameter_sweep/phase_05_candidates/figures/tau_120.png) |
| [runs/trials/run_20261018_121019_336143_parameter_sweep](phase_07_matching/runs/trials/run_20261018_121019_336143_parameter_sweep/) | [phase_05_candidates/metrics/summary.json](phase_07_matching/runs/trials/run_20261018_121019_336143_parameter_sweep/phase_05_candidates/metrics/summary.json) · [phase_05_candidates/summary.md](phase_07_matching/runs/trials/run_20261018_121019_336143_parameter_sweep/phase_05_candidates/summary.md) · [phase_06_descriptor/metrics/summary.json](phase_07_matching/runs/trials/run_20261018_121019_336143_parameter_sweep/phase_06_descriptor/metrics/summary.json) · [summary.json](phase_07_matching/runs/trials/run_20261018_121019_336143_parameter_sweep/summary.json) | [phase_05_candidates/figures/candidates_no_edt.png](phase_07_matching/runs/trials/run_20261018_121019_336143_parameter_sweep/phase_05_candidates/figures/candidates_no_edt.png) · [phase_05_candidates/figures/tau_60.png](phase_07_matching/runs/trials/run_20261018_121019_336143_parameter_sweep/phase_05_candidates/figures/tau_60.png) · [phase_05_candidates/figures/tau_80.png](phase_07_matching/runs/trials/run_20261018_121019_336143_parameter_sweep/phase_05_candidates/figures/tau_80.png) |
| [runs/trials/run_20261018_114152_279101_independent_crop_tau60](phase_07_matching/runs/trials/run_20261018_114152_279101_independent_crop_tau60/) | [metrics/summary.json](phase_07_matching/runs/trials/run_20261018_114152_279101_independent_crop_tau60/metrics/summary.json) · [summary.md](phase_07_matching/runs/trials/run_20261018_114152_279101_independent_crop_tau60/summary.md) | [figures/reference_comparison.png](phase_07_matching/runs/trials/run_20261018_114152_279101_independent_crop_tau60/figures/reference_comparison.png) · [figures/crop_anh_goc_tau60.png](phase_07_matching/runs/trials/run_20261018_114152_279101_independent_crop_tau60/figures/crop_anh_goc_tau60.png) · [figures/crop_hulls_vertices.png](phase_07_matching/runs/trials/run_20261018_114152_279101_independent_crop_tau60/figures/crop_hulls_vertices.png) |
| [runs/trials/run_20261018_100519_969464/tau_60_R60](phase_07_matching/runs/trials/run_20261018_100519_969464/tau_60_R60/) | [README.md](phase_07_matching/runs/trials/run_20261018_100519_969464/tau_60_R60/README.md) | [query_crop_001/visualizations/reference_crop_comparison.png](phase_07_matching/runs/trials/run_20261018_100519_969464/tau_60_R60/query_crop_001/visualizations/reference_crop_comparison.png) · [query_crop_001/crop.png](phase_07_matching/runs/trials/run_20261018_100519_969464/tau_60_R60/query_crop_001/crop.png) · [query_crop_001/visualizations/crop_with_vertices.png](phase_07_matching/runs/trials/run_20261018_100519_969464/tau_60_R60/query_crop_001/visualizations/crop_with_vertices.png) |
| [runs/trials/run_20261018_100418_809220/tau_60_R60](phase_07_matching/runs/trials/run_20261018_100418_809220/tau_60_R60/) | [README.md](phase_07_matching/runs/trials/run_20261018_100418_809220/tau_60_R60/README.md) | [query_crop_001/visualizations/reference_crop_comparison.png](phase_07_matching/runs/trials/run_20261018_100418_809220/tau_60_R60/query_crop_001/visualizations/reference_crop_comparison.png) · [query_crop_001/crop.png](phase_07_matching/runs/trials/run_20261018_100418_809220/tau_60_R60/query_crop_001/crop.png) · [query_crop_001/visualizations/crop_with_vertices.png](phase_07_matching/runs/trials/run_20261018_100418_809220/tau_60_R60/query_crop_001/visualizations/crop_with_vertices.png) |
| [runs/trials/run_20261018_100413_421322/tau_60_R60](phase_07_matching/runs/trials/run_20261018_100413_421322/tau_60_R60/) | - | [query_crop_001/crop.png](phase_07_matching/runs/trials/run_20261018_100413_421322/tau_60_R60/query_crop_001/crop.png) |

</details>

## phase_08_localization

| Nhóm / lượt | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| Chưa có output riêng của flow chính | - | - |

<details>
<summary>Trials / lịch sử (13 bộ)</summary>

| Lượt thử | Báo cáo và metrics | Hình ảnh |
|---|---|---|
| [results/trials/output_verification_20261002](phase_08_localization/results/trials/output_verification_20261002/) | - | - |
| [results/trials/output_steps](phase_08_localization/results/trials/output_steps/) | [steps_report.json](phase_08_localization/results/trials/output_steps/steps_report.json) | [figure_steps.png](phase_08_localization/results/trials/output_steps/figure_steps.png) |
| [results/trials/output_real](phase_08_localization/results/trials/output_real/) | [results_real.json](phase_08_localization/results/trials/output_real/results_real.json) | [figure_real_image.png](phase_08_localization/results/trials/output_real/figure_real_image.png) |
| [results/trials/output_crops_hsv_components](phase_08_localization/results/trials/output_crops_hsv_components/) | - | [figure_crop_localization.png](phase_08_localization/results/trials/output_crops_hsv_components/figure_crop_localization.png) · [figure_query_variants.png](phase_08_localization/results/trials/output_crops_hsv_components/figure_query_variants.png) · [query_crop0_rot0_s0.6.png](phase_08_localization/results/trials/output_crops_hsv_components/query_crop0_rot0_s0.6.png) |
| [results/trials/output_crops](phase_08_localization/results/trials/output_crops/) | - | [figure_crop_localization.png](phase_08_localization/results/trials/output_crops/figure_crop_localization.png) · [figure_query_variants.png](phase_08_localization/results/trials/output_crops/figure_query_variants.png) · [query_crop0_rot0_s0.6.png](phase_08_localization/results/trials/output_crops/query_crop0_rot0_s0.6.png) |
| [results/trials/output_consistency](phase_08_localization/results/trials/output_consistency/) | [summary.json](phase_08_localization/results/trials/output_consistency/summary.json) | - |
| [results/trials/output_cli](phase_08_localization/results/trials/output_cli/) | - | [result.png](phase_08_localization/results/trials/output_cli/result.png) |
| [results/trials/output](phase_08_localization/results/trials/output/) | [results.json](phase_08_localization/results/trials/output/results.json) | [figure_pipeline.png](phase_08_localization/results/trials/output/figure_pipeline.png) |
| [results/trials/fixed_heading_single_2026_10_04](phase_08_localization/results/trials/fixed_heading_single_2026_10_04/) | [summary.json](phase_08_localization/results/trials/fixed_heading_single_2026_10_04/summary.json) | [non_square/canopy_mask.png](phase_08_localization/results/trials/fixed_heading_single_2026_10_04/non_square/canopy_mask.png) · [non_square/localization.png](phase_08_localization/results/trials/fixed_heading_single_2026_10_04/non_square/localization.png) · [non_square/river_mask.png](phase_08_localization/results/trials/fixed_heading_single_2026_10_04/non_square/river_mask.png) |
| [results/trials/fixed_heading_2026_10_04_verified](phase_08_localization/results/trials/fixed_heading_2026_10_04_verified/) | [summary.json](phase_08_localization/results/trials/fixed_heading_2026_10_04_verified/summary.json) | [matching_failure/canopy_mask.png](phase_08_localization/results/trials/fixed_heading_2026_10_04_verified/matching_failure/canopy_mask.png) · [matching_failure/localization.png](phase_08_localization/results/trials/fixed_heading_2026_10_04_verified/matching_failure/localization.png) · [matching_failure/river_mask.png](phase_08_localization/results/trials/fixed_heading_2026_10_04_verified/matching_failure/river_mask.png) |
| [results/trials/fixed_heading_2026_10_04/reference](phase_08_localization/results/trials/fixed_heading_2026_10_04/reference/) | - | [canopy_mask.png](phase_08_localization/results/trials/fixed_heading_2026_10_04/reference/canopy_mask.png) · [river_mask.png](phase_08_localization/results/trials/fixed_heading_2026_10_04/reference/river_mask.png) · [segmentation.png](phase_08_localization/results/trials/fixed_heading_2026_10_04/reference/segmentation.png) |
| [results/trials/fixed_heading_2026_10_04/queries](phase_08_localization/results/trials/fixed_heading_2026_10_04/queries/) | - | [matching_failure.png](phase_08_localization/results/trials/fixed_heading_2026_10_04/queries/matching_failure.png) · [non_square.png](phase_08_localization/results/trials/fixed_heading_2026_10_04/queries/non_square.png) · [river_crop.png](phase_08_localization/results/trials/fixed_heading_2026_10_04/queries/river_crop.png) |
| [results/trials/fixed_heading_2026_10_04/map](phase_08_localization/results/trials/fixed_heading_2026_10_04/map/) | - | - |

</details>
