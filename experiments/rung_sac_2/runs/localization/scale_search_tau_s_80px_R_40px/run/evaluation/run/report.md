# Rung Sac demo 2: 14 queries, compass yaw and a scale search, no GPS

Database `/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics/experiments/rung_sac_2/runs/database/run/tau_s_80px_R_40px` (7 vertices); tau_s = 80 px, R = 40 px, weights 1 / 0.5. Rotation: 360 - FlightYawDegree of each image. Scale multiples of the EXIF footprint (104.55 m wide): 0.65, 0.675, 0.7, 0.725, 0.75, 0.775, 0.8, 0.825, 0.85, 0.875, 0.9, 0.925, 0.95, 0.975, 1. Errors are horizontal distances in metres against the camera GPS.

## Estimated image centre

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 0/14 | 2/14 | 8/14 | 65.72 | 48.47 | 141.26 | 161.76 |
| Fixed 0.650 (sensitivity only) | 0/14 | 4/14 | 8/14 | 59.12 | 40.25 | 140.52 | 158.59 |
| Fixed 0.675 (sensitivity only) | 1/14 | 3/14 | 7/14 | 65.22 | 44.39 | 144.83 | 161.76 |
| Fixed 0.700 (sensitivity only) | 1/14 | 2/14 | 4/14 | 77.19 | 77.10 | 142.08 | 158.21 |
| Fixed 0.725 (sensitivity only) | 0/14 | 2/14 | 5/14 | 76.71 | 74.17 | 140.52 | 158.17 |
| Fixed 0.750 (sensitivity only) | 0/14 | 1/14 | 5/14 | 78.49 | 81.08 | 143.97 | 158.79 |
| Fixed 0.775 (sensitivity only) | 0/14 | 1/14 | 4/14 | 79.94 | 74.81 | 144.42 | 158.05 |
| Fixed 0.800 (sensitivity only) | 0/14 | 1/14 | 3/14 | 82.01 | 73.35 | 145.32 | 158.03 |
| Fixed 0.825 (sensitivity only) | 0/14 | 1/14 | 4/14 | 79.97 | 70.67 | 144.69 | 157.87 |
| Fixed 0.850 (sensitivity only) | 1/14 | 2/14 | 5/14 | 73.88 | 70.21 | 142.61 | 158.47 |
| Fixed 0.875 (sensitivity only) | 0/14 | 2/14 | 5/14 | 76.75 | 66.93 | 142.56 | 158.07 |
| Fixed 0.900 (sensitivity only) | 0/14 | 0/14 | 4/14 | 83.92 | 78.86 | 142.43 | 157.91 |
| Fixed 0.925 (sensitivity only) | 0/14 | 1/14 | 3/14 | 81.41 | 71.55 | 142.25 | 157.84 |
| Fixed 0.950 (sensitivity only) | 0/14 | 1/14 | 7/14 | 69.31 | 51.05 | 142.24 | 158.51 |
| Fixed 0.975 (sensitivity only) | 0/14 | 2/14 | 8/14 | 65.73 | 43.41 | 142.44 | 158.55 |
| Fixed 1.000 (sensitivity only) | 0/14 | 2/14 | 8/14 | 62.46 | 48.08 | 141.73 | 158.52 |

## Matched database vertex

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 3/14 | 4/14 | 7/14 | 58.94 | 46.75 | 142.86 | 160.08 |
| Fixed 0.650 (sensitivity only) | 4/14 | 5/14 | 8/14 | 53.78 | 36.56 | 142.86 | 160.08 |
| Fixed 0.675 (sensitivity only) | 4/14 | 5/14 | 8/14 | 62.89 | 44.34 | 142.86 | 160.08 |
| Fixed 0.700 (sensitivity only) | 2/14 | 4/14 | 5/14 | 72.45 | 68.78 | 142.86 | 160.08 |
| Fixed 0.725 (sensitivity only) | 3/14 | 4/14 | 7/14 | 66.85 | 56.51 | 142.86 | 160.08 |
| Fixed 0.750 (sensitivity only) | 3/14 | 4/14 | 6/14 | 69.60 | 68.78 | 142.86 | 160.08 |
| Fixed 0.775 (sensitivity only) | 3/14 | 4/14 | 5/14 | 70.16 | 68.78 | 142.86 | 160.08 |
| Fixed 0.800 (sensitivity only) | 1/14 | 2/14 | 4/14 | 76.54 | 72.22 | 142.86 | 160.08 |
| Fixed 0.825 (sensitivity only) | 1/14 | 2/14 | 6/14 | 74.46 | 65.91 | 142.86 | 160.08 |
| Fixed 0.850 (sensitivity only) | 2/14 | 4/14 | 6/14 | 68.51 | 59.50 | 142.86 | 160.08 |
| Fixed 0.875 (sensitivity only) | 3/14 | 4/14 | 7/14 | 64.14 | 48.83 | 142.86 | 160.08 |
| Fixed 0.900 (sensitivity only) | 2/14 | 3/14 | 5/14 | 73.92 | 72.22 | 142.86 | 160.08 |
| Fixed 0.925 (sensitivity only) | 2/14 | 3/14 | 6/14 | 71.11 | 59.50 | 142.86 | 160.08 |
| Fixed 0.950 (sensitivity only) | 3/14 | 4/14 | 6/14 | 61.03 | 55.20 | 142.86 | 160.08 |
| Fixed 0.975 (sensitivity only) | 3/14 | 5/14 | 8/14 | 54.77 | 32.95 | 142.86 | 160.08 |
| Fixed 1.000 (sensitivity only) | 3/14 | 4/14 | 10/14 | 54.22 | 36.56 | 142.86 | 160.08 |

## Per query

| Image | Chosen multiple | D_W | Matched vertex (type) | Medoids (min-max) | Centre error (m) | Vertex error (m) | Nearest DB vertex to GPS (m) |
|---|---:|---:|---|---:|---:|---:|---:|
| DJI_0027.JPG | 0.750 | 98.1 | 592 (land_order_three) | 1-3 | 29.42 | 11.56 | 11.56 |
| DJI_0028.JPG | 0.950 | 98.1 | 592 (land_order_three) | 1-4 | 22.77 | 2.54 | 2.54 |
| DJI_0029.JPG | 0.675 | 207.6 | 711 (riverbank_two_way) | 1-2 | 13.62 | 8.03 | 8.03 |
| DJI_0030.JPG | 0.850 | 95.12 | 592 (land_order_three) | 2-5 | 47.53 | 26.77 | 4.64 |
| DJI_0031.JPG | 1.000 | 96.49 | 592 (land_order_three) | 1-3 | 49.41 | 40.31 | 1.95 |
| DJI_0032.JPG | 0.875 | 113.4 | 592 (land_order_three) | 1-3 | 78.08 | 53.19 | 13.88 |
| DJI_0033.JPG | 0.725 | 102 | 592 (land_order_three) | 1-3 | 75.53 | 65.81 | 26.45 |
| DJI_0034.JPG | 0.975 | 102.2 | 248 (land_order_three) | 1-5 | 46.65 | 20.10 | 20.10 |
| DJI_0035.JPG | 0.800 | 95.5 | 592 (land_order_three) | 2-4 | 74.76 | 91.38 | 7.84 |
| DJI_0036.JPG | 0.650 | 113 | 248 (land_order_three) | 1-2 | 23.10 | 7.54 | 7.54 |
| DJI_0037.JPG | 0.950 | 120.8 | 700 (riverbank_two_way) | 1-2 | 18.08 | 57.22 | 20.52 |
| DJI_0038.JPG | 0.825 | 96.52 | 592 (land_order_three) | 1-1 | 135.76 | 133.87 | 35.60 |
| DJI_0039.JPG | 0.650 | 102.8 | 592 (land_order_three) | 1-1 | 143.62 | 146.71 | 48.39 |
| DJI_0040.JPG | 0.675 | 103.4 | 592 (land_order_three) | 1-2 | 161.76 | 160.08 | 61.74 |
