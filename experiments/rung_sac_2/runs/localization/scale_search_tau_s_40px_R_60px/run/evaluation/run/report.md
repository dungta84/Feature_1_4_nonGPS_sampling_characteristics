# Rung Sac demo 2: 14 queries, compass yaw and a scale search, no GPS

Database `/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics/experiments/rung_sac_2/runs/database/run/tau_s_40px_R_60px` (16 vertices); tau_s = 40 px, R = 60 px, weights 1 / 0.5. Rotation: 360 - FlightYawDegree of each image. Scale multiples of the EXIF footprint (104.55 m wide): 0.65, 0.675, 0.7, 0.725, 0.75, 0.775, 0.8, 0.825, 0.85, 0.875, 0.9, 0.925, 0.95, 0.975, 1. Errors are horizontal distances in metres against the camera GPS.

## Estimated image centre

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 2/14 | 9/14 | 12/14 | 35.26 | 14.48 | 113.22 | 149.32 |
| Fixed 0.650 (sensitivity only) | 2/14 | 4/14 | 8/14 | inf | 32.19 | 166.44 | inf |
| Fixed 0.675 (sensitivity only) | 1/14 | 2/14 | 10/14 | inf | 24.79 | 155.46 | inf |
| Fixed 0.700 (sensitivity only) | 3/14 | 4/14 | 11/14 | inf | 24.66 | 140.89 | inf |
| Fixed 0.725 (sensitivity only) | 3/14 | 5/14 | 12/14 | 38.64 | 24.50 | 108.13 | 149.32 |
| Fixed 0.750 (sensitivity only) | 2/14 | 4/14 | 12/14 | 40.25 | 25.49 | 101.30 | 159.88 |
| Fixed 0.775 (sensitivity only) | 2/14 | 6/14 | 12/14 | 40.63 | 21.89 | 118.32 | 159.69 |
| Fixed 0.800 (sensitivity only) | 5/14 | 10/14 | 13/14 | 24.75 | 11.87 | 34.02 | 163.34 |
| Fixed 0.825 (sensitivity only) | 3/14 | 5/14 | 10/14 | 53.02 | 28.16 | 141.73 | 182.71 |
| Fixed 0.850 (sensitivity only) | 6/14 | 6/14 | 11/14 | 42.38 | 24.49 | 122.00 | 176.46 |
| Fixed 0.875 (sensitivity only) | 5/14 | 6/14 | 11/14 | 45.49 | 28.14 | 142.50 | 159.12 |
| Fixed 0.900 (sensitivity only) | 5/14 | 7/14 | 11/14 | 44.44 | 21.30 | 139.82 | 167.86 |
| Fixed 0.925 (sensitivity only) | 3/14 | 7/14 | 10/14 | 55.76 | 19.56 | 163.47 | 187.88 |
| Fixed 0.950 (sensitivity only) | 4/14 | 6/14 | 10/14 | 54.61 | 25.62 | 157.67 | 180.35 |
| Fixed 0.975 (sensitivity only) | 6/14 | 8/14 | 12/14 | 30.21 | 15.06 | 97.94 | 131.38 |
| Fixed 1.000 (sensitivity only) | 6/14 | 7/14 | 12/14 | 37.60 | 19.97 | 103.39 | 163.52 |

## Matched database vertex

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 1/14 | 4/14 | 11/14 | 44.72 | 29.84 | 112.01 | 163.99 |
| Fixed 0.650 (sensitivity only) | 2/14 | 4/14 | 8/14 | inf | 35.53 | 160.05 | inf |
| Fixed 0.675 (sensitivity only) | 2/14 | 3/14 | 10/14 | inf | 35.53 | 160.05 | inf |
| Fixed 0.700 (sensitivity only) | 1/14 | 5/14 | 11/14 | inf | 29.15 | 147.09 | inf |
| Fixed 0.725 (sensitivity only) | 1/14 | 5/14 | 12/14 | 42.05 | 29.15 | 108.21 | 163.99 |
| Fixed 0.750 (sensitivity only) | 1/14 | 5/14 | 12/14 | 42.37 | 28.40 | 108.88 | 163.99 |
| Fixed 0.775 (sensitivity only) | 1/14 | 4/14 | 12/14 | 43.97 | 28.40 | 117.77 | 163.99 |
| Fixed 0.800 (sensitivity only) | 1/14 | 5/14 | 13/14 | 34.43 | 27.11 | 38.23 | 163.99 |
| Fixed 0.825 (sensitivity only) | 1/14 | 2/14 | 9/14 | 58.21 | 35.53 | 142.14 | 163.99 |
| Fixed 0.850 (sensitivity only) | 1/14 | 3/14 | 10/14 | 48.44 | 30.29 | 121.42 | 150.86 |
| Fixed 0.875 (sensitivity only) | 1/14 | 3/14 | 10/14 | 54.22 | 31.80 | 147.09 | 163.99 |
| Fixed 0.900 (sensitivity only) | 1/14 | 2/14 | 10/14 | 56.80 | 35.53 | 147.09 | 163.99 |
| Fixed 0.925 (sensitivity only) | 2/14 | 4/14 | 10/14 | 57.93 | 35.53 | 147.09 | 163.99 |
| Fixed 0.950 (sensitivity only) | 1/14 | 3/14 | 10/14 | 58.87 | 31.80 | 147.09 | 163.99 |
| Fixed 0.975 (sensitivity only) | 1/14 | 4/14 | 11/14 | 43.98 | 31.80 | 112.01 | 150.86 |
| Fixed 1.000 (sensitivity only) | 1/14 | 3/14 | 12/14 | 45.41 | 30.29 | 117.69 | 163.99 |

## Per query

| Image | Chosen multiple | D_W | Matched vertex (type) | Medoids (min-max) | Centre error (m) | Vertex error (m) | Nearest DB vertex to GPS (m) |
|---|---:|---:|---|---:|---:|---:|---:|
| DJI_0027.JPG | 0.700 | 116.8 | 558 (land_order_three) | 1-12 | 24.28 | 30.59 | 9.12 |
| DJI_0028.JPG | 0.775 | 134.6 | 558 (land_order_three) | 3-11 | 11.46 | 29.10 | 6.82 |
| DJI_0029.JPG | 0.650 | 125.2 | 558 (land_order_three) | 4-14 | 16.32 | 33.05 | 8.03 |
| DJI_0030.JPG | 0.800 | 114.6 | 558 (land_order_three) | 4-15 | 11.42 | 40.28 | 4.64 |
| DJI_0031.JPG | 0.975 | 137.5 | 558 (land_order_three) | 3-13 | 17.48 | 50.69 | 7.40 |
| DJI_0032.JPG | 1.000 | 192.3 | 284 (land_order_three) | 3-13 | 41.34 | 38.02 | 15.49 |
| DJI_0033.JPG | 0.975 | 200.6 | 284 (land_order_three) | 1-9 | 25.73 | 25.45 | 25.45 |
| DJI_0034.JPG | 1.000 | 180.7 | 284 (land_order_three) | 0-9 | 5.96 | 12.80 | 12.80 |
| DJI_0035.JPG | 0.925 | 138.6 | 284 (land_order_three) | 1-10 | 12.35 | 2.86 | 2.86 |
| DJI_0036.JPG | 0.975 | 118.7 | 284 (land_order_three) | 1-10 | 12.64 | 14.33 | 14.33 |
| DJI_0037.JPG | 0.800 | 215.1 | 284 (land_order_three) | 5-10 | 8.83 | 27.71 | 27.71 |
| DJI_0038.JPG | 0.950 | 145.4 | 558 (land_order_three) | 1-5 | 144.02 | 138.29 | 27.10 |
| DJI_0039.JPG | 0.800 | 121.3 | 82 (land_order_three) | 2-6 | 12.46 | 18.90 | 18.90 |
| DJI_0040.JPG | 0.725 | 133.9 | 558 (land_order_three) | 1-6 | 149.32 | 163.99 | 17.79 |
