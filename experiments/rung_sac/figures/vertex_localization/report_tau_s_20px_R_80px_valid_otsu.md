# Rung Sac: 48 queries localized on 275 image R vertices

Database `experiments\rung_sac\runs\database\tau_s_20px_R_80px_valid_otsu\run`; tau_s = 20 px, R = 80 px, weights 1 / 0.5. Errors are horizontal distances in metres. Median offset between camera GPS and registered centre: 4.9 m.

## All 48 queries

| Position | Scored against | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Min (m) | Max (m) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| First pipeline (EXIF scale, 4 rotations), matched vertex | camera GPS | 1/48 | 4/48 | 12/48 | 236.97 | 200.26 | 545.43 | 8.2 (DJI_0288) | 699.5 (DJI_0328) |
| First pipeline (EXIF scale, 4 rotations), matched vertex | registered image centre | 0/48 | 3/48 | 12/48 | 234.53 | 197.47 | 539.08 | 12.2 (DJI_0286) | 692.4 (DJI_0328) |
| Calibrated query, matched vertex | camera GPS | 11/48 | 25/48 | 47/48 | 26.09 | 19.44 | 26.60 | 2.5 (DJI_0299) | 426.0 (DJI_0311) |
| Calibrated query, matched vertex | registered image centre | 9/48 | 27/48 | 47/48 | 25.74 | 18.91 | 25.64 | 3.5 (DJI_0289) | 426.5 (DJI_0311) |
| Calibrated query, estimated image centre | camera GPS | 45/48 | 47/48 | 47/48 | 14.04 | 5.17 | 9.39 | 0.3 (DJI_0314) | 435.1 (DJI_0311) |
| Calibrated query, estimated image centre | registered image centre | 47/48 | 47/48 | 47/48 | 9.88 | 0.68 | 1.70 | 0.0 (DJI_0292) | 435.6 (DJI_0311) |

## Queries not used for calibration

| Position | Scored against | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Min (m) | Max (m) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| First pipeline (EXIF scale, 4 rotations), matched vertex | camera GPS | 1/40 | 4/40 | 11/40 | 228.47 | 190.71 | 544.59 | 8.2 (DJI_0288) | 699.5 (DJI_0328) |
| First pipeline (EXIF scale, 4 rotations), matched vertex | registered image centre | 0/40 | 3/40 | 11/40 | 226.30 | 193.56 | 536.99 | 12.2 (DJI_0286) | 692.4 (DJI_0328) |
| Calibrated query, matched vertex | camera GPS | 10/40 | 20/40 | 39/40 | 27.64 | 19.83 | 26.01 | 2.5 (DJI_0299) | 426.0 (DJI_0311) |
| Calibrated query, matched vertex | registered image centre | 7/40 | 21/40 | 39/40 | 27.74 | 19.77 | 25.63 | 3.5 (DJI_0289) | 426.5 (DJI_0311) |
| Calibrated query, estimated image centre | camera GPS | 38/40 | 39/40 | 39/40 | 15.90 | 5.17 | 9.34 | 1.0 (DJI_0315) | 435.1 (DJI_0311) |
| Calibrated query, estimated image centre | registered image centre | 39/40 | 39/40 | 39/40 | 11.68 | 0.67 | 2.04 | 0.0 (DJI_0292) | 435.6 (DJI_0311) |
