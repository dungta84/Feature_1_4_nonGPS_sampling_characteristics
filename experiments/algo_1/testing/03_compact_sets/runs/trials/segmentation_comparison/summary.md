# Four segmentation methods: report figures

Rendered directly from the two requested saved runs; no algorithms rerun and no historical output modified.
The plotted regions are compact sets AFTER touching-instance separation, not raw instance labels. Missing-label counts refer to BEFORE separation; separation loss is reported separately. No GVD is displayed.

| Method | K | Canopy % | Missing labels px | Separation loss px | Retained mask coverage % |
|---|---:|---:|---:|---:|---:|
| HSV + Components | 24 | 58.62 | 0 | 0 | 100.0000 |
| HSV + Crowns | 99 | 58.62 | 202 | 6137 | 98.8726 |
| Lab/Otsu + Components | 39 | 52.83 | 0 | 0 | 100.0000 |
| Lab/Otsu + Crowns | 106 | 52.83 | 1158 | 6729 | 98.4437 |

Same source image SHA-256 across both runs; GSD assumed 0.10 m/pixel, no measured ground truth. IDs are local to each method. No semantic segmentation accuracy ranking is supported.

[Four-panel comparison](figures/four_segmentations_comparison.png) | [Overview with input and measurements](figures/segmentation_overview.png) | [Input](figures/input.jpg)
