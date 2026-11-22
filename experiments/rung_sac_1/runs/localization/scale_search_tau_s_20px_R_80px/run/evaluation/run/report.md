# Rung Sac demo 1: 48 queries, compass yaw and a scale search, no GPS

Database `/workspace/Feature4/Feature_1_4_nonGPS_sampling_characteristics/experiments/rung_sac_1/runs/database/run/tau_s_20px_R_80px` (275 vertices); tau_s = 20 px, R = 80 px, weights 1 / 0.5. Rotation: 360 - FlightYawDegree of each image. Scale multiples of the EXIF footprint (104.85 m wide): 0.65, 0.675, 0.7, 0.725, 0.75, 0.775, 0.8, 0.825, 0.85, 0.875, 0.9, 0.925, 0.95, 0.975, 1. Errors are horizontal distances in metres against the camera GPS.

## Estimated image centre

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 45/48 | 48/48 | 48/48 | 5.32 | 5.33 | 8.87 | 10.92 |
| Fixed 0.650 (sensitivity only) | 20/48 | 24/48 | 27/48 | 150.75 | 21.88 | 449.66 | 727.82 |
| Fixed 0.675 (sensitivity only) | 31/48 | 34/48 | 35/48 | 73.35 | 7.15 | 199.56 | 727.85 |
| Fixed 0.700 (sensitivity only) | 39/48 | 41/48 | 44/48 | 36.24 | 6.64 | 37.89 | 725.98 |
| Fixed 0.725 (sensitivity only) | 37/48 | 39/48 | 39/48 | 57.26 | 6.80 | 179.60 | 737.68 |
| Fixed 0.750 (sensitivity only) | 42/48 | 43/48 | 43/48 | 38.94 | 5.63 | 55.40 | 561.30 |
| Fixed 0.775 (sensitivity only) | 38/48 | 42/48 | 42/48 | 33.42 | 6.26 | 59.47 | 453.65 |
| Fixed 0.800 (sensitivity only) | 43/48 | 45/48 | 45/48 | 12.17 | 5.48 | 10.11 | 215.06 |
| Fixed 0.825 (sensitivity only) | 42/48 | 46/48 | 47/48 | 10.01 | 6.23 | 10.62 | 162.26 |
| Fixed 0.850 (sensitivity only) | 42/48 | 45/48 | 46/48 | 30.35 | 5.38 | 10.10 | 656.37 |
| Fixed 0.875 (sensitivity only) | 41/48 | 45/48 | 46/48 | 16.90 | 5.80 | 10.77 | 357.95 |
| Fixed 0.900 (sensitivity only) | 34/48 | 40/48 | 41/48 | 40.56 | 6.49 | 120.90 | 357.33 |
| Fixed 0.925 (sensitivity only) | 39/48 | 43/48 | 43/48 | 27.03 | 6.87 | 29.57 | 564.15 |
| Fixed 0.950 (sensitivity only) | 34/48 | 39/48 | 41/48 | 50.77 | 7.30 | 144.14 | 549.61 |
| Fixed 0.975 (sensitivity only) | 26/48 | 33/48 | 34/48 | 64.04 | 9.80 | 162.55 | 559.77 |
| Fixed 1.000 (sensitivity only) | 19/48 | 22/48 | 27/48 | 146.55 | 34.07 | 518.78 | 601.73 |

## Matched database vertex

| Scale | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Search over all multiples (smallest D_W)** | 12/48 | 27/48 | 48/48 | 16.74 | 17.02 | 25.77 | 30.49 |
| Fixed 0.650 (sensitivity only) | 3/48 | 19/48 | 26/48 | 155.57 | 31.20 | 441.48 | 718.44 |
| Fixed 0.675 (sensitivity only) | 10/48 | 21/48 | 36/48 | 80.07 | 22.43 | 209.24 | 718.44 |
| Fixed 0.700 (sensitivity only) | 5/48 | 24/48 | 43/48 | 46.90 | 19.98 | 42.16 | 718.44 |
| Fixed 0.725 (sensitivity only) | 9/48 | 17/48 | 39/48 | 67.73 | 23.12 | 181.16 | 727.66 |
| Fixed 0.750 (sensitivity only) | 10/48 | 21/48 | 43/48 | 50.40 | 22.80 | 62.58 | 566.37 |
| Fixed 0.775 (sensitivity only) | 8/48 | 20/48 | 43/48 | 45.06 | 20.81 | 60.17 | 444.56 |
| Fixed 0.800 (sensitivity only) | 6/48 | 23/48 | 46/48 | 24.50 | 20.54 | 29.12 | 209.26 |
| Fixed 0.825 (sensitivity only) | 6/48 | 20/48 | 46/48 | 23.28 | 21.91 | 29.12 | 158.91 |
| Fixed 0.850 (sensitivity only) | 10/48 | 27/48 | 45/48 | 41.77 | 19.42 | 26.83 | 673.57 |
| Fixed 0.875 (sensitivity only) | 8/48 | 24/48 | 45/48 | 28.24 | 19.97 | 29.95 | 344.36 |
| Fixed 0.900 (sensitivity only) | 5/48 | 17/48 | 40/48 | 49.93 | 22.49 | 104.32 | 344.36 |
| Fixed 0.925 (sensitivity only) | 4/48 | 20/48 | 43/48 | 39.20 | 22.83 | 50.07 | 548.09 |
| Fixed 0.950 (sensitivity only) | 4/48 | 17/48 | 40/48 | 60.85 | 23.39 | 143.47 | 547.77 |
| Fixed 0.975 (sensitivity only) | 3/48 | 16/48 | 33/48 | 73.27 | 24.38 | 177.75 | 550.89 |
| Fixed 1.000 (sensitivity only) | 2/48 | 12/48 | 26/48 | 154.04 | 38.40 | 508.98 | 607.75 |

## Per query

| Image | Chosen multiple | D_W | Matched vertex (type) | Medoids (min-max) | Centre error (m) | Vertex error (m) | Nearest DB vertex to GPS (m) |
|---|---:|---:|---|---:|---:|---:|---:|
| DJI_0282.JPG | 0.775 | 115.3 | 269 (land_order_three) | 3-32 | 10.92 | 14.77 | 13.21 |
| DJI_0283.JPG | 0.825 | 75.23 | 344 (land_order_three) | 8-31 | 10.56 | 5.53 | 5.53 |
| DJI_0284.JPG | 0.800 | 118 | 391 (land_order_three) | 8-32 | 10.74 | 16.60 | 5.62 |
| DJI_0285.JPG | 0.775 | 87.12 | 391 (land_order_three) | 4-35 | 9.42 | 7.19 | 7.19 |
| DJI_0286.JPG | 0.825 | 117.5 | 755 (land_order_three) | 8-27 | 9.17 | 11.05 | 7.83 |
| DJI_0287.JPG | 0.775 | 166.1 | 199 (land_order_three) | 8-32 | 8.20 | 25.95 | 6.83 |
| DJI_0288.JPG | 0.750 | 126 | 409 (land_order_three) | 7-32 | 8.29 | 15.93 | 6.80 |
| DJI_0289.JPG | 0.800 | 112.2 | 815 (land_order_three) | 5-26 | 7.87 | 4.11 | 4.11 |
| DJI_0290.JPG | 0.825 | 128.4 | 697 (land_order_three) | 9-30 | 8.00 | 9.35 | 5.74 |
| DJI_0291.JPG | 0.825 | 144.7 | 1201 (land_order_three) | 6-22 | 6.27 | 14.18 | 5.09 |
| DJI_0292.JPG | 0.825 | 130.1 | 576 (land_order_three) | 7-35 | 7.09 | 30.49 | 4.73 |
| DJI_0293.JPG | 0.800 | 132 | 576 (land_order_three) | 7-30 | 7.08 | 23.91 | 7.12 |
| DJI_0294.JPG | 0.750 | 148.4 | 663 (land_order_three) | 4-38 | 7.02 | 22.82 | 9.61 |
| DJI_0295.JPG | 0.825 | 169.9 | 1857 (land_order_three) | 4-33 | 6.56 | 17.43 | 2.91 |
| DJI_0296.JPG | 0.800 | 124.8 | 998 (land_order_three) | 5-32 | 6.58 | 23.84 | 2.54 |
| DJI_0297.JPG | 0.775 | 116.9 | 804 (land_order_three) | 7-26 | 6.17 | 25.52 | 5.30 |
| DJI_0298.JPG | 0.775 | 122.9 | 1056 (land_order_three) | 11-32 | 6.35 | 19.37 | 9.40 |
| DJI_0299.JPG | 0.800 | 134.4 | 1758 (land_order_three) | 9-37 | 5.09 | 2.53 | 2.53 |
| DJI_0300.JPG | 0.800 | 105 | 2206 (land_order_three) | 8-31 | 4.32 | 20.81 | 10.56 |
| DJI_0301.JPG | 0.825 | 136.8 | 2564 (land_order_three) | 6-41 | 3.47 | 25.65 | 9.30 |
| DJI_0302.JPG | 0.825 | 143.2 | 2333 (land_order_three) | 4-28 | 3.68 | 14.44 | 9.91 |
| DJI_0303.JPG | 0.800 | 156.1 | 2719 (land_order_three) | 7-42 | 2.78 | 25.08 | 7.13 |
| DJI_0304.JPG | 0.825 | 133.6 | 1966 (land_order_three) | 5-28 | 2.85 | 20.03 | 5.95 |
| DJI_0305.JPG | 0.775 | 117.2 | 1533 (land_order_three) | 5-33 | 4.12 | 25.69 | 7.97 |
| DJI_0306.JPG | 0.800 | 112.7 | 2846 (land_order_three) | 7-35 | 2.45 | 16.18 | 8.61 |
| DJI_0307.JPG | 0.775 | 118.6 | 2167 (land_order_three) | 8-37 | 2.46 | 11.34 | 5.40 |
| DJI_0308.JPG | 0.850 | 138.6 | 3150 (land_order_three) | 6-31 | 3.42 | 22.44 | 6.31 |
| DJI_0309.JPG | 0.800 | 152 | 1867 (land_order_three) | 4-31 | 2.55 | 27.98 | 5.90 |
| DJI_0310.JPG | 0.825 | 156.7 | 3458 (land_order_three) | 4-31 | 2.38 | 25.32 | 5.55 |
| DJI_0311.JPG | 0.750 | 168.8 | 3458 (land_order_three) | 5-23 | 0.45 | 20.57 | 10.44 |
| DJI_0312.JPG | 0.775 | 91.3 | 2873 (land_order_three) | 3-20 | 1.26 | 2.19 | 2.19 |
| DJI_0313.JPG | 0.700 | 139.6 | 2722 (land_order_three) | 4-25 | 2.90 | 14.73 | 1.25 |
| DJI_0314.JPG | 0.725 | 135.3 | 2981 (land_order_three) | 4-30 | 2.09 | 5.50 | 5.50 |
| DJI_0315.JPG | 0.800 | 120 | 2928 (land_order_three) | 6-37 | 1.31 | 9.88 | 5.72 |
| DJI_0316.JPG | 0.750 | 168.9 | 3564 (land_order_three) | 5-37 | 1.97 | 14.02 | 5.73 |
| DJI_0317.JPG | 0.775 | 120 | 3371 (land_order_three) | 6-27 | 1.95 | 3.67 | 3.67 |
| DJI_0318.JPG | 0.750 | 144.1 | 2718 (land_order_three) | 8-33 | 3.18 | 26.55 | 14.83 |
| DJI_0319.JPG | 0.800 | 200 | 4190 (land_order_three) | 4-33 | 3.07 | 25.36 | 7.67 |
| DJI_0320.JPG | 0.850 | 181.4 | 4160 (land_order_three) | 6-26 | 5.34 | 20.68 | 13.13 |
| DJI_0321.JPG | 0.900 | 159.5 | 4294 (land_order_three) | 4-26 | 6.40 | 25.54 | 3.23 |
| DJI_0322.JPG | 0.775 | 79.49 | 3893 (land_order_three) | 7-30 | 4.17 | 8.23 | 8.12 |
| DJI_0323.JPG | 0.800 | 98.16 | 3897 (land_order_three) | 10-37 | 4.92 | 1.15 | 1.15 |
| DJI_0324.JPG | 0.800 | 159.4 | 3854 (land_order_three) | 6-25 | 5.33 | 10.25 | 8.13 |
| DJI_0325.JPG | 0.750 | 128 | 3654 (land_order_three) | 8-32 | 5.37 | 17.72 | 2.60 |
| DJI_0326.JPG | 0.800 | 113.7 | 3983 (land_order_three) | 9-32 | 6.22 | 11.97 | 7.17 |
| DJI_0327.JPG | 0.775 | 168.5 | 4422 (land_order_three) | 5-23 | 7.89 | 24.18 | 9.27 |
| DJI_0328.JPG | 0.725 | 129.1 | 4127 (land_order_three) | 5-24 | 6.98 | 6.83 | 4.14 |
| DJI_0329.JPG | 0.775 | 186 | 4490 (land_order_three) | 4-43 | 8.74 | 28.86 | 11.85 |
