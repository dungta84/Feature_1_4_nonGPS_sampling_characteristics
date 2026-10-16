# Results: phase_05_candidates

[Run index](../RUN_INDEX.md) | [Testing guide](../README.md) | [Phase code/config/contract](../../phase_05_candidates/README.md)

New outputs: `runs/`, with a fresh folder per run. No historical results archive yet.

## Kết quả nên mở

| Nội dung | Run / báo cáo |
|---|---|
| **Hiện tại: convex hull, bỏ EDT, chỉ sinh 171 candidate thô** | [Raw-only no-EDT](runs/trials/run_20261015_094735_784843_hull_distance_no_edt/summary.md) |
| Baseline có EDT: 173 candidate CGAL | [Lab + hull + EDT](runs/trials/run_20261014_222936_729740_lab_hull_edt/summary.md) |
| Lọc CC + medoid trên baseline EDT | [CC comparison](runs/trials/run_20261014_224719_348455_candidate_clustering/summary.md) |
| Lọc NMS trên baseline EDT | [NMS comparison](runs/trials/run_20261015_091928_189797_spatial_nms/summary.md) |

Lượt 09:40 chỉ chẩn đoán CGAL từ chối hull giao nhau. Lượt 09:43 là draft cũ
có thêm NMS ngoài yêu cầu, không dùng làm kết quả hiện tại.

## Dọn nội dung trùng — 2026-10-15

Đã bỏ **10 file trùng SHA-256**, tổng **1.096.299 byte**, khỏi draft 09:43;
bản đầy đủ được giữ trong run raw-only 09:47. [Manifest](DEDUPLICATION_20261015.json)
ghi từng file đã bỏ, bản giữ lại, hash và kích thước.

File riêng của draft cũ được giữ làm lịch sử; [bảng chuyển tới bản canonical](DEDUPLICATION_20261015.json)
giúp tìm các artifact trùng đã bỏ. Không xóa file khác nội dung hoặc các baseline
có mục đích riêng. Các bản sao input/validation trong baseline và run hiện tại
được giữ để bảo toàn cấu trúc, provenance và các kiểm tra hash lịch sử.

## Approved flow - 2026-10-16

[Flow and outputs](../docs/APPROVED_FLOW.md) | [Manifest](../APPROVED_FLOW.json).

Only `run_20261016_105021_979654_approved_flow` is outside trials.
New experiments default to fresh `runs/trials/` folders; historical Phase 08 outputs are in `results/trials/`. Earlier dated sections above describe history.
