# Code — phase 07

Xem [contract](../docs/CONTRACT.md) và [config](../configs/phase.json).

The controlled database/query runner prepares inputs. Since 2026-10-19,
`weighted_matching.rank_candidates` also implements exhaustive ranking,
Top-k, global argmin and exact-tie/empty diagnostics. It is called by the
[Phase 08 pixel-localization runner](../../phase_08_localization/docs/SINGLE_CROP_LOCALIZATION.md).

Implemented 2026-10-18: `reference_database.py`, `query_crop.py`,
`run_single_crop.py`, and the explicit-weight `weighted_matching.py` interface.
See the [Phase 07 guide](../README.md) for commands, validation and limitations.
