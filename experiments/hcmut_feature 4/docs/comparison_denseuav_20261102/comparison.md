# HCMUT V2, 112 queries: Feature 4 vs DenseUAV

Success counts use all 112 queries (Feature 4 failures = miss). Mean/median/P90/max for Feature 4 are over finite predictions only.
Feature 4 error = matched reference vertex vs provisional camera GPS (proxy, not image-centre error). DenseUAV numbers as supplied by the owner.

| Method | Success@10m | Success@20m | Success@50m | Mean (m) | Median (m) | P90 (m) | Max (m) | Failures |
|---|---|---|---|---|---|---|---|---|
| DenseUAV (owner-supplied) | 45.54% (51/112) | 82.14% (92/112) | 91.96% (103/112) | 31.46 | 10.89 | 30.22 | 431.36 | - |
| Feature 4, R=tau_s=80 px, unfiltered | 0.89% (1/112) | 1.79% (2/112) | 8.04% (9/112) | 197.45 | 174.09 | 369.71 | 620.31 | 5 |
| Feature 4, R=tau_s=80 px, drop-zero | 0.89% (1/112) | 1.79% (2/112) | 8.04% (9/112) | 193.52 | 168.17 | 366.92 | 620.31 | 1 |
| Feature 4, R=tau_s=20 px, drop-zero | 0.00% (0/112) | 0.00% (0/112) | 3.57% (4/112) | 242.61 | 228.76 | 420.91 | 624.80 | 2 |

Runs: Feature 4, R=tau_s=80 px, unfiltered: m3_evaluation/run_4ccc0e4afe; Feature 4, R=tau_s=80 px, drop-zero: m3_evaluation/run_7eea32efad; Feature 4, R=tau_s=20 px, drop-zero: m3_evaluation/run_accb9cd3ac
