# Phase 03 — Compact sets C_k

2026-10-18: [Reusable phases 01-07, tau/R sweeps and configurable crop](../docs/REUSABLE_PIPELINE.md).

2026-10-14: [Phase 01-03 validation report](../testing/docs/PHASE_01_03_VALIDATION.md) and
[reproducible line-1 audit](code/validate_phase_01_03.py). Components pass all
three input contracts; crowns have a documented canopy-coverage failure.

New Phase 01-03 validation outputs and regression source are kept in
[`../testing/`](../testing/README.md), alongside this phase. All phase outputs are now centralized under `testing/<phase>/`.

> **Phase 03: Compact sets C_k.** Xem [contract](docs/CONTRACT.md), [code](code/), [config](configs/phase.json) và [phase index](../README.md). Algorithm 1 chưa được triển khai; script hiện có là baseline legacy.

Mỗi lượt mới vào `../testing/phase_03_compact_sets/runs/<run_id>/`; không ghi đè archive.

C?c nh?nh kh?o s?t ri?ng ???c d?ng ? phase n?y: [Convex Hull / RDP](../../trials/polygon_boundary_preprocessing/docs/README.md), [convex classification / partition](../../trials/convex_partition/README.md). C?c package n?y gi? v? tr? ri?ng; partition kh?ng ph?i b??c b?t bu?c c?a Algorithm 1. Audit g?c n?m trong [runs/run_20261011_114057_5157](../testing/phase_03_compact_sets/runs/trials/segmentation_comparison/sources/baseline); `code/audit_compact_sets.py` l? b?n source l?y t? log g?c v? ??i sang output l??t m?i.
