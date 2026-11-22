# Rung Sac demo1: DenseUAV vs Feature 4, scored against the camera GPS

48 queries, gallery of 760 north-up tiles of image R (stride 10 m, side 524 px). A tile is correct within 15 m of the GPS. SDM uses DenseUAV's formula.

| Method | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) | R@1 (%) | R@3 (%) | R@5 (%) | R@10 (%) | SDM@1 (%) | SDM@3 (%) | SDM@5 (%) | SDM@10 (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Feature 4 (scale search, estimated centre) | 45/48 | 48/48 | 48/48 | 5.32 | 5.33 | 8.87 | 10.92 | 95.8 | 100.0 | 100.0 | 100.0 | 74.4 | 57.1 | 44.6 | 28.0 |
| Feature 4, snapped to the nearest tile | 41/48 | 48/48 | 48/48 | 6.80 | 6.44 | 11.52 | 15.21 | 95.8 | 100.0 | 100.0 | 100.0 | 74.4 | 57.1 | 44.6 | 28.0 |
| Ceiling (tiles ranked by true distance) | 48/48 | 48/48 | 48/48 | 3.85 | 3.91 | 5.59 | 6.67 | 100.0 | 100.0 | 100.0 | 100.0 | 84.1 | 77.4 | 72.9 | 65.1 |
| Chance (random ranking) | | | | 253.14 | | | | 0.9 | 2.7 | 4.5 | 8.8 | | | | |

## Per query, position error (m)

| Image | Feature 4 (scale search, estimated centre) | Feature 4, snapped to the nearest tile |
|---|---:|---:|
| DJI_0282.JPG | 10.92 | 7.16 |
| DJI_0283.JPG | 10.56 | 11.41 |
| DJI_0284.JPG | 10.74 | 15.21 |
| DJI_0285.JPG | 9.42 | 9.99 |
| DJI_0286.JPG | 9.17 | 15.16 |
| DJI_0287.JPG | 8.20 | 8.51 |
| DJI_0288.JPG | 8.29 | 12.98 |
| DJI_0289.JPG | 7.87 | 8.82 |
| DJI_0290.JPG | 8.00 | 11.78 |
| DJI_0291.JPG | 6.27 | 6.19 |
| DJI_0292.JPG | 7.09 | 11.39 |
| DJI_0293.JPG | 7.08 | 5.49 |
| DJI_0294.JPG | 7.02 | 9.39 |
| DJI_0295.JPG | 6.56 | 5.33 |
| DJI_0296.JPG | 6.58 | 8.72 |
| DJI_0297.JPG | 6.17 | 2.49 |
| DJI_0298.JPG | 6.35 | 7.60 |
| DJI_0299.JPG | 5.09 | 3.98 |
| DJI_0300.JPG | 4.32 | 5.74 |
| DJI_0301.JPG | 3.47 | 2.55 |
| DJI_0302.JPG | 3.68 | 7.23 |
| DJI_0303.JPG | 2.78 | 1.62 |
| DJI_0304.JPG | 2.85 | 3.84 |
| DJI_0305.JPG | 4.12 | 9.22 |
| DJI_0306.JPG | 2.45 | 2.83 |
| DJI_0307.JPG | 2.46 | 6.63 |
| DJI_0308.JPG | 3.42 | 4.47 |
| DJI_0309.JPG | 2.55 | 5.92 |
| DJI_0310.JPG | 2.38 | 0.72 |
| DJI_0311.JPG | 0.45 | 5.56 |
| DJI_0312.JPG | 1.26 | 3.50 |
| DJI_0313.JPG | 2.90 | 3.01 |
| DJI_0314.JPG | 2.09 | 4.03 |
| DJI_0315.JPG | 1.31 | 6.40 |
| DJI_0316.JPG | 1.97 | 3.80 |
| DJI_0317.JPG | 1.95 | 2.46 |
| DJI_0318.JPG | 3.18 | 7.49 |
| DJI_0319.JPG | 3.07 | 1.45 |
| DJI_0320.JPG | 5.34 | 6.38 |
| DJI_0321.JPG | 6.40 | 5.27 |
| DJI_0322.JPG | 4.17 | 7.63 |
| DJI_0323.JPG | 4.92 | 3.27 |
| DJI_0324.JPG | 5.33 | 9.60 |
| DJI_0325.JPG | 5.37 | 8.52 |
| DJI_0326.JPG | 6.22 | 9.85 |
| DJI_0327.JPG | 7.89 | 6.47 |
| DJI_0328.JPG | 6.98 | 12.86 |
| DJI_0329.JPG | 8.74 | 6.53 |
