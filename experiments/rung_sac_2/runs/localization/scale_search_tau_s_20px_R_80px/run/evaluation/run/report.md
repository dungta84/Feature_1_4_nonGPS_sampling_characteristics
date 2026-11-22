# Rung Sac demo 2: 14 queries, compass yaw and a scale search, no GPS

Database `/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics/experiments/rung_sac_2/runs/database/run/tau_s_20px_R_80px` (98 vertices); tau_s = 20 px, R = 80 px, weights 1 / 0.5. Rotation: 360 - FlightYawDegree of each image. Scale multiples of the EXIF footprint (104.55 m wide): 0.65, 0.675, 0.7, 0.725, 0.75, 0.775, 0.8, 0.825, 0.85, 0.875, 0.9, 0.925, 0.95, 0.975, 1. Errors are horizontal distances in metres against the camera GPS.

## Estimated image centre

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 6/14 | 14/14 | 14/14 | 10.08 | 10.39 | 12.42 | 12.80 |
| Fixed 0.650 (sensitivity only) | 5/14 | 11/14 | 11/14 | inf | 12.62 | 131.05 | inf |
| Fixed 0.675 (sensitivity only) | 7/14 | 10/14 | 10/14 | inf | 11.28 | inf | inf |
| Fixed 0.700 (sensitivity only) | 6/14 | 10/14 | 10/14 | inf | 13.82 | inf | inf |
| Fixed 0.725 (sensitivity only) | 7/14 | 12/14 | 12/14 | inf | 10.64 | 59.10 | inf |
| Fixed 0.750 (sensitivity only) | 9/14 | 13/14 | 13/14 | 13.65 | 8.83 | 15.09 | 64.76 |
| Fixed 0.775 (sensitivity only) | 7/14 | 13/14 | 14/14 | 11.21 | 10.55 | 14.00 | 21.91 |
| Fixed 0.800 (sensitivity only) | 7/14 | 14/14 | 14/14 | 9.76 | 9.75 | 12.92 | 13.75 |
| Fixed 0.825 (sensitivity only) | 7/14 | 12/14 | 12/14 | 31.08 | 10.11 | 105.89 | 175.53 |
| Fixed 0.850 (sensitivity only) | 5/14 | 12/14 | 13/14 | 25.57 | 11.34 | 38.08 | 183.33 |
| Fixed 0.875 (sensitivity only) | 5/14 | 11/14 | 12/14 | 27.23 | 11.14 | 51.95 | 184.26 |
| Fixed 0.900 (sensitivity only) | 4/14 | 13/14 | 13/14 | 23.84 | 12.69 | 19.29 | 169.62 |
| Fixed 0.925 (sensitivity only) | 3/14 | 12/14 | 12/14 | 32.37 | 11.54 | 105.35 | 175.26 |
| Fixed 0.950 (sensitivity only) | 3/14 | 12/14 | 13/14 | 21.04 | 12.56 | 19.85 | 128.29 |
| Fixed 0.975 (sensitivity only) | 2/14 | 10/14 | 12/14 | 34.42 | 12.74 | 102.31 | 167.68 |
| Fixed 1.000 (sensitivity only) | 2/14 | 10/14 | 12/14 | 34.39 | 14.03 | 98.67 | 173.38 |

## Matched database vertex

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 5/14 | 9/14 | 14/14 | 14.92 | 16.75 | 23.26 | 40.28 |
| Fixed 0.650 (sensitivity only) | 8/14 | 9/14 | 11/14 | inf | 8.61 | 133.77 | inf |
| Fixed 0.675 (sensitivity only) | 5/14 | 8/14 | 10/14 | inf | 13.92 | inf | inf |
| Fixed 0.700 (sensitivity only) | 5/14 | 7/14 | 10/14 | inf | 19.40 | inf | inf |
| Fixed 0.725 (sensitivity only) | 4/14 | 8/14 | 12/14 | inf | 18.13 | 66.04 | inf |
| Fixed 0.750 (sensitivity only) | 5/14 | 9/14 | 13/14 | 17.92 | 16.80 | 30.93 | 58.05 |
| Fixed 0.775 (sensitivity only) | 3/14 | 7/14 | 14/14 | 18.63 | 19.39 | 30.03 | 33.12 |
| Fixed 0.800 (sensitivity only) | 3/14 | 9/14 | 14/14 | 15.64 | 16.79 | 25.23 | 28.98 |
| Fixed 0.825 (sensitivity only) | 4/14 | 9/14 | 12/14 | 34.89 | 15.65 | 117.27 | 157.79 |
| Fixed 0.850 (sensitivity only) | 0/14 | 6/14 | 13/14 | 32.79 | 20.15 | 41.60 | 163.52 |
| Fixed 0.875 (sensitivity only) | 1/14 | 6/14 | 12/14 | 34.72 | 21.23 | 60.86 | 163.52 |
| Fixed 0.900 (sensitivity only) | 2/14 | 5/14 | 13/14 | 29.93 | 20.15 | 37.04 | 152.79 |
| Fixed 0.925 (sensitivity only) | 3/14 | 6/14 | 12/14 | 38.25 | 20.04 | 115.74 | 163.99 |
| Fixed 0.950 (sensitivity only) | 4/14 | 8/14 | 13/14 | 27.82 | 18.88 | 39.74 | 148.08 |
| Fixed 0.975 (sensitivity only) | 2/14 | 4/14 | 12/14 | 43.00 | 27.32 | 117.24 | 163.52 |
| Fixed 1.000 (sensitivity only) | 0/14 | 3/14 | 12/14 | 41.71 | 23.01 | 115.74 | 163.52 |

## Per query

| Image | Chosen multiple | D_W | Matched vertex (type) | Medoids (min-max) | Centre error (m) | Vertex error (m) | Nearest DB vertex to GPS (m) |
|---|---:|---:|---|---:|---:|---:|---:|
| DJI_0027.JPG | 0.800 | 130.4 | 573 (land_order_three) | 6-26 | 8.66 | 18.39 | 8.03 |
| DJI_0028.JPG | 0.800 | 148.2 | 573 (land_order_three) | 5-22 | 10.30 | 15.12 | 4.33 |
| DJI_0029.JPG | 0.950 | 144.1 | 573 (land_order_three) | 5-24 | 11.64 | 21.37 | 4.56 |
| DJI_0030.JPG | 0.925 | 161.3 | 558 (land_order_three) | 4-21 | 8.70 | 40.28 | 4.64 |
| DJI_0031.JPG | 0.950 | 248.2 | 405 (land_order_three) | 3-18 | 10.57 | 19.98 | 1.95 |
| DJI_0032.JPG | 1.000 | 255 | 434 (land_order_three) | 3-15 | 12.80 | 24.07 | 1.36 |
| DJI_0033.JPG | 0.925 | 194.9 | 405 (land_order_three) | 0-10 | 12.63 | 7.49 | 7.10 |
| DJI_0034.JPG | 0.800 | 220.8 | 325 (land_order_three) | 0-10 | 10.48 | 20.26 | 3.74 |
| DJI_0035.JPG | 0.950 | 226.8 | 282 (land_order_three) | 0-11 | 10.79 | 1.54 | 1.54 |
| DJI_0036.JPG | 0.850 | 145.1 | 325 (land_order_three) | 5-27 | 11.93 | 20.05 | 1.20 |
| DJI_0037.JPG | 0.675 | 197.3 | 158 (land_order_three) | 7-28 | 8.60 | 5.20 | 5.20 |
| DJI_0038.JPG | 0.675 | 171.1 | 144 (land_order_three) | 7-40 | 7.40 | 10.08 | 3.61 |
| DJI_0039.JPG | 0.750 | 121.6 | 68 (land_order_three) | 6-38 | 8.07 | 3.01 | 3.01 |
| DJI_0040.JPG | 0.725 | 96.67 | 58 (land_order_three) | 7-37 | 8.49 | 1.98 | 1.98 |
