# Rung Sac demo 2: reference databases

Image R `Rung_Sac_demo_2.png`, working grid 1108 x 844 px at 0.2 m/px, 460,419 valid pixels.
Canopy Otsu threshold 15.96 (valid pixels without the river; valid-pixel Otsu 9.64), 379 canopy hulls. River interior 57,694 px (core 20 px, shore band 10 px).

Raw order-three vertices 697, removed in the river interior 37, land kept 660, river-bank vertices added 15 (from 478 bank pixels).
Clustering: each type separately.

| tau_s (px) | R (px) | R (m) | Supported land | Supported bank | Database land | Database bank | Database total |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 40 | 8 | 497 | 14 | 110 | 13 | 123 |
| 40 | 40 | 8 | 497 | 14 | 7 | 10 | 17 |
| 80 | 40 | 8 | 497 | 14 | 2 | 5 | 7 |
| 20 | 60 | 12 | 429 | 13 | 102 | 12 | 114 |
| 40 | 60 | 12 | 429 | 13 | 7 | 9 | 16 |
| 80 | 60 | 12 | 429 | 13 | 2 | 5 | 7 |
| 20 | 80 | 16 | 364 | 12 | 87 | 11 | 98 |
| 40 | 80 | 16 | 364 | 12 | 7 | 8 | 15 |
| 80 | 80 | 16 | 364 | 12 | 2 | 5 | 7 |
