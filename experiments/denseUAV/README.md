# So sánh Feature 4 với DenseUAV trên Rừng Sác (2026-11-21)

**DenseUAV** ([Dai et al., IEEE TIP 2024](https://arxiv.org/abs/2201.09201); mã ở `/workspace/DenseUAV/DenseUAV`) định vị bằng truy xuất ảnh: mạng ViT-S biến ảnh drone và từng ô ảnh vệ tinh thành vector 512 chiều. Ô có cosine lớn nhất là vị trí. Mạng phải được huấn luyện.

**Feature 4** dùng descriptor 128D viết tay trên đỉnh Voronoi của tán cây và so bằng D_W. Không cần huấn luyện.

Cả hai đều xếp hạng ứng viên theo khoảng cách trong một không gian descriptor, nên được so ở **đầu ra**: xếp hạng ô gallery (R@K, SDM@K) và sai số vị trí tính bằng mét. Ground truth là **GPS camera trong EXIF** (quyết định của owner, 2026-11-21).

Phân tích chi tiết cách huấn luyện, cách dùng ảnh và so sánh với Feature 4 (2026-11-22): [ANALYSIS.md](ANALYSIS.md).

Mọi mã và output nằm trong thư mục này; mã của repo DenseUAV không bị sửa. Hình và bảng dùng tiếng Anh.

## 1. Tái lập DenseUAV trên tập test của chính nó

Không có checkpoint công bố dùng được: link OneDrive đã bị vô hiệu, Hugging Face chỉ có bộ dữ liệu, GitHub không có bản phát hành. Vì vậy mô hình được tự huấn luyện bằng cấu hình mặc định `train_test_local.sh`:
- ViT-S 224, SingleBranch, avg pool;
- loss CE + Weighted Soft Triplet + KL;
- 120 epoch, batch 16, lr 0,01;
- tập train gồm 10 trường đại học, 2256 lớp.

Huấn luyện mất 80 phút trên A100 ([run_train.sh](run_train.sh)). Chấm bằng `test.py`, `evaluate_gpu.py`, `evaluateDistance.py` của DenseUAV ([run_denseuav_test.sh](run_denseuav_test.sh)) trên tập test: 4 trường khác, 2331 ảnh query, 18 198 ô gallery.

| DenseUAV test (drone → satellite) | R@1 (%) | R@5 (%) | R@10 (%) | AP (%) | SDM@1 (%) | SDM@3 (%) | SDM@5 (%) | SDM@10 (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Paper, Table VII (final baseline) | 83.01 | — | — | — | 86.50 | 84.50 | 80.44 | 68.49 |
| Our training | 83.48 | 94.89 | 97.04 | 72.33 | 86.17 | 84.37 | 80.17 | 67.13 |

- Mô hình tự huấn luyện lệch bài báo dưới 1,4 điểm ở mọi chỉ số, nên dùng được làm đại diện cho DenseUAV.
- Phần tóm tắt (abstract) của bài ghi 83,05 % / 86,24 %, không khớp bảng nào; ở đây dùng Bảng VII.
- Trong `test/gallery_satellite/000009/` có thư mục Jupyter `.ipynb_checkpoints/`, làm `test.py` lỗi. Script đọc dữ liệu qua một bản xem bằng symlink bỏ thư mục ẩn, không sửa dữ liệu gốc.

## 2. Đưa Rừng Sác về định dạng DenseUAV ([export_dataset.py](export_dataset.py))

- **Ảnh query:** xoay về hướng Bắc bằng 360 − `FlightYawDegree` và đưa về 0,20 m/px theo vùng phủ EXIF. Đây là đúng hình học Feature 4 dùng ở bội số 1,00, nên hai phương pháp nhận cùng thông tin la bàn.
- **Gallery kiểm:** ô vuông hướng Bắc cạnh bằng vùng phủ EXIF (khoảng 105 m), lưới bước 10 m phủ toàn ảnh R, giữ ô có ≥ 40 % pixel hợp lệ.
  - Demo 2: 194 ô. Demo 1: 760 ô.
  - Phép kiểm trần trước khi matching: mọi ảnh có ô trong 15 m quanh GPS (tối đa 6,3 m ở demo 2, 6,7 m ở demo 1).
  - Lượt xuất đầu `runs/dataset/run` đặt tâm ô cách mép một nửa cạnh, nên 3/14 ảnh demo 2 không có ô gần GPS. Lượt này bị thay bằng `run_2`, trước khi chạy DenseUAV.
- **Tập học:** mỗi ảnh query là một lớp. Phía vệ tinh là ô cắt quanh GPS, cộng 8 ô lệch ngẫu nhiên tới ±10 m. GPS ở đây là nhãn huấn luyện.
- **Chia dữ liệu:** demo 1 (48 ảnh, khoảng 10,457–10,464° N) và demo 2 (14 ảnh, khoảng 10,474° N) cách nhau hơn 1 km. Học trên tập này thì kiểm trên tập kia. Không chia 10/4 trong demo 2, vì 14 ảnh chồng lên nhau gần hết nên vùng kiểm đã nằm trong vùng học.

## 3. Bốn biến thể DenseUAV ([run_finetune.sh](run_finetune.sh), [run_stage_b.sh](run_stage_b.sh))

| Variant | Starts from | Trained on | Settings (fixed before any test result) | Time |
|---|---|---|---|---:|
| Zero-shot | Section 1 model | — | — | — |
| Fine-tuned on demo 1 | Section 1 model | demo 1, 48 classes | lr 0.001, 120 epochs, batch 16 | 7 min |
| Trained on demo 1 only | ImageNet ViT-S | demo 1, 48 classes | lr 0.01, 120 epochs, batch 16 | 5 min |
| Fine-tuned on demo 2 | Section 1 model | demo 2, 14 classes | lr 0.001, 120 epochs, **batch 7** | 4 min |

**Lỗi đã gặp:** `train.py` của DenseUAV bỏ mọi batch nhỏ hơn batch size. Lượt đầu "fine-tuned on demo 2" dùng batch 16 với 14 lớp nên không học bước nào (loss luôn bằng 0) và trùng khít zero-shot. Lượt đó (`checkpoints/ft_demo2_from_baseline`, `localization/demo1_finetuned_demo2/run`, `evaluation/run_5`) không dùng. Lượt đúng dùng batch 7 = 14/2.

Thứ hạng của mọi biến thể được khoá SHA-256 ([run_features.sh](run_features.sh), `evaluate.py freeze`) trước khi đọc GPS. Feature 4 dùng lại hai lượt dò tỉ lệ đã khoá: `rung_sac_2/.../scale_search_tau_s_20px_R_80px/run` và `rung_sac_1/.../scale_search_tau_s_20px_R_80px/run`.

## 4. Kết quả ([evaluate.py](evaluate.py) `score`)

**Cách chấm:**
- Vị trí của DenseUAV là tâm ô top-1. Vị trí của Feature 4 là tâm ảnh ước lượng, và thêm một hàng "snapped" với tâm ô gần nhất để cùng độ phân giải ô.
- Một ô là đúng khi tâm của nó cách GPS ≤ 15 m (nửa bước lưới + 10 m, đặt trước khi chấm).
- SDM@K theo công thức DenseUAV: trọng số 1 − (i−1)/K, hệ số e^(−5000·d), d tính bằng độ.
- Xếp hạng của Feature 4 gồm 15 cặp tốt nhất ở 15 bội số, sắp theo D_W, mỗi cặp đổi sang ô gần tâm ước lượng nhất.

### Demo 2 (14 ảnh query, 194 ô): `runs/evaluation/run_4`

| Method | <= 10 m | <= 20 m | <= 50 m | Median (m) | P90 (m) | Max (m) | R@1 (%) | R@5 (%) | R@10 (%) | SDM@1 (%) | SDM@5 (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DenseUAV zero-shot | 3/14 | 6/14 | 10/14 | 21.53 | 75.59 | 91.93 | 28.6 | 71.4 | 78.6 | 37.4 | 36.8 |
| DenseUAV fine-tuned on demo 1 | 4/14 | 8/14 | 13/14 | 16.23 | 33.11 | 86.68 | 42.9 | 92.9 | 92.9 | 46.3 | 49.3 |
| DenseUAV trained on demo 1 only | 1/14 | 4/14 | 13/14 | 35.00 | 42.75 | 67.23 | 14.3 | 35.7 | 50.0 | 30.0 | 31.0 |
| **Feature 4 (estimated centre)** | **6/14** | **14/14** | **14/14** | **10.39** | **12.42** | **12.80** | **92.9** | **100.0** | **100.0** | **64.4** | **47.4** |
| Feature 4, snapped to nearest tile | 9/14 | 14/14 | 14/14 | 9.48 | 14.28 | 16.97 | 92.9 | 100.0 | 100.0 | 64.4 | 47.4 |
| Ceiling (tiles ranked by true distance) | 14/14 | 14/14 | 14/14 | 4.69 | 5.44 | 6.27 | 100.0 | 100.0 | 100.0 | 82.3 | 72.7 |
| Chance (random ranking) | | | | | | | 3.5 | 16.6 | 30.7 | | |

### Demo 1 (48 ảnh query, 760 ô): `runs/evaluation/run_6`

| Method | <= 10 m | <= 20 m | <= 50 m | Median (m) | P90 (m) | Max (m) | R@1 (%) | R@5 (%) | R@10 (%) | SDM@1 (%) | SDM@5 (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DenseUAV zero-shot | 1/48 | 2/48 | 6/48 | 336.74 | 635.77 | 710.47 | 4.2 | 12.5 | 31.2 | 5.4 | 6.0 |
| DenseUAV fine-tuned on demo 2 | 6/48 | 11/48 | 15/48 | 164.74 | 390.64 | 506.50 | 18.8 | 45.8 | 62.5 | 17.4 | 15.2 |
| **Feature 4 (estimated centre)** | **45/48** | **48/48** | **48/48** | **5.33** | **8.87** | **10.92** | **95.8** | **100.0** | **100.0** | **74.4** | **44.6** |
| Feature 4, snapped to nearest tile | 41/48 | 48/48 | 48/48 | 6.44 | 11.52 | 15.21 | 95.8 | 100.0 | 100.0 | 74.4 | 44.6 |
| Ceiling (tiles ranked by true distance) | 48/48 | 48/48 | 48/48 | 3.91 | 5.59 | 6.67 | 100.0 | 100.0 | 100.0 | 84.1 | 72.9 |
| Chance (random ranking) | | | | | | | 0.9 | 4.5 | 8.8 | | |

Bảng đầy đủ (mean, R@3, SDM@3/10) và sai số từng ảnh nằm trong `report.md` của mỗi lượt đánh giá.

### Nhận xét

- **Feature 4 vượt mọi biến thể DenseUAV ở cả hai tập**, dù không học gì trên rừng ngập mặn: R@1 92,9 % so với tốt nhất 42,9 % ở demo 2, và 95,8 % so với 18,8 % ở demo 1.
- **DenseUAV zero-shot hỏng khi đổi miền dữ liệu.** Mô hình đạt 83 % R@1 trên đô thị Trung Quốc, chỉ còn 28,6 % ở demo 2 và 4,2 % ở demo 1, gần mức ngẫu nhiên 0,9 %. Demo 1 là dải rừng đồng nhất dài 760 m, nhiều ô trông giống nhau, nên khó hơn demo 2 vốn có sông làm mốc.
- **Học thêm trên Rừng Sác giúp nhưng không đủ.** Fine-tune demo 1 nâng R@1 ở demo 2 từ 28,6 % lên 42,9 % và R@5 lên 92,9 %. Fine-tune demo 2 nâng R@1 ở demo 1 từ 4,2 % lên 18,8 %. Mỗi tập chỉ có 14–48 vị trí để học.
- **Học trên DenseUAV trước là cần thiết.** Chỉ học trên demo 1 từ ViT ImageNet cho R@1 14,3 %, kém cả zero-shot. 48 ảnh không đủ cho một mạng 22 triệu tham số.
- **Ở cấp mét, Feature 4 ổn định hơn nhiều.** Max 12,8 m ở demo 2 và 10,9 m ở demo 1, trong khi DenseUAV có ca sai 87–710 m. Lý do: Feature 4 dựa vào cấu trúc hình học của tán cây, còn DenseUAV dựa vào vẻ ngoài tổng thể của cả ô.
- **SDM@K của Feature 4 giảm nhanh hơn theo K**, ví dụ ở demo 1 SDM@5 là 44,6 % so với SDM@1 74,4 %. Xếp hạng của Feature 4 chỉ có tối đa 15 ứng viên khác nhau và các hạng sau thường là ô xa. Chỉ số chính cho định vị là R@1 và sai số mét.

### Chi phí

| | DenseUAV | Feature 4 |
|---|---|---|
| Training | 80 min (A100) on 6768 + 13 536 images, plus 4–7 min per Rung Sac fine-tune | none |
| Online, demo 2 | 4 s for 14 queries + 194 tiles (A100, one scale) | 631 s for 14 queries (CPU, 8 processes, 15 scales) |
| Online, demo 1 | 9 s for 48 queries + 760 tiles | 2235 s for 48 queries (CPU, 8 processes) |
| What the UAV carries | 90 MB network weights + one 512-D vector per tile | 128-D descriptors of the database vertices (152 KB for demo 2) |
| Needs labelled training data from the area | for good results, yes | no |

Hai bên chạy trên phần cứng khác nhau (GPU so với CPU), và Feature 4 thử 15 tỉ lệ còn DenseUAV chỉ một, nên thời gian không so trực tiếp được. Phần lớn thời gian của Feature 4 là phân đoạn tán cây và tìm đỉnh Voronoi trên ảnh query.

## 5. Giới hạn

- Mỗi bộ dữ liệu chỉ có một chuyến bay; ảnh R nhiều khả năng được ghép từ chính các ảnh query. Điều này có lợi cho cả hai phương pháp.
- Demo 2 chỉ có 14 ảnh query, mỗi ảnh chiếm 7 %.
- Sai số so với GPS chứa độ lệch GPS–ảnh R: khoảng 9 m ở demo 2, và xu hướng −2,4 m mỗi 100 m ở demo 1 ([rung_sac_1](../rung_sac_1/README.md)). Độ lệch này chung cho mọi phương pháp, nên hàng trần cũng không về 0.
- DenseUAV được cho kích thước ô bằng vùng phủ EXIF (khoảng 1,25 lần vùng phủ thật, vì Feature 4 thường chọn bội số khoảng 0,80) và chỉ một tỉ lệ. Feature 4 dò 15 tỉ lệ. Chưa thử DenseUAV với nhiều kích thước ô.
- DenseUAV là mô hình tự huấn luyện (lệch bài báo dưới 1,4 điểm), không phải checkpoint của tác giả.
- Fine-tune chỉ chạy một cấu hình, đặt trước. Chưa dò lr, số epoch hay tăng cường dữ liệu, vì chỉ có hai tập và cả hai đều dùng để kiểm.

## 6. Lệnh chạy

```bash
# 0. One-time: PyTorch env /workspace/DenseUAV/.venv (torch 2.1.2 cu118, timm 0.6.13), DenseUAV.zip extracted in place
B=experiments/denseUAV
bash $B/run_train.sh baseline                     # Stage A, detached (writes /workspace/DenseUAV/DenseUAV/checkpoints/baseline)
bash $B/run_denseuav_test.sh baseline             # DenseUAV test split -> runs/denseuav_test/baseline/run*
. /workspace/Feature4/.tools/activate.sh
python -B -m experiments.denseUAV.export_dataset                                          # demo 1 -> demo 2
python -B -m experiments.denseUAV.export_dataset --config $B/configs/export_reverse.json  # demo 2 -> demo 1
bash $B/run_stage_b.sh baseline                   # the four variants, frozen rankings, both evaluations
python -B -m pytest -q -p no:cacheprovider --basetemp=$TMPDIR/pytest_denseuav $B/tests
```

Output (Git bỏ qua) dưới `runs/`:
- `dataset/run_2` (demo 1 → demo 2) và `dataset/demo2_to_demo1/run`;
- `denseuav_test/baseline/run`;
- `localization/<variant>/run*/`, gồm `inference/` (`pytorch_result_1.mat`, `rankings.csv`, `inference_time.txt`) và `prediction_manifest.json`;
- `evaluation/run_4` (demo 2) và `evaluation/run_6` (demo 1);
- `logs/`.

`evaluation/run`, `run_2`, `run_3` là các lượt kiểm bộ chấm trên Feature 4 và kiểm trần; `run_5` là lượt lỗi batch đã nêu ở mục 3. Checkpoint DenseUAV nằm ở `/workspace/DenseUAV/DenseUAV/checkpoints/` (do `train.py` quy định).
