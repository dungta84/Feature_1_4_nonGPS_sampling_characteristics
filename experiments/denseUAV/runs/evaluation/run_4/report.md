# Rung Sac demo 2: DenseUAV vs Feature 4, scored against the camera GPS

14 queries, gallery of 194 north-up tiles of image R (stride 10 m, side 523 px). A tile is correct within 15 m of the GPS. SDM uses DenseUAV's formula.

| Method | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) | R@1 (%) | R@3 (%) | R@5 (%) | R@10 (%) | SDM@1 (%) | SDM@3 (%) | SDM@5 (%) | SDM@10 (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DenseUAV zero-shot (DenseUAV train only) | 3/14 | 6/14 | 10/14 | 33.61 | 21.53 | 75.59 | 91.93 | 28.6 | 57.1 | 71.4 | 78.6 | 37.4 | 39.2 | 36.8 | 34.2 |
| DenseUAV fine-tuned on demo 1 | 4/14 | 8/14 | 13/14 | 22.20 | 16.23 | 33.11 | 86.68 | 42.9 | 92.9 | 92.9 | 92.9 | 46.3 | 49.5 | 49.3 | 47.2 |
| DenseUAV trained on demo 1 only (ImageNet start) | 1/14 | 4/14 | 13/14 | 31.48 | 35.00 | 42.75 | 67.23 | 14.3 | 35.7 | 35.7 | 50.0 | 30.0 | 30.5 | 31.0 | 32.4 |
| Feature 4 (scale search, estimated centre) | 6/14 | 14/14 | 14/14 | 10.08 | 10.39 | 12.42 | 12.80 | 92.9 | 100.0 | 100.0 | 100.0 | 64.4 | 53.6 | 47.4 | 32.4 |
| Feature 4, snapped to the nearest tile | 9/14 | 14/14 | 14/14 | 9.90 | 9.48 | 14.28 | 16.97 | 92.9 | 100.0 | 100.0 | 100.0 | 64.4 | 53.6 | 47.4 | 32.4 |
| Ceiling (tiles ranked by true distance) | 14/14 | 14/14 | 14/14 | 4.32 | 4.69 | 5.44 | 6.27 | 100.0 | 100.0 | 100.0 | 100.0 | 82.3 | 76.8 | 72.7 | 65.0 |
| Chance (random ranking) | | | | 71.29 | | | | 3.5 | 10.3 | 16.6 | 30.7 | | | | |

## Per query, position error (m)

| Image | DenseUAV zero-shot (DenseUAV train only) | DenseUAV fine-tuned on demo 1 | DenseUAV trained on demo 1 only (ImageNet start) | Feature 4 (scale search, estimated centre) | Feature 4, snapped to the nearest tile |
|---|---:|---:|---:|---:|---:|
| DJI_0027.JPG | 18.86 | 9.60 | 5.35 | 8.66 | 9.60 |
| DJI_0028.JPG | 10.12 | 13.09 | 18.17 | 10.30 | 7.58 |
| DJI_0029.JPG | 3.39 | 33.39 | 24.01 | 11.64 | 11.94 |
| DJI_0030.JPG | 4.58 | 4.58 | 40.40 | 8.70 | 14.87 |
| DJI_0031.JPG | 6.27 | 7.21 | 37.70 | 10.57 | 7.21 |
| DJI_0032.JPG | 54.53 | 5.28 | 35.88 | 12.80 | 12.89 |
| DJI_0033.JPG | 66.78 | 15.32 | 67.23 | 12.63 | 10.23 |
| DJI_0034.JPG | 79.36 | 86.68 | 43.76 | 10.48 | 7.71 |
| DJI_0035.JPG | 91.93 | 14.22 | 37.16 | 10.79 | 5.27 |
| DJI_0036.JPG | 43.25 | 32.45 | 39.62 | 11.93 | 16.97 |
| DJI_0037.JPG | 31.33 | 23.25 | 31.93 | 8.60 | 9.37 |
| DJI_0038.JPG | 20.27 | 20.27 | 34.13 | 7.40 | 7.90 |
| DJI_0039.JPG | 17.13 | 17.13 | 15.19 | 8.07 | 9.59 |
| DJI_0040.JPG | 22.80 | 28.35 | 10.24 | 8.49 | 7.56 |
