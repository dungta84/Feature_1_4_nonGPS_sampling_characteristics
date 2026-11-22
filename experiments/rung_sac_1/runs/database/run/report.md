# Rung Sac demo 1: reference database

Image R `Rung_Sac_demo.png`, working grid 1159 x 3798 px at 0.2 m/px.
White NoData outside the alpha mask 2,808,114 px (63.8 % of the grid); white pixels inside the alpha mask (all RGB >= 245) 0 px. Usable pixels 1,593,768.
Lab Otsu: whole image with white 6.94 (not used), usable pixels 12.99, used for the canopy 12.99 (usable pixels without the river); 2398 canopy hulls.
River: disabled_no_river (0 wide cores), interior 0 px (core 20 px, shore band 10 px).

Raw order-three vertices 4625, removed in the river interior 0, land kept 4625, river-bank vertices added 0 (from 0 bank pixels).
Clustering: each type separately.

| tau_s (px) | R (px) | R (m) | Supported land | Supported bank | Database land | Database bank | Database total |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 80 | 16 | 2686 | 0 | 275 | 0 | 275 |
