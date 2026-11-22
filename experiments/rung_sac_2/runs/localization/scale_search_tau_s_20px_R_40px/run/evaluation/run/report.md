# Rung Sac demo 2: 14 queries, compass yaw and a scale search, no GPS

Database `/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics/experiments/rung_sac_2/runs/database/run/tau_s_20px_R_40px` (123 vertices); tau_s = 20 px, R = 40 px, weights 1 / 0.5. Rotation: 360 - FlightYawDegree of each image. Scale multiples of the EXIF footprint (104.55 m wide): 0.65, 0.675, 0.7, 0.725, 0.75, 0.775, 0.8, 0.825, 0.85, 0.875, 0.9, 0.925, 0.95, 0.975, 1. Errors are horizontal distances in metres against the camera GPS.

## Estimated image centre

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 7/14 | 12/14 | 12/14 | 19.03 | 10.11 | 50.11 | 80.21 |
| Fixed 0.650 (sensitivity only) | 6/14 | 10/14 | 11/14 | 28.90 | 12.75 | 59.45 | 138.38 |
| Fixed 0.675 (sensitivity only) | 6/14 | 11/14 | 11/14 | 30.84 | 10.64 | 72.72 | 184.46 |
| Fixed 0.700 (sensitivity only) | 6/14 | 10/14 | 12/14 | 21.63 | 11.62 | 55.14 | 77.14 |
| Fixed 0.725 (sensitivity only) | 6/14 | 11/14 | 13/14 | 16.91 | 10.74 | 29.77 | 63.39 |
| Fixed 0.750 (sensitivity only) | 6/14 | 11/14 | 13/14 | 17.30 | 10.93 | 31.38 | 64.67 |
| Fixed 0.775 (sensitivity only) | 2/14 | 9/14 | 13/14 | 20.78 | 11.12 | 33.10 | 63.74 |
| Fixed 0.800 (sensitivity only) | 4/14 | 11/14 | 12/14 | 20.30 | 10.34 | 54.02 | 74.32 |
| Fixed 0.825 (sensitivity only) | 8/14 | 10/14 | 12/14 | 19.57 | 9.86 | 48.13 | 64.56 |
| Fixed 0.850 (sensitivity only) | 3/14 | 11/14 | 12/14 | 25.48 | 14.19 | 54.24 | 135.35 |
| Fixed 0.875 (sensitivity only) | 5/14 | 11/14 | 14/14 | 13.07 | 12.86 | 21.19 | 22.05 |
| Fixed 0.900 (sensitivity only) | 6/14 | 11/14 | 13/14 | 17.48 | 10.97 | 35.08 | 62.53 |
| Fixed 0.925 (sensitivity only) | 2/14 | 7/14 | 9/14 | 50.87 | 19.02 | 129.37 | 189.23 |
| Fixed 0.950 (sensitivity only) | 0/14 | 5/14 | 8/14 | 60.17 | 29.22 | 149.88 | 189.68 |
| Fixed 0.975 (sensitivity only) | 2/14 | 7/14 | 12/14 | 34.08 | 18.09 | 92.67 | 151.45 |
| Fixed 1.000 (sensitivity only) | 3/14 | 8/14 | 13/14 | 26.23 | 15.95 | 40.44 | 128.27 |

## Matched database vertex

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 5/14 | 8/14 | 12/14 | 21.27 | 13.78 | 53.16 | 86.46 |
| Fixed 0.650 (sensitivity only) | 2/14 | 5/14 | 11/14 | 33.66 | 24.18 | 61.86 | 144.90 |
| Fixed 0.675 (sensitivity only) | 4/14 | 7/14 | 11/14 | 33.12 | 19.32 | 69.46 | 172.48 |
| Fixed 0.700 (sensitivity only) | 3/14 | 8/14 | 12/14 | 23.01 | 16.35 | 55.57 | 71.66 |
| Fixed 0.725 (sensitivity only) | 3/14 | 5/14 | 13/14 | 24.24 | 24.58 | 42.09 | 64.32 |
| Fixed 0.750 (sensitivity only) | 2/14 | 6/14 | 13/14 | 22.82 | 24.49 | 38.87 | 64.32 |
| Fixed 0.775 (sensitivity only) | 2/14 | 7/14 | 13/14 | 23.85 | 21.92 | 41.90 | 64.32 |
| Fixed 0.800 (sensitivity only) | 2/14 | 6/14 | 12/14 | 28.07 | 22.81 | 57.92 | 90.89 |
| Fixed 0.825 (sensitivity only) | 2/14 | 5/14 | 12/14 | 26.25 | 26.33 | 47.79 | 64.32 |
| Fixed 0.850 (sensitivity only) | 1/14 | 4/14 | 12/14 | 34.94 | 26.12 | 57.03 | 147.65 |
| Fixed 0.875 (sensitivity only) | 0/14 | 3/14 | 14/14 | 24.32 | 24.58 | 30.92 | 33.57 |
| Fixed 0.900 (sensitivity only) | 1/14 | 5/14 | 14/14 | 23.59 | 25.59 | 35.66 | 39.92 |
| Fixed 0.925 (sensitivity only) | 1/14 | 4/14 | 9/14 | 57.66 | 26.12 | 152.29 | 172.48 |
| Fixed 0.950 (sensitivity only) | 1/14 | 5/14 | 8/14 | 58.25 | 32.58 | 134.00 | 172.48 |
| Fixed 0.975 (sensitivity only) | 0/14 | 5/14 | 12/14 | 38.57 | 21.57 | 102.59 | 133.35 |
| Fixed 1.000 (sensitivity only) | 1/14 | 6/14 | 13/14 | 27.02 | 23.56 | 36.17 | 103.83 |

## Per query

| Image | Chosen multiple | D_W | Matched vertex (type) | Medoids (min-max) | Centre error (m) | Vertex error (m) | Nearest DB vertex to GPS (m) |
|---|---:|---:|---|---:|---:|---:|---:|
| DJI_0027.JPG | 0.875 | 50.3 | 626 (land_order_three) | 12-35 | 9.30 | 12.45 | 12.45 |
| DJI_0028.JPG | 0.800 | 48.68 | 573 (land_order_three) | 12-34 | 10.30 | 15.12 | 4.33 |
| DJI_0029.JPG | 0.825 | 45.16 | 527 (land_order_three) | 14-37 | 9.95 | 23.85 | 4.56 |
| DJI_0030.JPG | 0.825 | 50.6 | 527 (land_order_three) | 7-33 | 10.26 | 27.11 | 4.64 |
| DJI_0031.JPG | 0.950 | 72.11 | 116 (land_order_three) | 8-28 | 80.21 | 86.46 | 1.95 |
| DJI_0032.JPG | 0.750 | 73.01 | 134 (land_order_three) | 8-25 | 64.67 | 64.32 | 1.36 |
| DJI_0033.JPG | 0.900 | 85.7 | 496 (land_order_three) | 6-18 | 15.05 | 25.14 | 7.10 |
| DJI_0034.JPG | 0.975 | 69.11 | 411 (land_order_three) | 1-17 | 16.15 | 20.28 | 3.74 |
| DJI_0035.JPG | 0.950 | 77.59 | 282 (land_order_three) | 6-20 | 10.79 | 1.54 | 1.54 |
| DJI_0036.JPG | 0.750 | 57.81 | 234 (land_order_three) | 7-36 | 8.29 | 1.20 | 1.20 |
| DJI_0037.JPG | 0.775 | 56.63 | 158 (land_order_three) | 18-49 | 8.29 | 5.20 | 5.20 |
| DJI_0038.JPG | 0.675 | 40.33 | 144 (land_order_three) | 24-64 | 7.40 | 10.08 | 3.61 |
| DJI_0039.JPG | 0.750 | 37.7 | 68 (land_order_three) | 21-63 | 8.07 | 3.01 | 3.01 |
| DJI_0040.JPG | 0.675 | 34.19 | 54 (land_order_three) | 21-62 | 7.63 | 1.97 | 1.97 |
