# Báo cáo & Phiếu phát hành v2 · Lab Day 28 (Buổi 13)

- **MSHV:** 202604037
- **Họ và tên:** Trần Anh Dũng
- **Lớp (L3/L4):** L4

## 1. Dự đoán

Điền 5 dự đoán **trước khi** chạy `python run.py all` (kiểm tra bằng `python run.py check CP0`):

| # | Câu hỏi | Dự đoán |
|---|---|---|
| 1 | Bộ nhận thức `det-v2` có độ trễ trung bình ~27 ms (nhỏ hơn ngân sách 33,3 ms ở 30 Hz). Khi phát lại theo thời gian thực trên cảnh đông người, tỷ lệ rớt khung có bằng 0 % không? | Không bằng 0 %. Độ trễ trung bình 27 ms không đảm bảo mọi khung đều kịp chu kỳ 33,3 ms (30 Hz); ở các khung đông người, độ trễ đuôi (tail latency) vẫn vọt qua 33,3 ms gây rớt khung. |
| 2 | Planner `EgoMLP` chỉ đọc lịch sử tốc độ 1,5 s qua của chính robot (không nhìn vật cản) sẽ xếp hạng cao hay thấp trên sai số L2 vòng hở? Và chuyện gì xảy ra khi cho tự cầm lái vòng kín? | Xếp hạng rất cao (hạng 1) trên L2 vòng hở nhờ học đường tắt (shortcut) theo quán tính vận tốc cũ trong log, nhưng khi chạy vòng kín sẽ đâm vào vật cản cắt ngang và tụt mạnh điểm an toàn. |
| 3 | Nếu giữ nguyên chuyển động đã ghi của xe bám đuôi trong log (phát lại không phản ứng), planner an toàn phanh sớm trước người đi bộ sẽ gặp hiện tượng gì? | Bị xe bám đuôi chạy cứng theo log đâm vào đuôi (va chạm đuôi giả), khiến đánh giá vòng kín phạt nặng và loại nhầm cả planner an toàn. |
| 4 | Chạy thử 30 lượt đêm mưa không xảy ra va chạm nào (`0/30`): có đủ bằng chứng kết luận xác suất va chạm dưới 1 % ở mức tin cậy 95 % không? | Không đủ. Theo quy tắc 3/N ở độ tin cậy 95 %, `0/30` chỉ chặn cận trên xác suất va chạm ở mức khoảng 9,5 % (`1 - 0.05^(1/30)`), cao hơn nhiều so với ngưỡng 1 %. |
| 5 | Khi huấn luyện bù dữ liệu vòng kín bằng thuật toán DAgger (`PercMLP_plus`), sai số L2 vòng hở so với nhật ký người lái sẽ giảm (tốt hơn) hay tăng (kém hơn) so với `PercMLP`? | Sai số L2 vòng hở sẽ tăng (kém hơn) vì `PercMLP_plus` ưu tiên phản ứng phanh mạnh để giữ an toàn vòng kín thay vì bám sát quỹ đạo lái êm ái trung bình trong log vòng hở. |

## 2. Phát lại nhật ký và kiểm toán lát cắt (CP1 · Chặng 1 của Phiếu phát hành)

- Trường còn thiếu trong thẻ kê khai lỗi (`incomplete_manifest`): `calib_id` — hậu quả nếu thiếu trường này: không thể xác định bộ thông số hiệu chuẩn cảm biến (camera/LiDAR extrinsics & intrinsics) đã dùng khi ghi log, làm mất khả năng tái lập chính xác và dễ gây lệch tọa độ hình học khi phát lại.
- Độ trễ trung bình của `det-v2` = `26.86` ms (so với `det-v1` = `18.41` ms), nhưng tỷ lệ rớt khung thời gian thực `v2_frame_drop_rate` = `0.1467` (`14.67%`, vượt xa ngưỡng `2.0%`; trong khi `det-v1` rớt `0.0%`).
- Lát cắt bị suy giảm trên `det-v2`: `day_occluded` (mức thay đổi Recall = `-0.079`, tức tụt `7.9` điểm %, vượt ngưỡng cho phép `2.0` điểm %, dù `night_rain` tăng mạnh `+0.466` và `night_clear` tăng `+0.080`).

## 3. Vòng hở so với Vòng kín (CP2 · Chặng 2)

- Hạng 1 vòng hở (L2 thấp nhất): `EgoMLP` (`ADE` = `0.0316` m) · Hạng 1 vòng kín: `PercMLP_plus` (`score` = `0.977`, `crash_rate = 0.0%`; kế đến `SafeRule` = `0.897`, `crash_rate = 0.0%`).
- Hệ số tương quan hạng Spearman `spearman_goodness_corr` = `-0.60`. Giải thích cơ chế shortcut của `EgoMLP` và lệch phân phối trạng thái (*covariate shift*) của `PercMLP` (đối chiếu `results/fig_cp2_open_vs_closed.png`):
  - **Shortcut của `EgoMLP`:** Mô hình chỉ đọc lịch sử vận tốc 1,5 s của chính robot mà hoàn toàn không quan sát vật cản. Trên cửa sổ vòng hở 1–3 s của nhật ký thường ngày (phần lớn chuyển động mượt, có quán tính tốc độ mạnh), ngoại suy theo đà tốc độ cũ cho sai số L2 cực nhỏ (`0.0316` m, hạng 1). Nhưng khi tự cầm lái vòng kín, do mù vật cản nên robot không phanh khi có người/xe cắt ngang → va chạm `95.0%` số kịch bản (`score = 0.037`, tụt xuống hạng 4/5).
  - **Covariate shift & trần phanh BC của `PercMLP`:** `PercMLP` học bắt chước (Behavior Cloning) trên nhật ký người lái êm ái, nơi lực phanh hiếm khi vượt quá `0.68` m/s² nên mô hình bị giới hạn trần phanh `-0.68` m/s². Khi gặp kịch bản cắt ngang sát ở vòng kín (trạng thái ngoài phân phối log êm), sai số tích lũy khiến robot phanh không kịp → va chạm `68.3%` (`score = 0.260`), dù `PercMLP_plus` (bổ sung dữ liệu vòng kín bằng DAgger) đạt `0.0%` va chạm (`score = 0.977`).

## 4. Kịch bản và Tác nhân phản ứng (CP3 · Chặng 4–5)

- Số va chạm đuôi giả được loại bỏ khi chuyển từ `replay` sang `reactive`: `60` lượt (trên tổng `60` kịch bản: chế độ `replay` gây `60/60` va chạm đuôi giả với `SafeRule`, chế độ `reactive` giảm về `0/60`; phân vị p10 của `min_ttc` trên `SafeRule` đạt `0.853` s).
- Độ bao phủ miền vận hành của 90 đoạn log tự nhiên: `9` / 20 ô (`coverage_ratio` = `0.45`, còn `11` ô trống chưa có dữ liệu).
- Tỷ lệ ô va chạm trên lưới cắt ngang 30 biến thể (`6` khoảng hở × `5` mức trễ `0–300 ms`): `PercMLP` = `1.00` (`100%`, mọi mức trễ đều `gap_crit = inf`) so với `PercMLP_plus` = `0.00` (`0%`, `gap_crit = 1.4` m ở mọi mức trễ) (`results/fig_cp3_cutin_grid.png`).

## 5. Thống kê Wilson, Oracle Substitution và Cổng phát hành (CP4–CP5 · Chặng 3, 6 và 7)

- Khoảng tin cậy Wilson 95 % trên 60 kịch bản ghép cặp: `v1` = `[0.739, 0.919]` (`85.0%`), `v2_monolith` = `[0.081, 0.261]` (`15.0%`), `v2_staged_patch` = `[0.911, 0.997]` (`98.3%`); khoảng **Scene-Cluster Bootstrap 95 %** của `v2_staged_patch` = `[0.950, 1.000]`; số cặp bất đồng (`discordant_pairs`) = `10` (`both_pass = 50`, `v1_only = 1`, `v2_only = 9`, `both_fail = 0`, `net_gain_rate = +0.1333`).
- Cận trên xác suất va chạm khi 0/30 lượt lỗi (`rule_of_three_upper_bound`) = `0.0950` (`9.50%`, theo `1 - 0.05^(1/30)`).
- Kết quả **Oracle Substitution** trên dữ liệu MSHV của bạn: nút thắt số 1 là khối `planner` (mức tăng thành công `+0.800`, lớn hơn nhiều so với `delay` `+0.133` và `perception` `+0.000`).
- Tham số **lá chắn an toàn (`tune_safety_shield`)** bọc `PercMLP`: `shield_ttc_s` = `1.1` s, `shield_brake` = `1.6` m/s² (trên tập tuning: `crash = 0.0%`, `score = 0.992`) → tỷ lệ va chạm trên 36 kịch bản kiểm tra tách riêng (*held-out*) giảm xuống `0.0%` (`0.000`) (điểm vòng kín = `0.989`).
- **Quyết định cuối cùng của Cổng phát hành 6 quy tắc (`results/release_sheet.json`):**
  - `v2_monolith`: quyết định = `ROLLBACK`, các quy tắc bị chặn = `R2_realtime_latency`, `R3_slice_non_regression`, `R4_closed_loop_wilson`, `R5_scenario_grid_safety`, `R6_latency_robustness` (kích hoạt ngưỡng Rollback do `reactive_grid_crash_rate = 1.0 > 0.40`).
  - `v2_dagger_only`: quyết định = `HOLD`, các quy tắc bị chặn = `R2_realtime_latency` (`14.67% > 2.0%`), `R3_slice_non_regression` (`-0.079 < -0.02`).
  - `v2_staged_patch`: quyết định = `PROMOTE`, các quy tắc bị chặn = `[]` (đạt cả 6/6 quy tắc).
  - Phương án được chọn triển khai `selected_candidate` = `v2_staged_patch` (`action` = `PROMOTE`).
- Đường cong `latency_stress_curve` trong `results/cp5_release_gate.json` (thành công của `v1`, `v2` chưa vá và `v2` đã vá ở `0 / 100 / 200 ms`) bạn đo được là: `v1 = [0.850, 0.850, 0.850]`, `v2_unpatched_det = [0.950, 0.950, 0.950]`, `v2_patched = [0.983, 0.983, 0.983]`, với mức giảm `v2_unpatched_drop_0_to_200ms = 0.0`. Đường cong này phẳng hay có tụt, và vì sao (gợi ý: so với độ trễ nhận diện và việc bỏ sót vật cản)? Đường cong hoàn toàn **phẳng** trên dải `0–200 ms` vì trong hành lang mô phỏng này, mức trễ truyền lệnh thêm `200 ms` vẫn nằm gọn trong biên an toàn khoảng cách của các planner có lực phanh đủ mạnh (`SafeRule`, `PercMLP_plus`); các ca thất bại chủ yếu đến từ độ trễ nhận diện (`det_detect_delay`), bỏ sót vật cản (`det_missed`) hoặc trần phanh yếu của `PercMLP`, chứ không phải do `200 ms` trễ truyền lệnh. Quy tắc `R6` đạt có đủ để kết luận hệ thống chịu được độ trễ lớn hơn không? **Không đủ** — `R6` ở đây chỉ là cổng an toàn dự phòng đạt một cách tầm thường trên dải `0–200 ms`; nếu độ trễ tăng lên mức lớn hơn (`0.3–0.4 s` trở lên), tỷ lệ thành công vẫn sẽ bắt đầu tụt mạnh.
- Bốn lỗi cài sẵn `B1`, `B2`, `B3`, `B4` đã sửa ở đâu và nếu để sót sẽ làm sai lệch phiếu phát hành thế nào?
  - `B1` (`starter/replay.py: realtime_drop_rate`): bản lỗi so `mean(latencies) > budget_ms` nên trả `0.0` cho `det-v2` (trung bình `26.86 ms < 33.3 ms`) dù thực tế rớt `14.67%` khung → làm lọt quy tắc `R2_realtime_latency`.
  - `B2` (`starter/open_vs_closed.py: closed_loop_score`): bản lỗi chỉ trừ `0.25` thay vì nhân `0` khi va chạm → thổi phồng điểm vòng kín của các planner hay va chạm (`EgoMLP`, `PercMLP`), che khuất mức độ nghiêm trọng của đảo ngược thứ hạng.
  - `B3` (`starter/diagnosis.py: rule_of_three_upper_bound`): bản lỗi trả `0.0` thay vì `1 - alpha**(1/N)` → tạo ảo tưởng an toàn tuyệt đối (`0%` rủi ro) từ mẫu nhỏ `0/30` thay vì cận trên thực tế `9.5%`.
  - `B4` (`starter/release_gate.py: stress_degradation_drop`): bản lỗi tính ngược dấu `success_200ms - success_0ms` → khi hệ thống tụt hiệu năng dưới áp lực trễ lại báo số âm (như thể cải thiện), làm hiểu sai báo cáo kiểm định độ trễ.

## 6. Đối chiếu dự đoán, giải thích và lộ trình khắc phục

- Đối chiếu 5 dự đoán ở mục 1 với kết quả sau khi chạy `python run.py all` (dự đoán nào đúng, nào lệch, và vì sao, dựa trên số đo từ dữ liệu `MSHV` của bạn):
  - **Dự đoán 1 (Đúng):** `det-v2` có độ trễ trung bình `26.86 ms < 33.3 ms` nhưng vẫn rớt `14.67%` số khung do phân phối độ trễ lệch phải ở các khung đông người (tail latency vượt chu kỳ `33.3 ms`).
  - **Dự đoán 2 (Đúng):** `EgoMLP` đứng hạng 1 vòng hở (`ADE = 0.0316 m`) nhờ shortcut quán tính vận tốc, nhưng rớt xuống hạng 4/5 ở vòng kín (`score = 0.037`, va chạm `95%`), tạo tương quan Spearman âm `-0.60`.
  - **Dự đoán 3 (Đúng):** Chế độ phát lại cứng (`replay`) gây `60/60` va chạm đuôi giả cho `SafeRule`, còn khi chuyển sang tác nhân phản ứng (`reactive`) thì toàn bộ `60` va chạm đuôi giả biến mất (`0/60`).
  - **Dự đoán 4 (Đúng):** Với `0/30` lượt va chạm ở độ tin cậy 95%, cận trên quy tắc `3/N` chính xác là `9.50%`, hoàn toàn không đủ cơ sở kết luận xác suất lỗi `< 1%` (để chứng minh `< 1%` ở mức tin cậy 95% cần tối thiểu `N ≈ 300` lượt độc lập không lỗi).
  - **Dự đoán 5 (Lệch trực giác):** Ban đầu dự đoán `PercMLP_plus` sẽ có sai số L2 vòng hở cao hơn (kém hơn) `PercMLP`, nhưng thực đo trên dữ liệu `MSHV 202604037` cho thấy `PercMLP_plus` có `ADE = 0.570 m` lại **thấp hơn (tốt hơn)** `PercMLP` (`0.860 m`), dù cả hai vẫn kém xa `EgoMLP` (`0.0316 m`) và `SafeRule` (`0.359 m`). Nguyên nhân: trên các cửa sổ log có tình huống giảm tốc, trần phanh `-0.68 m/s²` của `PercMLP` khiến quỹ đạo dự đoán bị trôi xa hơn thực tế, còn `PercMLP_plus` (DAgger) phanh sát với động học dừng hơn nên giảm được sai số trên các cửa sổ đó.
- Giải thích vì sao phát lại cứng (`replay`) có thể loại nhầm cả planner an toàn, và giới hạn lực phanh của `PercMLP` ảnh hưởng thế nào đến kết quả:
  - Trong `replay` cứng, xe phía sau lặp y nguyên vận tốc đã ghi trong log và không phản ứng khi robot phía trước thay đổi hành vi. Khi một planner an toàn như `SafeRule` chủ động phanh sớm trước người đi bộ cắt ngang, khoảng cách phía sau co về 0 và xe bám đuôi đâm thẳng vào robot (`60/60` lượt), khiến chỉ số vòng kín đánh giá `SafeRule` là va chạm toàn bộ và loại nhầm nó.
  - Với `PercMLP`, giới hạn lực phanh học vẹt `-0.68 m/s²` khiến quãng đường dừng tối thiểu `v^2 / (2 * 0.68)` quá dài ở tốc độ `1.4–2.0 m/s` (ví dụ ở `1.85 m/s` cần `~2.51 m` ngay cả khi không có trễ). Do đó trên lưới cắt ngang sát CP3, `PercMLP` va chạm `100%` (`30/30` ô) và kéo `v2_monolith` xuống `ROLLBACK`; chỉ khi bọc thêm lá chắn an toàn (`shield_ttc_s = 1.1 s`, `shield_brake = 1.6 m/s²`, đủ mạnh để dừng mà không kích hoạt phạt `hard_brake < -1.95 m/s²`) hoặc dùng `PercMLP_plus` thì tỷ lệ va chạm mới giảm về `0%`.
- Giải thích vì sao 90 đoạn log tự nhiên chỉ phủ chưa tới nửa miền vận hành, và ý nghĩa của số cặp bất đồng (`discordant_pairs`):
  - **Độ bao phủ `9/20 = 45%`:** Trong vận hành thực tế hằng ngày, phần lớn các sự kiện tập trung dày đặc ở vùng tốc độ vừa và khoảng hở rộng (vùng an toàn), còn `11` ô biên nguy hiểm (tốc độ cao + khoảng hở cắt ngang hẹp) rất hiếm khi xuất hiện trong log tự nhiên. Vì vậy chỉ gom thêm log thụ động không tăng độ bao phủ các ca biên; cần sinh kịch bản có chủ đích trên lưới mô phỏng.
  - **Ý nghĩa `10` cặp bất đồng (`discordant_pairs`):** Khi so sánh ghép cặp `v1` và `v2_staged_patch` trên đúng cùng `60` kịch bản, `50` cặp cùng đạt (`both_pass = 50`) và `0` cặp cùng trượt không giúp phân biệt sự khác nhau. Toàn bộ thông tin so sánh nằm ở `10` cặp bất đồng: `v2_only = 9` (cải thiện) so với `v1_only = 1` (suy giảm cục bộ), cho `net_gain_rate = +13.3%`. Kỹ sư kiểm định chỉ cần mở log đúng `10` ca bất đồng này — đặc biệt là `1` ca `v1_only` — để kiểm tra hồi quy biên trước khi mở rộng triển khai.
- Lộ trình khắc phục đề xuất trước lần phát hành tiếp theo (cần thu thêm dữ liệu lát cắt nào, chạy thử song song ở chế độ bóng *shadow mode* ra sao, và khi nào mới cần lo về độ trễ truyền lệnh):
  1. **Tách gói phát hành (không gộp monolith):** Triển khai theo lộ trình `v2_staged_patch` (`PercMLP_plus` + `det-v2` đã vá) thay vì đẩy `v2_monolith` chưa vá; nếu vẫn cần giữ `PercMLP` làm phương án dự phòng thì bắt buộc bọc lá chắn an toàn (`shield_ttc_s = 1.1 s`, `shield_brake = 1.6 m/s²`).
  2. **Vòng lặp dữ liệu (*data flywheel*) cho `det-v2`:** Thu thập và gán nhãn bổ sung có mục tiêu cho lát cắt bị suy giảm **`day_occluded`** (góc tường che khuất ban ngày, đang tụt `-7.9` điểm % ở bản `det-v2` gốc) để khôi phục Recall về mức `>= -2.0` điểm %, đồng thời tối ưu suy luận (quantization/TensorRT/pruning) để giữ độ trễ đuôi p99 dưới `33.3 ms` (`frame_drop_rate <= 2.0%`).
  3. **Chạy thử chế độ bóng (*shadow mode*) & triển khai từng phần (*canary*):** Cho `v2_staged_patch` chạy song song ở *shadow mode* trên đội 20 robot (đọc cùng luồng cảm biến, ghi lại quyết định nhận thức/lập kế hoạch nhưng chưa cấp quyền điều khiển động cơ), so sánh trực tiếp trên các ca bất đồng (đặc biệt các ca tương tự `v1_only`) trước khi mở canary 1–2 robot rồi mới phát hành toàn đội.
  4. **Giám sát độ trễ truyền lệnh thực tế:** Không chủ quan khi `R6` đạt tầm thường ở `0–200 ms`; cần đặt cảnh báo giám sát độ trễ toàn chuỗi (*end-to-end latency*) và kiểm thử bổ sung ở dải trễ lớn hơn (`0.3–0.5 s`), vì đây mới là ngưỡng khiến đường cong thành công bắt đầu tụt mạnh trên thực địa (khi nghẽn CPU/mạng hoặc rớt khung liên tiếp).
