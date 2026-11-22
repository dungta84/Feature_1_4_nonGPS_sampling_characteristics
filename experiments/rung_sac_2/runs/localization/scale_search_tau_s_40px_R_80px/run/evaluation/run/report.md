# Rung Sac demo 2: 14 queries, compass yaw and a scale search, no GPS

Database `/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics/experiments/rung_sac_2/runs/database/run/tau_s_40px_R_80px` (15 vertices); tau_s = 40 px, R = 80 px, weights 1 / 0.5. Rotation: 360 - FlightYawDegree of each image. Scale multiples of the EXIF footprint (104.55 m wide): 0.65, 0.675, 0.7, 0.725, 0.75, 0.775, 0.8, 0.825, 0.85, 0.875, 0.9, 0.925, 0.95, 0.975, 1. Errors are horizontal distances in metres against the camera GPS.

## Estimated image centre

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 3/14 | 6/14 | 12/14 | 40.70 | 28.00 | 112.60 | 172.59 |
| Fixed 0.650 (sensitivity only) | 3/14 | 6/14 | 13/14 | inf | 22.55 | 36.30 | inf |
| Fixed 0.675 (sensitivity only) | 3/14 | 6/14 | 11/14 | inf | 22.87 | inf | inf |
| Fixed 0.700 (sensitivity only) | 3/14 | 6/14 | 11/14 | inf | 25.49 | inf | inf |
| Fixed 0.725 (sensitivity only) | 0/14 | 2/14 | 10/14 | inf | 28.32 | 156.80 | inf |
| Fixed 0.750 (sensitivity only) | 2/14 | 5/14 | 12/14 | 39.52 | 23.08 | 110.23 | 162.92 |
| Fixed 0.775 (sensitivity only) | 2/14 | 3/14 | 11/14 | 51.09 | 24.70 | 157.36 | 181.58 |
| Fixed 0.800 (sensitivity only) | 4/14 | 8/14 | 12/14 | 36.09 | 12.77 | 110.16 | 182.05 |
| Fixed 0.825 (sensitivity only) | 3/14 | 5/14 | 12/14 | 42.01 | 29.26 | 115.94 | 162.18 |
| Fixed 0.850 (sensitivity only) | 4/14 | 5/14 | 12/14 | 39.23 | 25.52 | 114.13 | 161.91 |
| Fixed 0.875 (sensitivity only) | 4/14 | 7/14 | 12/14 | 41.55 | 23.16 | 117.58 | 183.32 |
| Fixed 0.900 (sensitivity only) | 4/14 | 4/14 | 11/14 | 51.06 | 31.55 | 147.36 | 183.79 |
| Fixed 0.925 (sensitivity only) | 4/14 | 5/14 | 12/14 | 40.33 | 22.00 | 117.46 | 178.71 |
| Fixed 0.950 (sensitivity only) | 4/14 | 6/14 | 12/14 | 42.17 | 28.92 | 116.30 | 184.58 |
| Fixed 0.975 (sensitivity only) | 5/14 | 7/14 | 12/14 | 36.93 | 18.27 | 113.06 | 172.34 |
| Fixed 1.000 (sensitivity only) | 5/14 | 8/14 | 12/14 | 36.93 | 14.60 | 118.70 | 172.59 |

## Matched database vertex

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 1/14 | 5/14 | 11/14 | 41.69 | 26.03 | 107.28 | 169.48 |
| Fixed 0.650 (sensitivity only) | 2/14 | 7/14 | 13/14 | inf | 20.92 | 34.93 | inf |
| Fixed 0.675 (sensitivity only) | 1/14 | 6/14 | 11/14 | inf | 26.54 | inf | inf |
| Fixed 0.700 (sensitivity only) | 1/14 | 6/14 | 11/14 | inf | 26.54 | inf | inf |
| Fixed 0.725 (sensitivity only) | 1/14 | 5/14 | 10/14 | inf | 27.67 | 158.07 | inf |
| Fixed 0.750 (sensitivity only) | 1/14 | 7/14 | 12/14 | 38.03 | 21.72 | 103.42 | 155.99 |
| Fixed 0.775 (sensitivity only) | 1/14 | 6/14 | 11/14 | 49.24 | 26.54 | 148.63 | 169.48 |
| Fixed 0.800 (sensitivity only) | 2/14 | 7/14 | 12/14 | 37.16 | 21.50 | 100.33 | 169.48 |
| Fixed 0.825 (sensitivity only) | 1/14 | 5/14 | 12/14 | 39.95 | 25.98 | 103.42 | 169.48 |
| Fixed 0.850 (sensitivity only) | 2/14 | 7/14 | 12/14 | 37.97 | 21.72 | 103.42 | 169.48 |
| Fixed 0.875 (sensitivity only) | 2/14 | 8/14 | 12/14 | 36.62 | 18.57 | 100.33 | 169.48 |
| Fixed 0.900 (sensitivity only) | 1/14 | 5/14 | 11/14 | 49.19 | 25.98 | 148.63 | 169.48 |
| Fixed 0.925 (sensitivity only) | 1/14 | 5/14 | 12/14 | 40.99 | 27.13 | 103.42 | 169.48 |
| Fixed 0.950 (sensitivity only) | 1/14 | 5/14 | 11/14 | 42.71 | 27.16 | 107.28 | 169.48 |
| Fixed 0.975 (sensitivity only) | 1/14 | 5/14 | 12/14 | 41.38 | 26.56 | 104.66 | 169.48 |
| Fixed 1.000 (sensitivity only) | 1/14 | 5/14 | 12/14 | 42.00 | 26.56 | 104.66 | 169.48 |

## Per query

| Image | Chosen multiple | D_W | Matched vertex (type) | Medoids (min-max) | Centre error (m) | Vertex error (m) | Nearest DB vertex to GPS (m) |
|---|---:|---:|---|---:|---:|---:|---:|
| DJI_0027.JPG | 1.000 | 274.3 | 43 (land_order_three) | 1-9 | 172.59 | 169.48 | 12.56 |
| DJI_0028.JPG | 0.975 | 243.8 | 527 (land_order_three) | 2-7 | 6.29 | 26.61 | 6.41 |
| DJI_0029.JPG | 0.825 | 156.3 | 527 (land_order_three) | 3-12 | 9.95 | 23.85 | 8.03 |
| DJI_0030.JPG | 0.800 | 277.4 | 43 (land_order_three) | 2-12 | 144.05 | 131.45 | 4.64 |
| DJI_0031.JPG | 0.950 | 349.8 | 284 (land_order_three) | 2-10 | 39.20 | 50.87 | 7.40 |
| DJI_0032.JPG | 0.775 | 319.9 | 284 (land_order_three) | 2-9 | 31.67 | 38.02 | 15.49 |
| DJI_0033.JPG | 0.750 | 296.4 | 284 (land_order_three) | 0-8 | 30.77 | 25.45 | 25.45 |
| DJI_0034.JPG | 0.750 | 299.3 | 284 (land_order_three) | 0-7 | 0.84 | 12.80 | 12.80 |
| DJI_0035.JPG | 0.925 | 231.5 | 284 (land_order_three) | 0-7 | 12.35 | 2.86 | 2.86 |
| DJI_0036.JPG | 0.975 | 226.3 | 284 (land_order_three) | 1-11 | 12.64 | 14.33 | 14.33 |
| DJI_0037.JPG | 0.675 | 323.2 | 284 (land_order_three) | 3-9 | 25.23 | 27.71 | 27.71 |
| DJI_0038.JPG | 0.975 | 245.2 | 43 (land_order_three) | 1-6 | 31.66 | 27.64 | 27.64 |
| DJI_0039.JPG | 0.950 | 259.4 | 43 (land_order_three) | 1-5 | 39.17 | 18.00 | 18.00 |
| DJI_0040.JPG | 0.700 | 268.9 | 43 (land_order_three) | 1-4 | 13.46 | 14.65 | 14.65 |
