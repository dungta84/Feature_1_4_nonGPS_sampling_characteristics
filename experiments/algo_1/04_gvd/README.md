# Phase 04 — Generalized Voronoi

2026-10-18: [Reusable phases 01-07, tau/R sweeps and configurable crop](../docs/REUSABLE_PIPELINE.md).

> **Phase 04: Generalized Voronoi.** Xem [contract](docs/CONTRACT.md), [code](code/), [config](configs/phase.json) và [phase index](../README.md). Algorithm 1 chưa được triển khai; script hiện có là baseline legacy.

Mỗi lượt mới vào `../testing/phase_04_gvd/runs/<run_id>/`; không ghi đè archive.

## Tô màu GVD và làm rõ candidate (2026-10-14)

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_04_gvd.code.plot_lab_hull_edt --source experiments/algorithm_1/testing/phase_05_candidates/runs/run_20261014_222936_729740_lab_hull_edt
```

Script dùng C_k cuối cùng và 173 candidates đã kiểm tra từ lượt Lab/Otsu → hull → EDT.
Màu nền là nearest-set ownership lấy mẫu khoảng 4 px để hiển thị; đường cyan là bisector
từ CGAL, chấm đỏ viền trắng là candidate. Không thay geometry hoặc tính lại candidate.
Lượt `run_20261014_223525_799297_colored_gvd` đã chạy thành công và kiểm tra hình trực quan.

Thứ tự engineering phases: **03 tạo C_k → 04 dựng GVD → 05 lấy/kiểm tra candidate**.
Lượt thử trước gọi GVD rồi candidate trong cùng script; chưa xuất riêng hình Phase 04.
Số phase của repo khác số dòng/bước trong manuscript Algorithm 1.

Kh?o s?t kho?ng c?ch/overlap ri?ng: [EDT/BFS/overlap](../../overlap_resolution/README.md). Legacy validation xuy?n nhi?u phase: [run_voronoi_consistency.py](../phase_08_localization/code/run_voronoi_consistency.py). Native backend: [generalized_voronoi_engine.cpp](../../../cpp/generalized_voronoi_engine.cpp).
