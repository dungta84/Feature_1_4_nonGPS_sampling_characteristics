# Phase 01 — Input và tọa độ

Paper steps: **Chuẩn bị offline/query, trước Algorithm 1**. Implementation-plan mapping: **B0**.

Input: Ảnh reference/query, nguồn ảnh, GSD hoặc tọa độ pixel, crop parameters.

Output: RGB chuẩn hóa, image metadata, query PNG và ground-truth JSON riêng.

Acceptance: Khai báo kích thước/kênh màu, gốc tọa độ, chiều y và đơn vị; không suy ra GPS từ crop.

Algorithm 1 theo manuscript: **chưa triển khai**. Các task đã có là baseline/audit legacy, không phải chứng nhận compliance.

Các module sẽ triển khai trong experiment sau khi chốt contract: `code/prepare_input.py`.

## Production sources hiện tại

- [image_io.py](../../../../python/gvd_uav/image_io.py): `load_rgb; generate_query`.
- [data_types.py](../../../../python/gvd_uav/data_types.py): `GeoRaster.pixel_to_world`.
- [reference_map.py](../../../../python/gvd_uav/reference_map.py): `DroneParams.gsd`.

Production functions chỉ được liên kết ở đây, không sao chép hoặc tách thuật toán trong lần sắp xếp này.

## Fresh reference/query integration ? 2026-10-19

RGB reference/query v? crop gi?a ?nh/crop ch? ??nh ?? t?ch h?p trong run_end_to_end. Offset/GT kh?ng ?i v?o query inference.

Xem [pipeline hi?n t?i](../../docs/END_TO_END_PIPELINE.md) v? [audit code/paper](../../docs/PIPELINE_CODE_AUDIT.md). C?c ghi nh?n l?ch s? ? tr?n gi? nguy?n.
