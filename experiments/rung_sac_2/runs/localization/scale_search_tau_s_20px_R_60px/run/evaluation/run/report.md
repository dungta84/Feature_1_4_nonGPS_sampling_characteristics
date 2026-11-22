# Rung Sac demo 2: 14 queries, compass yaw and a scale search, no GPS

Database `/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics/experiments/rung_sac_2/runs/database/run/tau_s_20px_R_60px` (114 vertices); tau_s = 20 px, R = 60 px, weights 1 / 0.5. Rotation: 360 - FlightYawDegree of each image. Scale multiples of the EXIF footprint (104.55 m wide): 0.65, 0.675, 0.7, 0.725, 0.75, 0.775, 0.8, 0.825, 0.85, 0.875, 0.9, 0.925, 0.95, 0.975, 1. Errors are horizontal distances in metres against the camera GPS.

## Estimated image centre

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 7/14 | 13/14 | 13/14 | 20.11 | 9.51 | 15.14 | 151.28 |
| Fixed 0.650 (sensitivity only) | 5/14 | 12/14 | 13/14 | inf | 12.71 | 40.03 | inf |
| Fixed 0.675 (sensitivity only) | 7/14 | 11/14 | 12/14 | inf | 9.49 | 135.54 | inf |
| Fixed 0.700 (sensitivity only) | 8/14 | 10/14 | 11/14 | inf | 9.27 | 132.58 | inf |
| Fixed 0.725 (sensitivity only) | 8/14 | 12/14 | 13/14 | 15.13 | 9.33 | 20.01 | 76.96 |
| Fixed 0.750 (sensitivity only) | 8/14 | 11/14 | 12/14 | 27.24 | 8.91 | 54.90 | 185.89 |
| Fixed 0.775 (sensitivity only) | 7/14 | 13/14 | 14/14 | 12.51 | 9.39 | 16.47 | 48.27 |
| Fixed 0.800 (sensitivity only) | 7/14 | 13/14 | 14/14 | 12.61 | 9.98 | 13.27 | 46.65 |
| Fixed 0.825 (sensitivity only) | 9/14 | 14/14 | 14/14 | 9.52 | 9.59 | 11.49 | 12.82 |
| Fixed 0.850 (sensitivity only) | 7/14 | 11/14 | 12/14 | 25.11 | 9.78 | 49.56 | 155.86 |
| Fixed 0.875 (sensitivity only) | 7/14 | 11/14 | 11/14 | 26.18 | 10.49 | 66.50 | 143.09 |
| Fixed 0.900 (sensitivity only) | 4/14 | 10/14 | 10/14 | 36.62 | 11.94 | 113.66 | 156.90 |
| Fixed 0.925 (sensitivity only) | 6/14 | 11/14 | 11/14 | 32.68 | 11.65 | 112.89 | 153.39 |
| Fixed 0.950 (sensitivity only) | 2/14 | 9/14 | 10/14 | 40.95 | 12.70 | 116.66 | 189.68 |
| Fixed 0.975 (sensitivity only) | 3/14 | 10/14 | 11/14 | 38.14 | 12.86 | 121.85 | 190.32 |
| Fixed 1.000 (sensitivity only) | 1/14 | 9/14 | 10/14 | 48.42 | 13.53 | 153.53 | 190.74 |

## Matched database vertex

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 5/14 | 8/14 | 13/14 | 22.18 | 16.75 | 26.79 | 120.73 |
| Fixed 0.650 (sensitivity only) | 1/14 | 8/14 | 13/14 | inf | 18.13 | 42.33 | inf |
| Fixed 0.675 (sensitivity only) | 4/14 | 7/14 | 12/14 | inf | 18.58 | 133.64 | inf |
| Fixed 0.700 (sensitivity only) | 2/14 | 7/14 | 11/14 | inf | 19.21 | 123.29 | inf |
| Fixed 0.725 (sensitivity only) | 4/14 | 6/14 | 13/14 | 22.47 | 20.70 | 34.05 | 80.15 |
| Fixed 0.750 (sensitivity only) | 4/14 | 7/14 | 12/14 | 31.08 | 18.44 | 53.53 | 172.48 |
| Fixed 0.775 (sensitivity only) | 3/14 | 8/14 | 13/14 | 18.48 | 17.18 | 26.13 | 53.28 |
| Fixed 0.800 (sensitivity only) | 3/14 | 7/14 | 14/14 | 18.68 | 19.51 | 31.24 | 40.28 |
| Fixed 0.825 (sensitivity only) | 4/14 | 9/14 | 14/14 | 15.95 | 15.33 | 25.39 | 40.28 |
| Fixed 0.850 (sensitivity only) | 1/14 | 6/14 | 12/14 | 29.94 | 21.07 | 48.63 | 134.28 |
| Fixed 0.875 (sensitivity only) | 1/14 | 3/14 | 11/14 | 39.52 | 23.60 | 80.95 | 161.39 |
| Fixed 0.900 (sensitivity only) | 0/14 | 1/14 | 10/14 | 47.25 | 25.16 | 122.12 | 150.27 |
| Fixed 0.925 (sensitivity only) | 1/14 | 3/14 | 11/14 | 46.11 | 26.33 | 126.89 | 150.86 |
| Fixed 0.950 (sensitivity only) | 3/14 | 4/14 | 10/14 | 46.20 | 25.44 | 133.51 | 172.48 |
| Fixed 0.975 (sensitivity only) | 2/14 | 5/14 | 11/14 | 38.84 | 22.82 | 99.82 | 172.48 |
| Fixed 1.000 (sensitivity only) | 1/14 | 3/14 | 10/14 | 51.78 | 24.17 | 148.47 | 172.48 |

## Per query

| Image | Chosen multiple | D_W | Matched vertex (type) | Medoids (min-max) | Centre error (m) | Vertex error (m) | Nearest DB vertex to GPS (m) |
|---|---:|---:|---|---:|---:|---:|---:|
| DJI_0027.JPG | 0.800 | 92.09 | 573 (land_order_three) | 8-32 | 8.66 | 18.39 | 9.41 |
| DJI_0028.JPG | 0.850 | 97.81 | 573 (land_order_three) | 7-29 | 10.29 | 15.12 | 4.33 |
| DJI_0029.JPG | 0.775 | 78.76 | 527 (land_order_three) | 10-32 | 10.51 | 23.85 | 4.56 |
| DJI_0030.JPG | 0.700 | 101.4 | 527 (land_order_three) | 6-27 | 11.50 | 27.11 | 4.64 |
| DJI_0031.JPG | 0.975 | 111.5 | 54 (land_order_three) | 6-25 | 151.28 | 120.73 | 1.95 |
| DJI_0032.JPG | 1.000 | 121.6 | 435 (land_order_three) | 4-21 | 12.79 | 24.07 | 1.36 |
| DJI_0033.JPG | 0.925 | 149.1 | 405 (land_order_three) | 2-15 | 12.63 | 7.49 | 7.10 |
| DJI_0034.JPG | 0.975 | 140.5 | 411 (land_order_three) | 0-12 | 16.15 | 20.28 | 3.74 |
| DJI_0035.JPG | 0.825 | 123.9 | 411 (land_order_three) | 2-16 | 8.72 | 26.04 | 1.54 |
| DJI_0036.JPG | 0.750 | 108.7 | 234 (land_order_three) | 6-30 | 8.29 | 1.20 | 1.20 |
| DJI_0037.JPG | 0.775 | 101.6 | 158 (land_order_three) | 11-40 | 8.29 | 5.20 | 5.20 |
| DJI_0038.JPG | 0.675 | 92.13 | 144 (land_order_three) | 16-48 | 7.40 | 10.08 | 3.61 |
| DJI_0039.JPG | 0.725 | 78.22 | 62 (land_order_three) | 12-50 | 7.43 | 9.02 | 3.01 |
| DJI_0040.JPG | 0.675 | 66.78 | 54 (land_order_three) | 13-50 | 7.63 | 1.97 | 1.97 |
