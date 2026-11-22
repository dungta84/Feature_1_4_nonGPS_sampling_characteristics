# Rung Sac demo 2: 14 queries, compass yaw and a scale search, no GPS

Database `/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics/experiments/rung_sac_2/runs/database/run/tau_s_40px_R_40px` (17 vertices); tau_s = 40 px, R = 40 px, weights 1 / 0.5. Rotation: 360 - FlightYawDegree of each image. Scale multiples of the EXIF footprint (104.55 m wide): 0.65, 0.675, 0.7, 0.725, 0.75, 0.775, 0.8, 0.825, 0.85, 0.875, 0.9, 0.925, 0.95, 0.975, 1. Errors are horizontal distances in metres against the camera GPS.

## Estimated image centre

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 2/14 | 6/14 | 7/14 | 62.98 | 58.34 | 140.32 | 173.15 |
| Fixed 0.650 (sensitivity only) | 1/14 | 3/14 | 6/14 | 73.45 | 66.50 | 144.97 | 153.81 |
| Fixed 0.675 (sensitivity only) | 0/14 | 2/14 | 8/14 | 62.01 | 38.90 | 130.28 | 153.03 |
| Fixed 0.700 (sensitivity only) | 0/14 | 1/14 | 6/14 | 69.38 | 57.25 | 151.24 | 159.13 |
| Fixed 0.725 (sensitivity only) | 1/14 | 2/14 | 7/14 | 65.97 | 53.38 | 129.67 | 136.31 |
| Fixed 0.750 (sensitivity only) | 0/14 | 2/14 | 7/14 | 62.83 | 52.08 | 122.83 | 149.98 |
| Fixed 0.775 (sensitivity only) | 0/14 | 3/14 | 6/14 | 66.49 | 64.21 | 123.70 | 149.13 |
| Fixed 0.800 (sensitivity only) | 2/14 | 2/14 | 4/14 | 77.65 | 78.88 | 127.14 | 149.17 |
| Fixed 0.825 (sensitivity only) | 2/14 | 2/14 | 4/14 | 73.65 | 76.19 | 122.30 | 143.95 |
| Fixed 0.850 (sensitivity only) | 1/14 | 1/14 | 4/14 | 74.15 | 78.72 | 106.01 | 173.15 |
| Fixed 0.875 (sensitivity only) | 1/14 | 3/14 | 7/14 | 69.10 | 61.97 | 121.70 | 170.50 |
| Fixed 0.900 (sensitivity only) | 1/14 | 4/14 | 6/14 | 69.03 | 78.58 | 123.21 | 150.13 |
| Fixed 0.925 (sensitivity only) | 2/14 | 4/14 | 7/14 | 63.80 | 60.75 | 108.24 | 173.55 |
| Fixed 0.950 (sensitivity only) | 3/14 | 7/14 | 8/14 | 60.63 | 21.64 | 161.37 | 164.61 |
| Fixed 0.975 (sensitivity only) | 2/14 | 4/14 | 7/14 | 64.71 | 53.72 | 126.09 | 175.39 |
| Fixed 1.000 (sensitivity only) | 4/14 | 6/14 | 8/14 | 55.35 | 36.53 | 120.65 | 170.89 |

## Matched database vertex

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 1/14 | 2/14 | 7/14 | 67.67 | 49.87 | 132.67 | 149.35 |
| Fixed 0.650 (sensitivity only) | 2/14 | 3/14 | 6/14 | 70.30 | 56.40 | 141.25 | 149.35 |
| Fixed 0.675 (sensitivity only) | 1/14 | 2/14 | 7/14 | 65.00 | 47.96 | 141.25 | 149.35 |
| Fixed 0.700 (sensitivity only) | 1/14 | 2/14 | 7/14 | 67.41 | 49.98 | 141.25 | 149.35 |
| Fixed 0.725 (sensitivity only) | 1/14 | 2/14 | 6/14 | 66.47 | 54.77 | 132.09 | 137.28 |
| Fixed 0.750 (sensitivity only) | 1/14 | 2/14 | 8/14 | 62.16 | 43.78 | 132.67 | 149.35 |
| Fixed 0.775 (sensitivity only) | 1/14 | 2/14 | 7/14 | 67.07 | 50.26 | 132.67 | 149.35 |
| Fixed 0.800 (sensitivity only) | 0/14 | 0/14 | 5/14 | 80.32 | 75.67 | 132.67 | 149.35 |
| Fixed 0.825 (sensitivity only) | 0/14 | 0/14 | 5/14 | 81.22 | 75.67 | 132.67 | 149.35 |
| Fixed 0.850 (sensitivity only) | 0/14 | 0/14 | 6/14 | 73.44 | 62.97 | 123.43 | 149.35 |
| Fixed 0.875 (sensitivity only) | 1/14 | 2/14 | 7/14 | 66.09 | 49.87 | 132.67 | 149.35 |
| Fixed 0.900 (sensitivity only) | 0/14 | 0/14 | 6/14 | 76.08 | 62.97 | 132.67 | 149.35 |
| Fixed 0.925 (sensitivity only) | 1/14 | 1/14 | 7/14 | 71.57 | 49.87 | 132.67 | 149.35 |
| Fixed 0.950 (sensitivity only) | 1/14 | 2/14 | 8/14 | 65.98 | 40.54 | 145.46 | 156.42 |
| Fixed 0.975 (sensitivity only) | 1/14 | 2/14 | 7/14 | 71.63 | 49.87 | 141.25 | 149.35 |
| Fixed 1.000 (sensitivity only) | 1/14 | 1/14 | 8/14 | 64.56 | 42.90 | 123.43 | 149.35 |

## Per query

| Image | Chosen multiple | D_W | Matched vertex (type) | Medoids (min-max) | Centre error (m) | Vertex error (m) | Nearest DB vertex to GPS (m) |
|---|---:|---:|---|---:|---:|---:|---:|
| DJI_0027.JPG | 0.700 | 74.98 | 497 (land_order_three) | 2-16 | 41.05 | 43.06 | 9.12 |
| DJI_0028.JPG | 0.725 | 61.63 | 497 (land_order_three) | 3-13 | 11.15 | 36.48 | 6.82 |
| DJI_0029.JPG | 0.650 | 73.12 | 497 (land_order_three) | 5-17 | 15.37 | 34.19 | 8.03 |
| DJI_0030.JPG | 0.825 | 77.07 | 497 (land_order_three) | 6-18 | 8.53 | 36.25 | 4.64 |
| DJI_0031.JPG | 0.950 | 81.49 | 497 (land_order_three) | 4-17 | 1.32 | 42.73 | 7.40 |
| DJI_0032.JPG | 0.925 | 90.52 | 606 (land_order_three) | 6-16 | 83.66 | 56.68 | 15.49 |
| DJI_0033.JPG | 0.850 | 107.3 | 606 (land_order_three) | 3-11 | 87.09 | 69.27 | 26.39 |
| DJI_0034.JPG | 0.825 | 91.16 | 606 (land_order_three) | 1-11 | 75.63 | 82.07 | 14.65 |
| DJI_0035.JPG | 0.950 | 92.49 | 271 (land_order_three) | 3-10 | 11.71 | 2.71 | 2.71 |
| DJI_0036.JPG | 0.950 | 63.72 | 271 (land_order_three) | 1-14 | 12.49 | 12.20 | 12.20 |
| DJI_0037.JPG | 0.825 | 99.16 | 606 (land_order_three) | 6-14 | 97.92 | 122.07 | 25.62 |
| DJI_0038.JPG | 0.850 | 75.49 | 497 (land_order_three) | 2-8 | 108.84 | 124.01 | 37.73 |
| DJI_0039.JPG | 0.650 | 69.12 | 497 (land_order_three) | 2-6 | 153.81 | 136.38 | 29.64 |
| DJI_0040.JPG | 0.850 | 76.86 | 497 (land_order_three) | 1-7 | 173.15 | 149.35 | 25.67 |
