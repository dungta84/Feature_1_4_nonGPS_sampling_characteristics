# Phân tích các lượt chạy ngày 2026-11-21: DenseUAV so với Feature 4 trên Rừng Sác

Viết ngày 2026-11-22. Tài liệu này tổng hợp mọi output của ngày 2026-11-21 cho ba thư mục:
- [`rung_sac_2`](../rung_sac_2/README.md): demo 2, 14 ảnh query, 9 cặp (τ_s, R);
- [`rung_sac_1`](../rung_sac_1/README.md): demo 1, 48 ảnh query trên Linux, chẩn đoán xu hướng GPS;
- `denseUAV` (thư mục này, [README](README.md)): DenseUAV tự huấn luyện, so với Feature 4 trên hai tập trên.

Tài liệu trả lời bốn câu hỏi:
1. Dữ liệu Rừng Sác được đưa về dạng của DenseUAV như thế nào để so được với Feature 4?
2. Mỗi phương pháp được huấn luyện (hoặc xây database) ra sao?
3. Mỗi phương pháp dùng ảnh nào, ở bước nào?
4. Kết quả của hai bên khác nhau thế nào, và vì sao?

Mọi số liệu lấy từ các lượt đã khoá SHA-256 và đã chấm. Không chạy lại suy luận nào để viết tài liệu này. Hình mới chỉ vẽ lại từ các lượt đó ([report_figures.py](report_figures.py) → `runs/report/run/`). Thuật ngữ:
- **ảnh query**: ảnh DJI cần định vị;
- **ảnh R**: ảnh orthomosaic tham chiếu lớn;
- **ô gallery** (tile): ô vuông cắt từ ảnh R làm ứng viên cho DenseUAV.

## 1. Tóm tắt

| Test set | Best DenseUAV variant | R@1 DenseUAV | R@1 Feature 4 | Median error DenseUAV (m) | Median error Feature 4 (m) | Max error DenseUAV (m) | Max error Feature 4 (m) |
|---|---|---:|---:|---:|---:|---:|---:|
| Demo 2 (14 query images, 194 tiles) | fine-tuned on demo 1 | 42.9 % | **92.9 %** | 16.23 | **10.39** | 86.68 | **12.80** |
| Demo 1 (48 query images, 760 tiles) | fine-tuned on demo 2 | 18.8 % | **95.8 %** | 164.74 | **5.33** | 506.50 | **10.92** |

- Feature 4 không học gì trên rừng ngập mặn, nhưng vượt mọi biến thể DenseUAV trên cả hai tập.
- DenseUAV (83 % R@1 trên tập test của chính nó) gần như mất hết khi chuyển sang rừng ngập mặn.
- Fine-tune trên tập Rừng Sác còn lại giúp được một phần nhưng không đủ.
- Sai số so với GPS của Feature 4 phần lớn là sai số hệ thống giữa GPS camera và georeference ảnh R:
  - demo 2 lệch khoảng 9 m;
  - demo 1 có xu hướng −2,42 m mỗi 100 m.

  Hàng "Ceiling" (xếp ô theo khoảng cách thật) cũng không về 0.

## 2. Ba bộ dữ liệu

| | DenseUAV (urban, China) | Rung Sac demo 1 | Rung Sac demo 2 |
|---|---|---|---|
| Query images | 2331 test drone images (+ 6768 train) | 48 DJI images DJI_0282–0329 | 14 DJI images DJI_0027–0040 |
| Reference | 18 198 test satellite tiles (+ 13 536 train) | image R `Rung_Sac_demo.png`, narrow strip 1159 × 3798 px at 0.20 m/px, 63.8 % NoData | image R `Rung_Sac_demo_2.png`, 1108 × 844 px at 0.20 m/px, a river crosses it |
| Terrain | campuses, buildings, roads | homogeneous mangrove canopy, about 760 m long | mangrove canopy + river |
| Ground truth | per-tile labels and GPS | camera GPS in EXIF | camera GPS in EXIF |

Demo 1 (khoảng 10,457–10,464° N) và demo 2 (khoảng 10,474° N) cách nhau hơn 1 km. Vì vậy, khi DenseUAV học trên tập này rồi kiểm trên tập kia, vùng kiểm hoàn toàn chưa thấy khi học.

## 3. Đưa Rừng Sác về dạng dữ liệu của DenseUAV ([export_dataset.py](export_dataset.py))

DenseUAV là bài toán **truy xuất ảnh**: một ảnh drone phải tìm đúng ô vệ tinh trong một gallery. Ảnh đọc từ thư mục `query_drone/<id>/` và `gallery_satellite/<id>/`. Học thì dùng `drone/<lớp>/` và `satellite/<lớp>/`. Tên thư mục phải là số nguyên, vì `test.py` gọi `int()` trên tên.

Feature 4 không có gallery ô. Nó so descriptor 128D của đỉnh Voronoi trên ảnh query với database đỉnh Voronoi của ảnh R. Để hai bên so được với nhau, tôi giữ **đầu vào giống nhau** và **quy đổi đầu ra về cùng một thước đo**.

### 3.1 Đầu vào giống nhau

| | Feature 4 | DenseUAV (after export) |
|---|---|---|
| Query image geometry | rotated north-up by 360 − `FlightYawDegree`, resampled to 0.20 m/px at the EXIF footprint scale (multiple 1.00), then 15 multiples 0.65–1.00 tried | **the same rotation and resampling, multiple 1.00 only** (`north_up_query` calls `rung_sac.audit_query_support.load_query` with the same geometry) |
| Compass (yaw) | used | used (same rotation) |
| Camera GPS at inference | not used | not used |
| Reference | the same image R (same SHA-256) | the same image R, cut into tiles |
| Ground truth | camera GPS (EXIF), read only after predictions are frozen | the same |

Hình [data_format.png](runs/report/run/data_format.png) cho thấy một lớp học và một ô kiểm:
- ảnh DJI gốc;
- ảnh query đã xoay về Bắc (đầu vào chung của cả hai phương pháp);
- ba ảnh crop học quanh GPS;
- một ô gallery của demo 2.

![Data format](runs/report/run/data_format.png)

### 3.2 Tập kiểm (gallery)

- Ô vuông hướng Bắc. Cạnh ô bằng vùng phủ EXIF: 523 px = 104,55 m ở demo 2, 524 px = 104,85 m ở demo 1.
- Tâm ô đặt trên lưới bước 10 m phủ toàn ảnh R, kể cả sát mép. Ô có dưới 40 % pixel hợp lệ bị bỏ.
- Kết quả: 194 ô cho demo 2 ([gallery_tiles.png](runs/dataset/run_2/gallery_tiles.png)) và 760 ô cho demo 1 ([gallery_tiles.png](runs/dataset/demo2_to_demo1/run/gallery_tiles.png)).
- Kiểm trần trước khi matching: mọi ảnh query đều có ô trong 15 m quanh GPS. Ô gần nhất cách GPS tối đa 6,3 m ở demo 2 và 6,7 m ở demo 1.
- Lượt xuất đầu `runs/dataset/run` đặt tâm ô cách mép nửa cạnh, nên 3/14 ảnh demo 2 không có ô gần GPS. Lượt này bị thay bằng `run_2` trước khi chạy DenseUAV. GPS chỉ được dùng ở đây để kiểm độ phủ của lưới, không dùng để chọn kết quả.

### 3.3 Tập học (chỉ cho DenseUAV)

- Mỗi ảnh query của tập học là **một lớp**:
  - `drone/<lớp>/`: ảnh query đã xoay về Bắc;
  - `satellite/<lớp>/`: 9 ảnh crop của ảnh R. Ảnh crop đầu tiên có tâm tại GPS camera; 8 ảnh còn lại lệch ngẫu nhiên đều tối đa ±10 m (seed 0).
- Ở đây GPS là **nhãn huấn luyện**. Đó là thông tin Feature 4 không bao giờ dùng.
- Demo 1 có 48 lớp, 48 ảnh drone và 432 ảnh crop. Demo 2 có 14 lớp, 14 ảnh drone và 126 ảnh crop.
- Ảnh R của demo 1 là dải hẹp, nên nhiều ảnh crop có phần trắng NoData ở hai bên (xem hình trên). DenseUAV phải học bỏ qua phần trắng này.

### 3.4 Quy đổi đầu ra về cùng thước đo ([evaluate.py](evaluate.py))

| | DenseUAV | Feature 4 |
|---|---|---|
| Native output | cosine similarity of the 512-D query feature with every tile feature | for each of 15 multiples, the best (query vertex, database vertex) pair by D_W, and the estimated image centre |
| Position | centre of the top-1 tile | estimated image centre (also "snapped": nearest tile centre) |
| Ranking for R@K / SDM@K | all tiles by cosine | the 15 per-multiple best pairs sorted by D_W, each mapped to the tile nearest its estimated centre, duplicates removed |

- Một ô được tính là đúng khi tâm ô cách GPS ≤ 15 m (nửa bước lưới + 10 m). Ngưỡng này đặt trước khi chấm.
- SDM@K dùng đúng công thức của DenseUAV (`evaluateDistance.py`).
- Có thêm hai hàng tham chiếu, tính từ gallery: **Chance** (xếp ngẫu nhiên) và **Ceiling** (xếp theo khoảng cách thật tới GPS).
- Thứ hạng của DenseUAV được khoá SHA-256 ([run_features.sh](run_features.sh), `evaluate.py freeze`) trước khi đọc GPS. Feature 4 dùng lại hai lượt dò tỉ lệ đã khoá từ trước.

## 4. Cách huấn luyện từng phương pháp

### 4.1 DenseUAV

Không tải được checkpoint của tác giả: link OneDrive đã chết, Hugging Face chỉ có dữ liệu, GitHub không có bản phát hành. Vì vậy tôi tự huấn luyện, **không sửa mã DenseUAV**.

**Cấu hình chung của mọi lượt** (mặc định `train_test_local.sh`):
- backbone ViT-S/16 ở 224 × 224, head SingleBranch, avg pool, bottleneck 512;
- loss = CE (phân lớp) + Weighted Soft Triplet (kéo drone và vệ tinh cùng lớp lại gần) + KL (đồng bộ phân phối hai nhánh);
- 120 epoch, `sample_num 1`: mỗi epoch, mỗi lớp lấy 1 ảnh drone và 1 ảnh vệ tinh ngẫu nhiên.

**Tăng cường dữ liệu** của DenseUAV (`datasets/make_dataloader.py`, cờ `--rr uav --ra satellite --re satellite --cj no`):
- ảnh drone: `RotateAndCrop(0.5)` (xoay ngẫu nhiên rồi cắt), resize 224, lật ngang;
- ảnh vệ tinh: resize 224, lật ngang, `RandomAffine(180)` (xoay bất kỳ), `RandomErasing(p = 0.3)`;
- lúc kiểm: chỉ resize 224, không tăng cường.

Lưu ý: ảnh query 523 px (khoảng 105 m) bị thu về 224 px, tức khoảng 0,47 m/px khi vào mạng. Feature 4 làm việc ở 0,20 m/px.

| Variant | Starts from | Training data | lr | Batch | Time | Last epoch: loss, satellite acc, drone acc |
|---|---|---|---:|---:|---:|---|
| Stage A: baseline | ImageNet ViT-S | DenseUAV train: 2256 classes, 6768 drone + 13 536 satellite | 0.01 | 16 | 80 min (A100) | 0.773, 98.2 %, 99.3 % |
| Zero-shot | Stage A | none (Stage A used as is) | — | — | — | — |
| Fine-tuned on demo 1 | Stage A, classifier re-initialised | demo 1: 48 classes | 0.001 | 16 | 7 min | 2.486, 70.8 %, 97.9 % |
| Trained on demo 1 only | ImageNet ViT-S | demo 1: 48 classes | 0.01 | 16 | 5 min | 3.806, 52.1 %, 77.1 % |
| Fine-tuned on demo 2 | Stage A, classifier re-initialised | demo 2: 14 classes | 0.001 | **7** | 4 min | 1.665, 78.6 %, 100 % |
| ~~Fine-tuned on demo 2, batch 16~~ (discarded) | Stage A | demo 2: 14 classes | 0.001 | 16 | 4 min | 0.000 — nothing learned |

- **Mọi siêu tham số được đặt trước khi có kết quả kiểm nào.** Fine-tune dùng lr bằng một phần mười Stage A. Không dò lr hay số epoch, vì cả hai tập Rừng Sác đều đã dùng để kiểm, không còn tập validation.
- **Lỗi batch đã gặp:** `train.py` của DenseUAV bỏ mọi batch nhỏ hơn batch size.
  - Với 14 lớp và batch 16, không có batch nào được học (loss luôn bằng 0), nên kết quả trùng khít zero-shot.
  - Lượt lỗi được giữ lại để truy vết, nhưng không dùng: `checkpoints/ft_demo2_from_baseline`, `localization/demo1_finetuned_demo2/run`, `evaluation/run_5`.
  - Lượt đúng dùng batch 7 = 14/2 (`localization/demo1_finetuned_demo2/run_2`).
- **Kiểm Stage A trên tập test của DenseUAV** (4 trường, 2331 query, 18 198 ô), bằng `test.py`, `evaluate_gpu.py` và `evaluateDistance.py` gốc:
  - R@1 83,48 % (bài báo 83,01 %);
  - SDM@1 86,17 % (bài báo 86,50 %);
  - mọi chỉ số lệch bài báo dưới 1,4 điểm.

  Vậy mô hình tự huấn luyện đại diện được cho DenseUAV. Trong tập test gốc có một thư mục `.ipynb_checkpoints/` làm `test.py` lỗi. Tôi đọc dữ liệu qua bản xem symlink bỏ thư mục ẩn, không sửa dữ liệu.

### 4.2 Feature 4

Feature 4 **không huấn luyện**. "Học" ở đây là **xây database** từ ảnh R, một lần, không dùng ảnh query nào:

1. Pixel dùng được: pixel hợp lệ theo alpha, không trắng.
2. Phân đoạn tán cây bằng ngưỡng Otsu trên kênh Lab. Ngưỡng tính trên pixel hợp lệ; ở demo 2 tính thêm phần bỏ sông.
3. Lấy bao lồi tán cây, rồi đỉnh GVD bậc ba (đỉnh Voronoi).
   - Demo 2 bỏ đỉnh trong lòng sông và thêm 11 đỉnh bờ.
   - Demo 1 không có sông.
4. Giữ đỉnh có đĩa R nằm trọn trên pixel dùng được. Gom cụm CC medoid với τ_s.
5. Tính descriptor thô 128D (hai khối W_geom và W_app), λ_g = 1, λ_a = 0,5.

Tham số mặc định của Rừng Sác: τ_s = 20 px, R = 80 px. Database thu được: **275 đỉnh** cho demo 1 và **98 đỉnh** (87 đất + 11 bờ) cho demo 2.

**Lúc định vị:**
- Xoay ảnh query về Bắc theo la bàn.
- Thử 15 bội số 0,65–1,00 của vùng phủ EXIF.
- Ở mỗi bội số, tìm đỉnh và descriptor trên ảnh query rồi so với database bằng khoảng cách có trọng số D_W.
- Giữ bộ (bội số, đỉnh query, đỉnh database) có D_W nhỏ nhất. Tâm ảnh được suy ra từ cặp đỉnh khớp và bội số.

Không có tham số nào học từ GPS. Cặp (τ_s, R) là quy ước cố định của Rừng Sác từ trước, không được chọn theo kết quả của các lượt này.

## 5. Mỗi phương pháp dùng ảnh nào

| Step | DenseUAV, test on demo 2 | DenseUAV, test on demo 1 | Feature 4, demo 2 | Feature 4, demo 1 |
|---|---|---|---|---|
| Pre-training | 6768 + 13 536 DenseUAV images (China) | same | none | none |
| Rung Sac training | 48 demo 1 query images + 432 crops of demo 1 image R, labelled by GPS | 14 demo 2 query images + 126 crops of demo 2 image R, labelled by GPS | none | none |
| Reference representation | 194 tiles of demo 2 image R → 194 × 512-D vectors | 760 tiles of demo 1 image R → 760 × 512-D vectors | 98 vertices of demo 2 image R → 98 × 128-D descriptors | 275 vertices of demo 1 image R → 275 × 128-D descriptors |
| Query input | 14 north-up query images, one scale, 224 px | 48 north-up query images, one scale | 14 north-up query images, 15 scales, 0.20 m/px | 48 north-up query images, 15 scales |
| Information at inference | image + compass | image + compass | image + compass + EXIF footprint | image + compass + EXIF footprint |
| GPS | training label (other demo); scoring only | same | scoring only | scoring only |

Lưu ý về độ công bằng:
- DenseUAV **cũng** nhận cạnh ô bằng vùng phủ EXIF, nên hai bên có cùng thông tin tỉ lệ ở bội số 1,00.
- Feature 4 thường chọn bội số khoảng 0,80. Vì vậy ô của DenseUAV rộng hơn vùng phủ thật khoảng 1,25 lần, và DenseUAV chỉ thử một tỉ lệ. Chưa thử DenseUAV với nhiều kích thước ô.

## 6. Kết quả

### 6.1 Demo 2 (14 ảnh query, 194 ô): `runs/evaluation/run_4`

| Method | <= 10 m | <= 20 m | <= 50 m | Median (m) | P90 (m) | Max (m) | R@1 (%) | R@5 (%) | R@10 (%) | SDM@1 (%) | SDM@5 (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DenseUAV zero-shot | 3/14 | 6/14 | 10/14 | 21.53 | 75.59 | 91.93 | 28.6 | 71.4 | 78.6 | 37.4 | 36.8 |
| DenseUAV fine-tuned on demo 1 | 4/14 | 8/14 | 13/14 | 16.23 | 33.11 | 86.68 | 42.9 | 92.9 | 92.9 | 46.3 | 49.3 |
| DenseUAV trained on demo 1 only | 1/14 | 4/14 | 13/14 | 35.00 | 42.75 | 67.23 | 14.3 | 35.7 | 50.0 | 30.0 | 31.0 |
| **Feature 4 (estimated centre)** | 6/14 | **14/14** | **14/14** | 10.39 | **12.42** | **12.80** | **92.9** | **100.0** | **100.0** | **64.4** | 47.4 |
| Feature 4, snapped to nearest tile | **9/14** | **14/14** | **14/14** | **9.48** | 14.28 | 16.97 | **92.9** | **100.0** | **100.0** | **64.4** | 47.4 |
| Ceiling (tiles ranked by true distance) | 14/14 | 14/14 | 14/14 | 4.69 | 5.44 | 6.27 | 100.0 | 100.0 | 100.0 | 82.3 | 72.7 |
| Chance (random ranking) | | | | | | | 3.5 | 16.6 | 30.7 | | |

### 6.2 Demo 1 (48 ảnh query, 760 ô): `runs/evaluation/run_6`

| Method | <= 10 m | <= 20 m | <= 50 m | Median (m) | P90 (m) | Max (m) | R@1 (%) | R@5 (%) | R@10 (%) | SDM@1 (%) | SDM@5 (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DenseUAV zero-shot | 1/48 | 2/48 | 6/48 | 336.74 | 635.77 | 710.47 | 4.2 | 12.5 | 31.2 | 5.4 | 6.0 |
| DenseUAV fine-tuned on demo 2 | 6/48 | 11/48 | 15/48 | 164.74 | 390.64 | 506.50 | 18.8 | 45.8 | 62.5 | 17.4 | 15.2 |
| **Feature 4 (estimated centre)** | **45/48** | **48/48** | **48/48** | **5.33** | **8.87** | **10.92** | **95.8** | **100.0** | **100.0** | **74.4** | **44.6** |
| Feature 4, snapped to nearest tile | 41/48 | 48/48 | 48/48 | 6.44 | 11.52 | 15.21 | 95.8 | 100.0 | 100.0 | 74.4 | 44.6 |
| Ceiling (tiles ranked by true distance) | 48/48 | 48/48 | 48/48 | 3.91 | 5.59 | 6.67 | 100.0 | 100.0 | 100.0 | 84.1 | 72.9 |
| Chance (random ranking) | | | | | | | 0.9 | 4.5 | 8.8 | | |

Bảng đầy đủ (mean, R@3, SDM@3/10) và sai số từng ảnh: [run_4/report.md](runs/evaluation/run_4/report.md), [run_6/report.md](runs/evaluation/run_6/report.md); từng ảnh ở `per_query.csv`.

### 6.3 Hình

**R@K** của mọi phương pháp. Gạch đen là mức ngẫu nhiên.

![Recall](runs/report/run/recall.png)

**Phân bố sai số vị trí** (thang log). Ba đường chấm đứng là 10, 20 và 50 m.

![Error CDF](runs/report/run/error_cdf.png)

**Bốn ảnh demo 2 mà DenseUAV (fine-tune trên demo 1) sai nhiều nhất.** Mỗi hàng lần lượt là ảnh query, top-1 của DenseUAV, top-1 của Feature 4 và ô gần GPS nhất.

![Top-1 examples](runs/report/run/top1_examples.png)

Ở DJI_0034 và DJI_0029, DenseUAV chọn một đoạn sông khác có cùng dạng "sông cong + rừng". Feature 4 chọn đúng đoạn sông. DenseUAV nắm được bố cục tổng thể (sông, rừng), nhưng không phân biệt được hai chỗ có bố cục giống nhau.

## 7. Phân tích: vì sao khác nhau

1. **Lệch miền dữ liệu.** DenseUAV học trên khuôn viên đô thị: nhà, đường, bóng đổ, góc cạnh. Rừng ngập mặn gần như chỉ có tán cây đồng nhất. Zero-shot rơi từ 83 % R@1 xuống 28,6 % ở demo 2 và 4,2 % ở demo 1, mà mức ngẫu nhiên ở demo 1 là 0,9 %.
2. **Demo 1 khó hơn demo 2 với DenseUAV.**
   - Demo 1 là dải rừng dài khoảng 760 m, không sông, 760 ô gần như giống nhau. Demo 2 có sông làm mốc lớn, chỉ 194 ô.
   - Mức ngẫu nhiên cũng phản ánh điều này: 3,5 % ở demo 2, 0,9 % ở demo 1.
   - Feature 4 ngược lại, tốt hơn ở demo 1 (95,8 %). Nó dựa vào cấu hình hình học cục bộ của từng tán cây, nên một dải rừng đồng nhất với nó vẫn có nhiều chi tiết phân biệt. Demo 1 còn có database lớn hơn (275 so với 98 đỉnh).
3. **Fine-tune giúp nhưng không đủ.** Mỗi tập học chỉ có 14–48 vị trí (lớp). Mạng 22 triệu tham số học được "phong cách" ảnh Rừng Sác, nhưng không đủ ví dụ để học phân biệt vị trí ở vùng mới.
   - Demo 2: R@5 tăng mạnh (71,4 → 92,9 %), nhưng R@1 chỉ tăng 28,6 → 42,9 %.
   - Demo 1: R@1 tăng 4,2 → 18,8 %.
4. **Học trước trên DenseUAV là cần thiết.** Học thẳng trên 48 ảnh demo 1 từ ImageNet cho R@1 14,3 %, kém cả zero-shot. Ở epoch cuối, độ chính xác phân lớp vệ tinh trên chính tập học chỉ 52 %.
5. **Độ ổn định ở cấp mét.**
   - Feature 4: sai số lớn nhất 12,8 m (demo 2) và 10,9 m (demo 1). Khi khớp đúng, cặp đỉnh cho vị trí liên tục, mịn hơn bước lưới 10 m.
   - DenseUAV: vị trí bị giới hạn bởi lưới ô, và khi sai thì sai xa (87–710 m).
6. **Feature 4 có SDM@K giảm nhanh theo K** (demo 1: SDM@1 74,4 % → SDM@5 44,6 %). Xếp hạng của Feature 4 chỉ có tối đa 15 ứng viên (một mỗi bội số), và các hạng sau thường là chỗ khác xa. Với bài toán định vị, chỉ số chính là R@1 và sai số mét; SDM@5 trở lên ít ý nghĩa cho Feature 4.
7. **Sai số so với GPS chứa phần hệ thống** (mục 8). Điều này áp dụng chung cho mọi phương pháp. Vì vậy so sánh giữa các phương pháp vẫn hợp lệ, nhưng con số tuyệt đối của Feature 4 là cận trên của sai số phương pháp.

### Chi phí

| | DenseUAV | Feature 4 |
|---|---|---|
| Training | 80 min (A100) on 6768 + 13 536 images, plus 4–7 min per Rung Sac fine-tune | none |
| Building the reference | 194 or 760 tiles through the network (seconds, GPU) | vertex database from image R, once (CPU) |
| Online, demo 2 | 4 s for 14 queries + 194 tiles (A100, one scale) | 631 s for 14 queries (CPU, 8 processes, 15 scales) |
| Online, demo 1 | 9 s for 48 queries + 760 tiles | 2235 s for 48 queries (CPU, 8 processes) |
| What the UAV carries | 90 MB network weights + one 512-D vector per tile | 128-D descriptors of the database vertices (152 KB for demo 2) |
| Labelled data from the area | needed for good results | not needed |

Hai bên chạy trên phần cứng khác nhau (GPU so với CPU), và Feature 4 thử 15 tỉ lệ, nên thời gian không so trực tiếp được. Phần lớn thời gian của Feature 4 là phân đoạn tán cây và tìm đỉnh Voronoi trên ảnh query ở mỗi tỉ lệ.

## 8. Các output Feature 4 khác của ngày 2026-11-21

### 8.1 Demo 2: 9 cặp (τ_s, R) ([rung_sac_2/README.md](../rung_sac_2/README.md))

Database và hình đĩa R cho từng cặp: [all_pairs.png](../rung_sac_2/runs/database/run/figures/all_pairs.png), [report.md](../rung_sac_2/runs/database/run/report.md). Bảng gộp: [pairs_comparison](../rung_sac_2/runs/localization/pairs_comparison/run/report.md).

| τ_s (px) | R (px) | DB vertices | Centre ≤ 10 / 20 / 50 m | Centre median (m) | Centre max (m) |
|---:|---:|---:|---|---:|---:|
| 20 | 40 | 123 | 7 / 12 / 12 | 10.11 | 80.21 |
| 20 | 60 | 114 | 7 / 13 / 13 | 9.51 | 151.28 |
| **20** | **80** | **98** | **6 / 14 / 14** | **10.39** | **12.80** |
| 40 | 40–80 | 15–17 | 2–3 / 6–9 / 7–12 | 14.48–58.34 | 149–173 |
| 80 | 40–80 | 7 | 0–3 / 2–5 / 5–12 | 28.96–71.10 | 158–162 |

- Chỉ τ_s = 20 px giữ đủ đỉnh. Với τ_s ≥ 40 px, gom cụm CC nối chuỗi gần hết đỉnh rừng thành vài cụm.
- R = 80 px là cặp duy nhất có 14/14 ảnh trong 20 m. Cặp này cũng là cặp đem so với DenseUAV.
- Sai số tâm lệch có hệ thống khoảng (−5,7 m Đông, +6,9 m Bắc). Trừ độ lệch trung bình thì trung vị còn 2,45 m. Độ lệch ước lượng từ chính GPS, chỉ dùng để chẩn đoán.

### 8.2 Demo 1: 48 ảnh query trên Linux ([rung_sac_1/README.md](../rung_sac_1/README.md))

- Tái lập đúng lượt Windows ngày 2026-11-16: 45/48 trong 10 m, trung vị 5,33 m, max 10,92 m, và cùng phân bố bội số được chọn. Pipeline cho cùng kết quả trên Linux và Windows.
- Database: [tau_s_20px_R_80px.png](../rung_sac_1/runs/database/run/figures/tau_s_20px_R_80px.png), [report.md](../rung_sac_1/runs/database/run/report.md). Đánh giá: [report.md](../rung_sac_1/runs/localization/scale_search_tau_s_20px_R_80px/run/evaluation/run/report.md).
- **Xu hướng GPS dọc tuyến** ([centre_error_trend.png](../rung_sac_1/runs/localization/gps_trend/run_2/centre_error_trend.png)): sai số Bắc giảm tuyến tính −2,42 m mỗi 100 m (r = −0,99) dọc dải bay 733 m.
  - Bỏ xu hướng này thì trung vị còn 1,02 m và 48/48 ảnh trong 3 m.
  - Như vậy phần lớn sai số 5 m là chênh lệch tỉ lệ khoảng 2,4 % giữa GPS camera và georeference ảnh R, không phải lỗi matching.
  - Lượt `gps_trend/run` đảo dấu trục Bắc, không dùng; lượt đúng là `run_2`.

![GPS trend demo 1](../rung_sac_1/runs/localization/gps_trend/run_2/centre_error_trend.png)

## 9. Môi trường thực thi

Mọi lượt trong tài liệu này chạy trên **cùng một máy ảo**: một container Docker trên server Linux của lab. Các lượt gồm:
- huấn luyện và kiểm DenseUAV (Stage A, bốn biến thể, trích đặc trưng);
- xây database và dò tỉ lệ của Feature 4 cho demo 1 và demo 2;
- chấm điểm, vẽ hình.

Thông số đọc ngày 2026-11-22 trên container đó (`lscpu`, `nvidia-smi`, cgroup, phiên bản gói).

| Item | Value |
|---|---|
| Execution environment | Docker container on a Linux server (lab GPU server) |
| OS | Ubuntu 22.04.5 LTS, kernel 5.4.0-216-generic, x86_64 |
| Host CPU | 2 × Intel Xeon Silver 4208 @ 2.10 GHz (2 × 8 cores, 32 threads) |
| CPUs available to the container | 16 (cgroup quota) |
| RAM available to the container | 19.5 GiB (cgroup limit); host 125 GiB |
| GPU | 1 × NVIDIA A100-PCIE-40GB (40 GB), driver 525.147.05 (CUDA 12.0) |
| Storage | data, code and outputs on an NFS share |

| Software | Feature 4 | DenseUAV |
|---|---|---|
| Python | 3.12.15 | 3.10.12 |
| Main libraries | CGAL 5.6.1 via pybind11 3.1.0 (engine built with conda-forge g++ 15.3.0), NumPy 2.5.3, SciPy 1.18.1, scikit-image 0.26.0, Shapely 2.1.2, Pillow 12.3.0, Matplotlib 3.11.2, ExifTool 13.64 | PyTorch 2.1.2+cu118 (CUDA 11.8, cuDNN 8.7.0), torchvision 0.16.2, timm 0.6.13 |
| Device used | CPU only, 8 worker processes (`rung_sac_2.scale_search.WORKERS`) | 1 GPU (A100); data-loader workers 8 for training, 4 for feature extraction |

Ghi chú:
- Thời gian ở mục 7 (DenseUAV 80 phút huấn luyện, 4–9 s suy luận; Feature 4 631 s và 2235 s) đo trên máy này.
- Feature 4 không dùng GPU. Hai bên chạy trên phần cứng khác nhau, nên thời gian không so trực tiếp được.
- Demo 1 của Feature 4 trước đó cũng đã chạy trên một máy Windows (2026-11-16, 4 tiến trình, 130 s mỗi ảnh). Lượt Linux ở đây cho cùng kết quả (mục 8.2), chỉ khác thời gian: 363 s mỗi ảnh với 8 tiến trình.
- Server dùng chung với người khác, nên thời gian chạy có thể bị ảnh hưởng bởi tải của các tiến trình khác.

## 10. Giới hạn

- Mỗi bộ dữ liệu chỉ có một chuyến bay. Ảnh R nhiều khả năng được ghép từ chính các ảnh query, điều này có lợi cho cả hai phương pháp. Kết quả không chứng minh độ chính xác bay thực.
- Demo 2 chỉ có 14 ảnh query, nên mỗi ảnh chiếm 7 %.
- DenseUAV là mô hình tự huấn luyện, không phải checkpoint của tác giả, dù lệch bài báo dưới 1,4 điểm.
- DenseUAV được kiểm với một kích thước ô (vùng phủ EXIF, khoảng 1,25 lần vùng phủ thật) và một cấu hình fine-tune đặt trước. Chưa thử nhiều kích thước ô, dò lr hay tăng cường riêng cho rừng.
- Ground truth là GPS camera. GPS này lệch với ảnh R khoảng 9 m ở demo 2 và có xu hướng tuyến tính ở demo 1.

## 11. Output đã đưa lên Git và cách tái tạo

Theo yêu cầu của owner ngày 2026-11-22, các output gọn sau được đưa lên Git bằng `git add -f`; `.gitignore` không đổi:
- `runs/report/run/`: hình của tài liệu này;
- `runs/evaluation/run*`: `report.md`, `metrics.json`, `per_query.csv`;
- `runs/localization/*/run*`: `rankings.csv`, `prediction_manifest.json`, `opts.yaml`, `inference_time.txt`, log;
- `runs/denseuav_test/baseline/run`: kết quả trên tập test DenseUAV;
- `runs/dataset/*`: `summary.json`, `gallery.csv`, `queries.csv`, `classes.csv`, `gallery_tiles.png`;
- `runs/logs/*.log`: log huấn luyện;
- các `report.md`, hình, csv, json và log tương ứng của `rung_sac_1/runs` và `rung_sac_2/runs`, `rung_sac_2/figures`.

**Không đưa lên** (vẫn còn trên đĩa):
- ảnh query và ảnh crop đã xuất cho DenseUAV, khoảng 926 MB, tạo lại được bằng `export_dataset.py`;
- đặc trưng `pytorch_result_1.mat`, mảng `.npz` của database, cache `raw_vertices/`, bản xem symlink `denseuav_test_view/`;
- checkpoint DenseUAV ở `/workspace/DenseUAV/DenseUAV/checkpoints/`.

```bash
. /workspace/Feature4/.tools/activate.sh
python -B -m experiments.denseUAV.report_figures   # vẽ lại hình từ run_4 / run_6 vào runs/report/run*/
```

Các lệnh huấn luyện, xuất dữ liệu và chấm nằm ở mục 6 của [README.md](README.md).
