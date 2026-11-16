# Rung Sac: 48 queries localized on 217 image R vertices

Database `experiments\algo_1\testing\06_descriptor\runs\trials\rung_sac\tau_s_20px_R_80px\run`; tau_s = 20 px, R = 80 px, weights 1 / 0.5. Errors are horizontal distances in metres. Median offset between camera GPS and registered centre: 4.9 m.

## All 48 queries

| Position | Scored against | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Min (m) | Max (m) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| First pipeline (EXIF scale, 4 rotations), matched vertex | camera GPS | 1/48 | 6/48 | 16/48 | 155.29 | 95.23 | 399.48 | 5.7 (DJI_0287) | 499.1 (DJI_0288) |
| First pipeline (EXIF scale, 4 rotations), matched vertex | registered image centre | 0/48 | 6/48 | 17/48 | 153.43 | 97.89 | 392.68 | 11.1 (DJI_0304) | 491.3 (DJI_0288) |
| Calibrated query, matched vertex | camera GPS | 6/48 | 26/48 | 44/48 | 43.33 | 19.26 | 28.67 | 2.5 (DJI_0299) | 726.5 (DJI_0329) |
| Calibrated query, matched vertex | registered image centre | 6/48 | 29/48 | 44/48 | 42.38 | 17.42 | 25.98 | 7.4 (DJI_0299) | 718.8 (DJI_0329) |
| Calibrated query, estimated image centre | camera GPS | 40/48 | 44/48 | 45/48 | 31.92 | 5.43 | 12.86 | 0.3 (DJI_0316) | 736.8 (DJI_0329) |
| Calibrated query, estimated image centre | registered image centre | 43/48 | 44/48 | 45/48 | 28.14 | 1.19 | 6.76 | 0.1 (DJI_0301) | 729.1 (DJI_0329) |

## Queries not used for calibration

| Position | Scored against | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Min (m) | Max (m) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| First pipeline (EXIF scale, 4 rotations), matched vertex | camera GPS | 1/40 | 5/40 | 14/40 | 152.95 | 94.58 | 399.48 | 5.7 (DJI_0287) | 499.1 (DJI_0288) |
| First pipeline (EXIF scale, 4 rotations), matched vertex | registered image centre | 0/40 | 6/40 | 14/40 | 150.76 | 95.96 | 392.61 | 11.1 (DJI_0304) | 491.3 (DJI_0288) |
| Calibrated query, matched vertex | camera GPS | 6/40 | 22/40 | 37/40 | 47.39 | 19.26 | 28.51 | 2.5 (DJI_0299) | 726.5 (DJI_0329) |
| Calibrated query, matched vertex | registered image centre | 6/40 | 24/40 | 37/40 | 46.36 | 16.70 | 25.94 | 7.4 (DJI_0299) | 718.8 (DJI_0329) |
| Calibrated query, estimated image centre | camera GPS | 35/40 | 37/40 | 37/40 | 36.28 | 5.51 | 10.40 | 0.3 (DJI_0316) | 736.8 (DJI_0329) |
| Calibrated query, estimated image centre | registered image centre | 36/40 | 37/40 | 37/40 | 32.51 | 1.19 | 4.99 | 0.1 (DJI_0301) | 729.1 (DJI_0329) |
