# Results: phase_06_descriptor

[Run index](../RUN_INDEX.md) | [Testing guide](../README.md) | [Phase code/config/contract](../../phase_06_descriptor/README.md)

New outputs: `runs/`, with a fresh folder per run. No historical results archive yet.

## Integral descriptor — 2026-10-16

[Current result](runs/run_20261016_102125_241657_integral_tau80/summary.md) ·
[R=80 overview](runs/run_20261016_102125_241657_integral_tau80/figures/overview_R80.png) ·
[Implementation report](../../phase_06_descriptor/docs/INTEGRAL_DESCRIPTOR.md).

21 existing CC medoids, convex hull no EDT, tau_s=80 px; two raw 64D integral
blocks form 128D. Compared R=40/80/120/160; start with R=80 ([0,20,40,60,80],
16 sectors): no zero vectors and 5/21 clipped disks. NPZ/JSON vectors, fields,
per-cell counts, provenance, figures and audits live together in the run.
No candidate generation or descriptor matching is performed.
