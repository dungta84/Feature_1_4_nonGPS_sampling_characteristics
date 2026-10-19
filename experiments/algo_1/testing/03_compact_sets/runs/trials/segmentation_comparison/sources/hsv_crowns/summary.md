# HSV + crowns: Phase 01-03 experiment

Command: `C:\TuanNghia\Work\IVS\Task04_UAVSeg\Task01_Convex_and_Algo1\Feature_1_4_nonGPS_sampling_characteristics\.venv312\Scripts\python.exe -B experiments/algorithm_1/phase_03_compact_sets/code/run_hsv_crowns.py`

Input: 876 x 1095 RGB; no resizing. GSD 0.10 m/pixel is an assumption, not measured ground truth.
Original byte-identical JPEG and decoded RGB PNG are in figures/input.jpg and figures/input_rgb.png, beside result figures.

Phase 01 PASS; Phase 02 FAIL; Phase 03 PASS; Phase 04 input ready: False.
Labels=99, exported K=99; canopy pixels=562288; unlabelled canopy pixels=202.
Phi range=[1.4391544474391852e-25, 0.9999988568804911]; g range=[0.0, 1.0]; separation removed 6137 pixels / 61.3700 assumed m2.
Polygon area=5558.9900 m2; min gap=0.07071067811864822 m; holes=0; multi-component regions=1; discarded IDs=[].
Failed segmentation checks: ['canopy_equals_positive_labels']; failed compact checks: [].

HSV=rgb2hsv(Gaussian(RGB,sigma=(1,1,0)px)). With sigmoid(z)=1/(1+exp(-z)), Phi=sigmoid((S-0.30)/0.03)*sigmoid((Hdeg-55)/4)*sigmoid((170-Hdeg)/4). Initial canopy=Phi>0.5; no Lab/Otsu threshold is used.
g=clip(Gaussian(chromatic ExG,sigma=1px),0,1.5)/1.5. Cleaning, watershed and compact-set conversion use unchanged production defaults; all parameters are in segmentation_metrics.json. Audits are reused from validate_phase_01_03.py.
The new manuscript's Algorithm 1 line-1 assumptions are the authority; these field choices differ from its Section 4.2 numerical example. No GVD/candidates/descriptors/matching/localization computed. No semantic ground truth or measured georeference available.
Warnings: ['Setting the shape on a NumPy array has been deprecated in NumPy 2.5.\nAs an alternative, you can create a new view using np.reshape (with copy=False if needed).']

[Comparison](figures/hsv_crowns_comparison.png) | [Original input](figures/input.jpg) | [Segmentation](figures/hsv_crowns.png) | [Compact sets](figures/compact_sets_hsv_crowns.png)

Regression: 32 passed, 2 xfailed (Lab/Hsv canopy coverage), 0 unexpected failures. Evidence: experiments/regression/runs/run_562cfcf10c/.
