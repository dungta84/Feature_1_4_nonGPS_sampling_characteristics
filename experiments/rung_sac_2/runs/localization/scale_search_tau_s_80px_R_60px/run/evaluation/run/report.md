# Rung Sac demo 2: 14 queries, compass yaw and a scale search, no GPS

Database `/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics/experiments/rung_sac_2/runs/database/run/tau_s_80px_R_60px` (7 vertices); tau_s = 80 px, R = 60 px, weights 1 / 0.5. Rotation: 360 - FlightYawDegree of each image. Scale multiples of the EXIF footprint (104.55 m wide): 0.65, 0.675, 0.7, 0.725, 0.75, 0.775, 0.8, 0.825, 0.85, 0.875, 0.9, 0.925, 0.95, 0.975, 1. Errors are horizontal distances in metres against the camera GPS.

## Estimated image centre

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 3/14 | 4/14 | 5/14 | 72.42 | 71.10 | 143.65 | 161.15 |
| Fixed 0.650 (sensitivity only) | 1/14 | 6/14 | 6/14 | inf | 68.29 | 158.55 | inf |
| Fixed 0.675 (sensitivity only) | 5/14 | 8/14 | 8/14 | inf | 17.16 | 159.90 | inf |
| Fixed 0.700 (sensitivity only) | 3/14 | 5/14 | 8/14 | inf | 28.45 | 158.44 | inf |
| Fixed 0.725 (sensitivity only) | 3/14 | 6/14 | 9/14 | 55.51 | 24.99 | 143.33 | 159.00 |
| Fixed 0.750 (sensitivity only) | 3/14 | 5/14 | 7/14 | 61.98 | 47.01 | 143.33 | 158.86 |
| Fixed 0.775 (sensitivity only) | 1/14 | 2/14 | 6/14 | 68.78 | 64.11 | 144.83 | 158.66 |
| Fixed 0.800 (sensitivity only) | 2/14 | 5/14 | 7/14 | 68.92 | 59.96 | 144.44 | 161.15 |
| Fixed 0.825 (sensitivity only) | 2/14 | 2/14 | 6/14 | 71.39 | 62.42 | 144.29 | 160.98 |
| Fixed 0.850 (sensitivity only) | 0/14 | 2/14 | 6/14 | 74.24 | 77.11 | 145.74 | 161.58 |
| Fixed 0.875 (sensitivity only) | 1/14 | 1/14 | 7/14 | 69.43 | 50.90 | 145.68 | 158.01 |
| Fixed 0.900 (sensitivity only) | 1/14 | 1/14 | 6/14 | 72.94 | 64.62 | 145.52 | 165.82 |
| Fixed 0.925 (sensitivity only) | 2/14 | 3/14 | 8/14 | 66.88 | 35.93 | 144.14 | 161.12 |
| Fixed 0.950 (sensitivity only) | 1/14 | 2/14 | 6/14 | 71.72 | 56.20 | 145.33 | 161.54 |
| Fixed 0.975 (sensitivity only) | 1/14 | 2/14 | 8/14 | 66.76 | 38.45 | 145.54 | 161.57 |
| Fixed 1.000 (sensitivity only) | 1/14 | 1/14 | 6/14 | 69.47 | 53.34 | 143.04 | 161.53 |

## Matched database vertex

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 4/14 | 4/14 | 6/14 | 70.75 | 62.97 | 146.27 | 163.49 |
| Fixed 0.650 (sensitivity only) | 3/14 | 6/14 | 6/14 | inf | 62.97 | 159.48 | inf |
| Fixed 0.675 (sensitivity only) | 5/14 | 7/14 | 8/14 | inf | 30.12 | 159.48 | inf |
| Fixed 0.700 (sensitivity only) | 4/14 | 6/14 | 8/14 | inf | 29.05 | 159.48 | inf |
| Fixed 0.725 (sensitivity only) | 4/14 | 8/14 | 9/14 | 54.33 | 18.80 | 146.27 | 163.49 |
| Fixed 0.750 (sensitivity only) | 3/14 | 7/14 | 7/14 | 59.51 | 36.49 | 146.27 | 163.49 |
| Fixed 0.775 (sensitivity only) | 2/14 | 4/14 | 6/14 | 63.11 | 54.96 | 146.27 | 163.49 |
| Fixed 0.800 (sensitivity only) | 3/14 | 6/14 | 7/14 | 62.84 | 43.53 | 146.27 | 163.49 |
| Fixed 0.825 (sensitivity only) | 4/14 | 5/14 | 7/14 | 63.86 | 50.26 | 146.27 | 163.49 |
| Fixed 0.850 (sensitivity only) | 1/14 | 4/14 | 6/14 | 74.25 | 75.67 | 146.27 | 163.49 |
| Fixed 0.875 (sensitivity only) | 3/14 | 4/14 | 8/14 | 66.26 | 41.92 | 146.27 | 163.49 |
| Fixed 0.900 (sensitivity only) | 2/14 | 2/14 | 6/14 | 71.92 | 65.63 | 146.27 | 163.49 |
| Fixed 0.925 (sensitivity only) | 3/14 | 5/14 | 7/14 | 65.80 | 46.43 | 146.27 | 163.49 |
| Fixed 0.950 (sensitivity only) | 3/14 | 4/14 | 8/14 | 67.40 | 41.92 | 146.27 | 163.49 |
| Fixed 0.975 (sensitivity only) | 3/14 | 5/14 | 9/14 | 56.20 | 33.70 | 146.27 | 163.49 |
| Fixed 1.000 (sensitivity only) | 3/14 | 5/14 | 8/14 | 57.81 | 37.11 | 146.27 | 163.49 |

## Per query

| Image | Chosen multiple | D_W | Matched vertex (type) | Medoids (min-max) | Centre error (m) | Vertex error (m) | Nearest DB vertex to GPS (m) |
|---|---:|---:|---|---:|---:|---:|---:|
| DJI_0027.JPG | 0.675 | 154 | 606 (land_order_three) | 1-2 | 7.13 | 9.12 | 9.12 |
| DJI_0028.JPG | 0.725 | 198.6 | 606 (land_order_three) | 1-2 | 2.71 | 6.82 | 6.82 |
| DJI_0029.JPG | 0.825 | 448.3 | 711 (riverbank_two_way) | 1-2 | 1.03 | 8.03 | 8.03 |
| DJI_0030.JPG | 0.875 | 216 | 606 (land_order_three) | 1-5 | 31.99 | 30.38 | 4.64 |
| DJI_0031.JPG | 1.000 | 208.4 | 606 (land_order_three) | 1-3 | 52.02 | 43.84 | 1.95 |
| DJI_0032.JPG | 0.650 | 229.2 | 606 (land_order_three) | 1-4 | 63.56 | 56.68 | 13.88 |
| DJI_0033.JPG | 0.725 | 223.1 | 606 (land_order_three) | 1-4 | 78.64 | 69.27 | 26.45 |
| DJI_0034.JPG | 0.825 | 200.5 | 606 (land_order_three) | 0-6 | 99.23 | 82.07 | 14.65 |
| DJI_0035.JPG | 0.675 | 192.9 | 271 (land_order_three) | 1-4 | 13.56 | 2.71 | 2.71 |
| DJI_0036.JPG | 0.950 | 232.8 | 606 (land_order_three) | 1-2 | 97.60 | 108.56 | 12.20 |
| DJI_0037.JPG | 0.725 | 256 | 606 (land_order_three) | 1-2 | 122.13 | 122.07 | 25.62 |
| DJI_0038.JPG | 0.725 | 198.2 | 606 (land_order_three) | 1-1 | 136.31 | 137.28 | 40.80 |
| DJI_0039.JPG | 0.650 | 199.6 | 606 (land_order_three) | 1-1 | 146.79 | 150.12 | 53.62 |
| DJI_0040.JPG | 0.800 | 201.2 | 606 (land_order_three) | 1-1 | 161.15 | 163.49 | 66.99 |
