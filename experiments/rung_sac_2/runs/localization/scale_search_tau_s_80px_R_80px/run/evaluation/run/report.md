# Rung Sac demo 2: 14 queries, compass yaw and a scale search, no GPS

Database `/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics/experiments/rung_sac_2/runs/database/run/tau_s_80px_R_80px` (7 vertices); tau_s = 80 px, R = 80 px, weights 1 / 0.5. Rotation: 360 - FlightYawDegree of each image. Scale multiples of the EXIF footprint (104.55 m wide): 0.65, 0.675, 0.7, 0.725, 0.75, 0.775, 0.8, 0.825, 0.85, 0.875, 0.9, 0.925, 0.95, 0.975, 1. Errors are horizontal distances in metres against the camera GPS.

## Estimated image centre

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 2/14 | 5/14 | 12/14 | 41.85 | 28.96 | 113.59 | 158.18 |
| Fixed 0.650 (sensitivity only) | 1/14 | 4/14 | 9/14 | inf | 28.62 | 153.17 | inf |
| Fixed 0.675 (sensitivity only) | 1/14 | 2/14 | 7/14 | inf | 50.22 | inf | inf |
| Fixed 0.700 (sensitivity only) | 3/14 | 5/14 | 9/14 | inf | 36.33 | inf | inf |
| Fixed 0.725 (sensitivity only) | 2/14 | 5/14 | 10/14 | inf | 22.36 | 153.04 | inf |
| Fixed 0.750 (sensitivity only) | 3/14 | 5/14 | 10/14 | 46.83 | 22.12 | 141.82 | 158.15 |
| Fixed 0.775 (sensitivity only) | 3/14 | 6/14 | 12/14 | 38.11 | 22.52 | 113.94 | 158.18 |
| Fixed 0.800 (sensitivity only) | 4/14 | 8/14 | 12/14 | 30.69 | 17.82 | 54.73 | 158.19 |
| Fixed 0.825 (sensitivity only) | 4/14 | 7/14 | 12/14 | 37.20 | 20.28 | 114.18 | 158.20 |
| Fixed 0.850 (sensitivity only) | 2/14 | 6/14 | 12/14 | 38.90 | 23.11 | 113.91 | 156.23 |
| Fixed 0.875 (sensitivity only) | 3/14 | 5/14 | 12/14 | 39.50 | 24.95 | 113.86 | 158.24 |
| Fixed 0.900 (sensitivity only) | 1/14 | 5/14 | 11/14 | 43.84 | 26.95 | 115.81 | 160.46 |
| Fixed 0.925 (sensitivity only) | 4/14 | 5/14 | 12/14 | 33.47 | 25.32 | 51.91 | 155.77 |
| Fixed 0.950 (sensitivity only) | 0/14 | 4/14 | 12/14 | 37.72 | 26.39 | 52.19 | 155.94 |
| Fixed 0.975 (sensitivity only) | 2/14 | 3/14 | 12/14 | 38.92 | 31.87 | 52.16 | 160.37 |
| Fixed 1.000 (sensitivity only) | 1/14 | 2/14 | 11/14 | 46.88 | 34.17 | 109.08 | 159.59 |

## Matched database vertex

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 2/14 | 6/14 | 12/14 | 40.12 | 25.24 | 114.18 | 158.12 |
| Fixed 0.650 (sensitivity only) | 3/14 | 5/14 | 9/14 | inf | 32.86 | 154.11 | inf |
| Fixed 0.675 (sensitivity only) | 1/14 | 3/14 | 7/14 | inf | 46.87 | inf | inf |
| Fixed 0.700 (sensitivity only) | 3/14 | 5/14 | 9/14 | inf | 32.86 | inf | inf |
| Fixed 0.725 (sensitivity only) | 4/14 | 6/14 | 10/14 | inf | 26.58 | 154.11 | inf |
| Fixed 0.750 (sensitivity only) | 3/14 | 7/14 | 10/14 | 45.91 | 19.89 | 140.90 | 158.12 |
| Fixed 0.775 (sensitivity only) | 3/14 | 8/14 | 12/14 | 37.19 | 16.10 | 114.18 | 158.12 |
| Fixed 0.800 (sensitivity only) | 3/14 | 8/14 | 12/14 | 31.28 | 18.80 | 51.83 | 158.12 |
| Fixed 0.825 (sensitivity only) | 4/14 | 8/14 | 12/14 | 36.81 | 16.10 | 114.18 | 158.12 |
| Fixed 0.850 (sensitivity only) | 3/14 | 7/14 | 12/14 | 38.27 | 21.45 | 114.18 | 158.12 |
| Fixed 0.875 (sensitivity only) | 4/14 | 7/14 | 12/14 | 37.13 | 19.68 | 114.18 | 158.12 |
| Fixed 0.900 (sensitivity only) | 3/14 | 7/14 | 11/14 | 40.78 | 22.59 | 120.65 | 158.12 |
| Fixed 0.925 (sensitivity only) | 4/14 | 8/14 | 12/14 | 29.69 | 14.18 | 51.83 | 158.12 |
| Fixed 0.950 (sensitivity only) | 2/14 | 6/14 | 12/14 | 34.24 | 25.44 | 51.83 | 158.12 |
| Fixed 0.975 (sensitivity only) | 3/14 | 7/14 | 11/14 | 33.64 | 22.59 | 54.24 | 158.12 |
| Fixed 1.000 (sensitivity only) | 2/14 | 6/14 | 10/14 | 41.49 | 25.44 | 109.04 | 158.12 |

## Per query

| Image | Chosen multiple | D_W | Matched vertex (type) | Medoids (min-max) | Centre error (m) | Vertex error (m) | Nearest DB vertex to GPS (m) |
|---|---:|---:|---|---:|---:|---:|---:|
| DJI_0027.JPG | 0.650 | 380.6 | 594 (land_order_three) | 1-2 | 12.50 | 14.03 | 14.03 |
| DJI_0028.JPG | 0.900 | 372.3 | 594 (land_order_three) | 1-3 | 12.42 | 3.89 | 3.89 |
| DJI_0029.JPG | 0.775 | 515.1 | 594 (land_order_three) | 1-2 | 28.46 | 13.33 | 8.03 |
| DJI_0030.JPG | 0.850 | 536.7 | 594 (land_order_three) | 1-3 | 29.47 | 25.04 | 4.64 |
| DJI_0031.JPG | 0.950 | 514.9 | 594 (land_order_three) | 1-2 | 48.73 | 38.48 | 1.95 |
| DJI_0032.JPG | 0.775 | 319.9 | 284 (land_order_three) | 1-3 | 31.67 | 38.02 | 13.88 |
| DJI_0033.JPG | 0.825 | 310.9 | 284 (land_order_three) | 0-3 | 31.70 | 25.45 | 25.45 |
| DJI_0034.JPG | 0.750 | 299.3 | 284 (land_order_three) | 0-5 | 0.84 | 12.80 | 12.80 |
| DJI_0035.JPG | 0.800 | 293 | 284 (land_order_three) | 0-4 | 4.42 | 2.86 | 2.86 |
| DJI_0036.JPG | 0.950 | 367.5 | 284 (land_order_three) | 1-2 | 14.43 | 14.33 | 14.33 |
| DJI_0037.JPG | 0.675 | 323.2 | 284 (land_order_three) | 1-1 | 25.23 | 27.71 | 27.71 |
| DJI_0038.JPG | 0.700 | 426 | 284 (land_order_three) | 1-1 | 46.48 | 42.86 | 42.86 |
| DJI_0039.JPG | 0.650 | 455.3 | 594 (land_order_three) | 1-2 | 141.39 | 144.75 | 55.68 |
| DJI_0040.JPG | 0.775 | 432.7 | 594 (land_order_three) | 1-1 | 158.18 | 158.12 | 69.03 |
