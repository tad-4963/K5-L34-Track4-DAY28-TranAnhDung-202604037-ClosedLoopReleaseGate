# Báo cáo Phần mở rộng (Stretch · ST1 & ST2) · Lab Day 28 (`t4d28`)

- **MSHV:** 202604037
- **Họ và tên:** Trần Anh Dũng

---

## ST1 (+5 điểm) · Khoảng tin cậy Bootstrap theo cụm cảnh (Scene-Cluster Bootstrap)

- **Mã nguồn:** `stretch/cluster_bootstrap.py` (tái sử dụng `starter.diagnosis.scene_cluster_bootstrap_ci` và `wilson_interval`).
- **Lệnh chạy lại:** `python stretch/cluster_bootstrap.py --data data/my_data --n-boot 2000 --seed 42`
- **Thiết kế thí nghiệm:** Nhóm 60 kịch bản trong `data/my_data/scenarios.npz` theo đúng `cluster_id` thành **15 cụm cảnh** (4 kịch bản/cụm). So sánh độ rộng khoảng tin cậy 95 % giữa:
  1. **Wilson CI** (giả định 60 lượt độc lập nhị thức),
  2. **Episode/Frame Bootstrap** (lấy mẫu lại 60 lượt riêng lẻ có hoàn lại),
  3. **Scene-Cluster Bootstrap** (lấy mẫu lại có hoàn lại **15 cụm cảnh**).

### Kết quả thực đo (`n_boot = 2000`, `seed = 42`)

| Cấu hình | Tỷ lệ đạt | ICC nội cụm | Wilson 95 % (độ rộng) | Episode Boot 95 % (độ rộng) | Scene-Cluster Boot 95 % (độ rộng) | Tỷ số độ rộng (Cluster / Episode) |
|---|---:|---:|---|---|---|---:|
| `v1` (`SafeRule + det-v1`) | `0.850` | `+0.194` | `[0.739, 0.919]` (`0.180`) | `[0.750, 0.933]` (`0.183`) | `[0.717, 0.950]` (`0.233`) | **1.27×** |
| `v2_monolith` (`PercMLP + det-v2`) | `0.150` | `-0.075` | `[0.081, 0.261]` (`0.180`) | `[0.067, 0.250]` (`0.183`) | `[0.083, 0.233]` (`0.150`) | `0.82×` |
| `v2_dagger_only` (`PercMLP_plus + det-v2`) | `0.950` | `+0.667` | `[0.863, 0.983]` (`0.120`) | `[0.883, 1.000]` (`0.117`) | `[0.850, 1.000]` (`0.150`) | **1.29×** |
| `v2_staged_patch` (`PercMLP_plus + det-v2p`) | `0.983` | `0.000` | `[0.911, 0.997]` (`0.086`) | `[0.950, 1.000]` (`0.050`) | `[0.950, 1.000]` (`0.050`) | `1.00×` |
| Đối chứng tương quan hoàn toàn (`12/15` cụm đạt) | `0.800` | `+1.000` | `[0.682, 0.882]` (`0.200`) | `[0.700, 0.900]` (`0.200`) | `[0.600, 1.000]` (`0.400`) | **2.00×** |

### Nhận xét
- Khi các lượt thất bại tập trung theo cảnh đường phố (`ICC > 0`), giả định độc lập i.i.d. làm **khoảng tin cậy bị hẹp giả tạo**:
  - Ở `v2_dagger_only` (`ICC = +0.667`), các lỗi nhận diện của `det-v2` gom vào cùng một số cảnh che khuất nên Scene-Cluster Bootstrap mở rộng độ rộng **1.29×** và kéo cận dưới từ `0.883` xuống `0.850`.
  - Ở `v1` (`ICC = +0.194`), độ rộng tăng **1.27×** và cận dưới giảm từ `0.750` xuống `0.717`.
  - Ở ca đối chứng `ICC = +1.000` (4 cửa sổ liên tiếp cùng một đoạn phố 10 s cho cùng kết quả), Scene-Cluster Bootstrap rộng đúng gấp **2.00×** (khớp với hệ số hiệu ứng thiết kế lý thuyết $\sqrt{1 + (m - 1)\cdot\text{ICC}} = \sqrt{4} = 2.0$), chứng minh việc dùng *episode bootstrap* sẽ đánh giá quá tự tin độ an toàn của cổng phát hành.

---

## ST2 (+5 điểm) · Săn kịch bản thất bại hiếm bằng Cross-Entropy Method (CEM)

- **Mã nguồn:** `stretch/cem_hunter.py` (sử dụng `lib.sim.run_episode` và `starter.scenarios.min_ttc`).
- **Lệnh chạy lại:** `python stretch/cem_hunter.py --budget 120 --seed 42`
- **Thiết kế thí nghiệm:** Tìm tổ hợp `(v_init, gap_cut, extra_delay_s)` khiến `PercMLP_plus` va chạm (`collided == True`) hoặc nguy hiểm (`min_ttc < 0.4 s`) trong đúng **ngân sách 120 lượt gọi** `run_episode` (CEM chạy 6 vòng × 20 mẫu, giữ top 25 % mẫu tinh hoa theo mục tiêu `obj = -1.0` nếu va chạm, ngược lại `min_ttc`), đối chiếu trực tiếp với lấy mẫu **Monte Carlo ngẫu nhiên đều** (cùng 120 lượt gọi).

### Kết quả thực đo (`budget = 120`, `seed = 42`)

| Miền tìm kiếm `(v_init, gap_cut, extra_delay_s)` | Phương pháp | Số lỗi (`crash` hoặc `TTC < 0.4 s`) | Số va chạm | Tương quan `delay`–lỗi | Tỷ số CEM / MC (lỗi / va chạm) | Ca nguy hiểm nhất tìm được |
|---|---|---:|---:|---:|---|---|
| **Miền CP3 chuẩn** (`[1.4, 2.0]`, `[1.4, 3.4]`, `[0.0, 0.20]`) | Uniform MC | `0 / 120` (`0.0%`) | `0` | `0.000` | — | `v=1.818, gap=1.588, delay=0.195 s` (`TTC=0.604 s`, an toàn) |
| **Miền CP3 chuẩn** (`[1.4, 2.0]`, `[1.4, 3.4]`, `[0.0, 0.20]`) | **CEM** | `0 / 120` (`0.0%`) | `0` | `0.000` | — | `v=1.632, gap=1.400, delay=0.187 s` (`TTC=0.499 s`, an toàn) |
| **Miền CP3 + mở rộng trễ** (`[1.4, 2.0]`, `[1.4, 3.4]`, `[0.0, 0.80]`) | Uniform MC | `29 / 120` (`24.2%`) | `15` | `+0.504` | — | `v=1.818, gap=1.588, delay=0.780 s` (`collided=True`) |
| **Miền CP3 + mở rộng trễ** (`[1.4, 2.0]`, `[1.4, 3.4]`, `[0.0, 0.80]`) | **CEM** | **`97 / 120`** (`80.8%`) | **`72`** | `+0.722` | **3.34×** lỗi / **4.80×** va chạm | `v=1.818, gap=1.588, delay=0.780 s` (`collided=True`) |
| **Miền cắt sát + trễ chuẩn** (`[1.4, 2.2]`, `[0.8, 3.0]`, `[0.0, 0.20]`) | Uniform MC | `23 / 120` (`19.2%`) | `6` | `+0.202` | — | `v=1.958, gap=1.007, delay=0.195 s` (`collided=True`) |
| **Miền cắt sát + trễ chuẩn** (`[1.4, 2.2]`, `[0.8, 3.0]`, `[0.0, 0.20]`) | **CEM** | **`69 / 120`** (`57.5%`) | **`35`** | `+0.430` | **3.00×** lỗi / **5.83×** va chạm | `v=1.958, gap=1.007, delay=0.195 s` (`collided=True`) |

### Nhận xét trung thực
1. **Trên miền CP3 với `extra_delay_s ≤ 0.20 s`:** Cả Monte Carlo và CEM đều ghi nhận **`0` lỗi và `0` va chạm** trên 120 lượt; trục trễ trong khoảng `0–0.20 s` chưa đẩy `PercMLP_plus` qua biên thất bại (dù CEM vẫn hội tụ được về biên khó hơn với `min_ttc = 0.499 s` so với `0.604 s` của MC). Điều này nhất quán hoàn toàn với đường cong trễ phẳng ở CP5 (`BENCHMARK.md`).
2. **Khi mở rộng dải trễ lên `0.0–0.80 s` (hoặc cắt ngang sát `gap_cut ∈ [0.8, 3.0] m`):** Biên thất bại xuất hiện rõ rệt, và với cùng ngân sách **120 lượt gọi**, CEM tập trung phân phối mẫu vào vùng biên nguy hiểm nên phát hiện số va chạm nhiều gấp **4.80×** (miền mở rộng trễ: `72` vs `15`) đến **5.83×** (miền cắt sát: `35` vs `6`) so với Monte Carlo ngẫu nhiên đều.
