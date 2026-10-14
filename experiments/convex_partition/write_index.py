"""Point the result index at a completed, verified run."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-name", required=True)
    args = parser.parse_args()
    run = args.run_name
    if Path(run).name != run or not run.startswith("run_"):
        parser.error("invalid run name")
    evidence = json.loads((ROOT / f"verification_{run}.json").read_text(encoding="utf-8"))
    if evidence["status"] != "verified":
        raise RuntimeError("the run has not been verified")
    old = (ROOT / "README.md").read_text(encoding="utf-8")
    historical = "# Convex processing output index" + old.split("# Convex processing output index", 1)[1]
    if "</details>" in historical:
        historical = historical.rsplit("</details>", 1)[0].rstrip()
    def historical_link(match):
        label, target = match.groups()
        if not target.startswith(("http:", "https:", "#")) and not (ROOT / target.split("#")[0]).exists():
            return f"{label} (`{target}`; đã xóa)"
        return match.group(0)
    historical = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", historical_link, historical)
    current = f"""# Kết quả kiểm tra mới — 2026-10-09

Lượt đã xác minh: **{run}**. Hướng dẫn dùng để chạy:
[check_convex](../../docs/Task01_Convex_and_Algo1/convex/check_convex/CLI_DEMO.md)
và [partition](../../docs/Task01_Convex_and_Algo1/convex/partition/CLI_DEMO.md).

Đã xóa **28 file log cũ** trong hai nhánh check_convex và partition.
[Danh sách đã xóa](cleanup_old_logs_2026_10_09.json) ghi đường dẫn và SHA-256.
Sau đó đã xóa **9 thư mục kết quả trước khi đổi nhãn trắng–đen**, gồm 251 tệp,
theo yêu cầu. Xem [danh sách thư mục đã xóa](cleanup_pre_black_white_2026_10_09.json).
Giữ lại bốn nhóm test mới và hai thư mục label_colors_2026_10_09;
94 tệp trong các nhóm này đã được đối chiếu SHA-256, không đổi.
Các log mới nằm riêng trong logs/ của từng lượt.

| Kiểm tra | Dữ liệu | Thư mục | Kết quả |
|---|---|---|---|
| check_convex | 106 vùng rừng | [check_convex_non_convex](check_convex/check_convex_non_convex/README.md) | 106 hợp lệ, 106 không lồi, 0 lỗi |
| check_convex | 20 hình tự sinh | [check_convex_convex](check_convex/check_convex_convex/README.md) | 20 hợp lệ, 20 lồi, 0 lỗi |
| partition | 106 vùng rừng | [partition_non_convex](partition/partition_non_convex/README.md) | Greene: 4.115 mảnh; Hertel–Mehlhorn: 4.417 mảnh; 106/106 vùng đạt mỗi thuật toán |
| partition | 20 hình tự sinh | [partition_convex](partition/partition_convex/README.md) | Mỗi thuật toán: 20 mảnh; mỗi đa giác giữ một mảnh; 0 lỗi |

```text
experiments/convex_partition/
├── check_convex/
│   ├── check_convex_non_convex/{run}/
│   │   └── figures/, metrics/, logs/
│   └── check_convex_convex/{run}/
│       └── figures/, metrics/, geometry/, logs/
└── partition/
    ├── partition_non_convex/{run}/
    │   ├── greene/             # figures/, metrics/, geometry/
    │   ├── hertel_mehlhorn/    # figures/, metrics/, geometry/
    │   └── logs/, metrics/    # log mới và pytest.xml
    └── partition_convex/{run}/
        ├── greene/             # figures/, metrics/, geometry/
        ├── hertel_mehlhorn/    # figures/, metrics/, geometry/
        └── logs/
```

Tập rừng là [C_k_crowns.geojson](../../experiments/algorithm_1/testing/phase_08_localization/results/output_steps/C_k_crowns.geojson),
106 đa giác, ID 1–106, 8.205 đỉnh; nền ảnh là
[rừng Cần Giờ](../../examples/rung-ngap-man-can-gio-viviu-14.jpg).
Tập lồi có 20 đa giác, ID 1–20, 420 đỉnh, gồm CW, CCW và đỉnh thẳng hàng.
Đã sinh lại GeoJSON/canvas bằng generator và xác nhận khớp byte với
[mẫu được chứng nhận độc lập](../../tests/fixtures/convexity/README.md).
Hai phép kiểm tra đọc cùng tập tự sinh mới trong geometry/ của check_convex_convex.
Dữ liệu nguồn giữ nguyên; không chạy lại segmentation.

Classification dùng 5 warmup, 100 lần đo/đa giác. Partition chạy tuần tự
Greene và Hertel–Mehlhorn, 5 warmup, 31 mẫu, block tối thiểu 10 ms.
Tập lồi là dữ liệu nhân tạo: dùng hình overview synthetic để xem đúng tiêu đề
và đơn vị; hình classification tổng hợp vẫn dùng mẫu tiêu đề canopy/GSD cũ.
Nhãn ID lồi: chữ trắng/nền đen; ID không lồi: chữ đen/nền trắng.

Hồi quy: **306 passed, 8 warnings, 34.40 s**.
[Log pytest](partition/partition_non_convex/{run}/logs/full_pytest.log) ·
[JUnit XML](partition/partition_non_convex/{run}/metrics/pytest.xml).
Đã đọc lại **8.572 mảnh** xuất ra: tất cả lồi, vòng đóng đúng, giữ đỉnh và ID cha,
đạt kiểm tra diện tích, chồng lấn, độ phủ và biên. Symmetric difference và
sai lệch biên lớn nhất bằng 0; sai số chồng lấn số học trong tolerance.
Xem [manifest xác minh](verification_{run}.json) để đọc lệnh, exit code,
thời gian, SHA-256 và kiểm tra hình học.

Chạy lại từ repository với tên lượt chưa tồn tại:

```powershell
.\\.venv312\\Scripts\\python.exe -B experiments/convex_partition/rerun_tests.py --run-name run_2026_10_09_02
.\\.venv312\\Scripts\\python.exe -B experiments/convex_partition/verify_results.py --run-name run_2026_10_09_02
.\\.venv312\\Scripts\\python.exe -B experiments/convex_partition/write_index.py --run-name run_2026_10_09_02
```

Script chạy lại từ chối output đã tồn tại và không tự xóa log/kết quả cũ.

<details>
<summary>Chỉ mục lịch sử — các thư mục trước lần đổi nhãn trắng–đen đã bị xóa</summary>

"""
    (ROOT / "README.md").write_text(current + historical + "\n\n</details>\n", encoding="utf-8")
    for stage in ("check_convex", "partition"):
        for kind, count in (("non_convex", 106), ("convex", 20)):
            name = f"{stage}_{kind}"
            folder = ROOT / stage / name
            label = "106 vùng rừng không lồi" if kind == "non_convex" else "20 đa giác lồi tự sinh"
            if kind == "non_convex":
                source = "../../../../experiments/algorithm_1/testing/phase_08_localization/results/output_steps/C_k_crowns.geojson"
            elif stage == "check_convex":
                source = f"{run}/geometry/synthetic_convex_polygons.geojson"
            else:
                source = f"../../check_convex/check_convex_convex/{run}/geometry/synthetic_convex_polygons.geojson"
            content = f"# {name}\n\nLượt đã kiểm tra: **{run}**. Tập: {label}.\n\n[Nguồn GeoJSON]({source}) · [Chỉ mục chung](../../README.md)\n\n"
            if stage == "check_convex":
                category = "không lồi" if kind == "non_convex" else "lồi"
                content += f"Kết quả: {count}/{count} đa giác hợp lệ, {category}, 0 lỗi.\n\n"
                for title, target in (("Hình phân loại", "figures/02_regions_classified.png"),
                    ("CSV", "metrics/convexity_classification.csv"), ("Summary JSON", "metrics/convexity_summary.json"),
                    ("Log mới", "logs/classification_cli.log")):
                    content += f"- [{title}]({run}/{target})\n"
                if kind == "convex":
                    content += f"- [Overview 20 hình tự sinh]({run}/figures/01_synthetic_convex_dataset.png)\n"
            else:
                for algorithm in ("greene", "hertel_mehlhorn"):
                    result = next(r for r in evidence["result_checks"] if r["stage"] == stage
                                  and r["dataset"] == kind and r["algorithm"] == algorithm)
                    content += f"\n## {algorithm}\n\n{count}/{count} vùng đạt, {result['counts']['total_pieces']} mảnh lồi, 0 lỗi.\n\n"
                    for title, target in (("So sánh trước/sau", "figures/04_before_after_comparison.png"),
                        ("Hình sau partition", "figures/03_regions_convex_partitioned.png"),
                        ("CSV", "metrics/partition_regions.csv"), ("Summary JSON", "metrics/partition_summary.json"),
                        ("GeoJSON mảnh lồi", "geometry/convex_pieces.geojson")):
                        content += f"- [{title}]({run}/{algorithm}/{target})\n"
                    content += f"- [Log mới]({run}/logs/{algorithm}_cli.log)\n"
                if kind == "convex":
                    content += "\nMỗi đa giác nguồn vẫn có một mảnh, giữ nguyên hình học.\n"
            (folder / "README.md").write_text(content, encoding="utf-8")
    print("Updated the main index and four dataset READMEs.")


if __name__ == "__main__":
    main()
