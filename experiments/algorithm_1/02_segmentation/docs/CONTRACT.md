# Phase 02 — Segmentation và fields Φ, g

Paper steps: **1**. Implementation-plan mapping: **B1 (fields/labels)**.

Input: RGB, segmentation parameters, observation domain Ω.

Output: Vegetation/water masks, labels, Φ, g và segmentation overlay.

Acceptance: Φ nằm trong [0,1], g không âm/hữu hạn; công thức field và scale được ghi rõ.

Algorithm 1 theo manuscript: **chưa triển khai**. Các task đã có là baseline/audit legacy, không phải chứng nhận compliance.

Các module sẽ triển khai trong experiment sau khi chốt contract: `code/segmentation.py`, `code/fields.py`.

## Production sources hiện tại

- [image_io.py](../../../../python/gvd_uav/image_io.py): `SegmentationParams; SegmentedImage; segment_rgb; excess_green`.

Production functions chỉ được liên kết ở đây, không sao chép hoặc tách thuật toán trong lần sắp xếp này.

## Fresh reference/query integration ? 2026-10-19

Lu?ng pixel g?i segmentation hi?n c? ??c l?p cho hai ?nh, gi? c?ng th?c Phi/g descriptor t??ng minh. Hai canopy-coverage xfail v?n c?n; kh?ng s?a production.

Xem [pipeline hi?n t?i](../../docs/END_TO_END_PIPELINE.md) v? [audit code/paper](../../docs/PIPELINE_CODE_AUDIT.md). C?c ghi nh?n l?ch s? ? tr?n gi? nguy?n.
