# Rung Sac demo 2: DenseUAV vs Feature 4, scored against the camera GPS

14 queries, gallery of 94 north-up tiles of image R (stride 10 m, side 523 px). A tile is correct within 15 m of the GPS. SDM uses DenseUAV's formula.

| Method | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) | R@1 (%) | R@3 (%) | R@5 (%) | R@10 (%) | SDM@1 (%) | SDM@3 (%) | SDM@5 (%) | SDM@10 (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Feature 4 (scale search, estimated centre) | 6/14 | 14/14 | 14/14 | 10.08 | 10.39 | 12.42 | 12.80 | 64.3 | 78.6 | 78.6 | 78.6 | 56.2 | 49.2 | 43.1 | 29.8 |
| Feature 4, snapped to the nearest tile | 5/14 | 12/14 | 14/14 | 13.30 | 12.44 | 19.98 | 25.45 | 64.3 | 78.6 | 78.6 | 78.6 | 56.2 | 49.2 | 43.1 | 29.8 |
| Ceiling (tiles ranked by true distance) | 10/14 | 12/14 | 14/14 | 8.23 | 4.59 | 19.85 | 25.45 | 78.6 | 78.6 | 78.6 | 78.6 | 72.2 | 66.5 | 62.3 | 54.9 |
| Chance (random ranking) | | | | 59.74 | | | | 5.4 | 15.1 | 23.6 | 40.2 | | | | |

## Per query, position error (m)

| Image | Feature 4 (scale search, estimated centre) | Feature 4, snapped to the nearest tile |
|---|---:|---:|
| DJI_0027.JPG | 8.66 | 20.69 |
| DJI_0028.JPG | 10.30 | 7.80 |
| DJI_0029.JPG | 11.64 | 15.70 |
| DJI_0030.JPG | 8.70 | 5.62 |
| DJI_0031.JPG | 10.57 | 7.57 |
| DJI_0032.JPG | 12.80 | 14.42 |
| DJI_0033.JPG | 12.63 | 16.83 |
| DJI_0034.JPG | 10.48 | 8.96 |
| DJI_0035.JPG | 10.79 | 12.92 |
| DJI_0036.JPG | 11.93 | 10.83 |
| DJI_0037.JPG | 8.60 | 9.15 |
| DJI_0038.JPG | 7.40 | 11.96 |
| DJI_0039.JPG | 8.07 | 18.33 |
| DJI_0040.JPG | 8.49 | 25.45 |
