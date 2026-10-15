# Code — phase 06

Xem [contract](../docs/CONTRACT.md) và [config](../configs/phase.json).

`bins.py`: local polar coordinates, ring/sector/cell assignment, full raster labels,
and independent partition validation.

`run_partition_preview.py`: load retained tau_60px candidates and source RGB,
select 1–3 preview IDs or all retained candidates with `--all-candidates`, save
per-candidate overlays, labels, cell metadata, reports and a combined overview.
See [usage and limitations](../README.md).

`integral_blocks.py` and `descriptor.py` remain unimplemented. No descriptor
weights, field integrals or matching are calculated by the partition preview.
