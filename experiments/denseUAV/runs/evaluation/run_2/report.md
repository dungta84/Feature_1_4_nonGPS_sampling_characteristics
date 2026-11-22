# Rung Sac demo 2: DenseUAV vs Feature 4, scored against the camera GPS

14 queries, gallery of 194 north-up tiles of image R (stride 10 m, side 523 px). A tile is correct within 15 m of the GPS. SDM uses DenseUAV's formula.

| Method | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) | R@1 (%) | R@3 (%) | R@5 (%) | R@10 (%) | SDM@1 (%) | SDM@3 (%) | SDM@5 (%) | SDM@10 (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Feature 4 (scale search, estimated centre) | 6/14 | 14/14 | 14/14 | 10.08 | 10.39 | 12.42 | 12.80 | 92.9 | 100.0 | 100.0 | 100.0 | 64.4 | 53.6 | 47.4 | 32.4 |
| Feature 4, snapped to the nearest tile | 9/14 | 14/14 | 14/14 | 9.90 | 9.48 | 14.28 | 16.97 | 92.9 | 100.0 | 100.0 | 100.0 | 64.4 | 53.6 | 47.4 | 32.4 |
| Ceiling (tiles ranked by true distance) | 14/14 | 14/14 | 14/14 | 4.32 | 4.69 | 5.44 | 6.27 | 100.0 | 100.0 | 100.0 | 100.0 | 82.3 | 76.8 | 72.7 | 65.0 |
| Chance (random ranking) | | | | 71.29 | | | | 3.5 | 10.3 | 16.6 | 30.7 | | | | |

## Per query, position error (m)

| Image | Feature 4 (scale search, estimated centre) | Feature 4, snapped to the nearest tile |
|---|---:|---:|
| DJI_0027.JPG | 8.66 | 9.60 |
| DJI_0028.JPG | 10.30 | 7.58 |
| DJI_0029.JPG | 11.64 | 11.94 |
| DJI_0030.JPG | 8.70 | 14.87 |
| DJI_0031.JPG | 10.57 | 7.21 |
| DJI_0032.JPG | 12.80 | 12.89 |
| DJI_0033.JPG | 12.63 | 10.23 |
| DJI_0034.JPG | 10.48 | 7.71 |
| DJI_0035.JPG | 10.79 | 5.27 |
| DJI_0036.JPG | 11.93 | 16.97 |
| DJI_0037.JPG | 8.60 | 9.37 |
| DJI_0038.JPG | 7.40 | 7.90 |
| DJI_0039.JPG | 8.07 | 9.59 |
| DJI_0040.JPG | 8.49 | 7.56 |
