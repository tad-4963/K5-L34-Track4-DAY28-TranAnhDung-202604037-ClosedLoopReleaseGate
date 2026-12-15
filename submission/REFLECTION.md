# Phản tư và khai báo sử dụng AI · Lab Day 28 (Buổi 13)

## 1. Khai báo sử dụng công cụ AI

- Công cụ đã dùng (ghi `Không sử dụng` nếu tự làm hoàn toàn): Trợ lý AI lập trình tích hợp trong IDE (Antigravity).
- Mục đích sử dụng: Hỗ trợ phân tích yêu cầu bài lab từ các tệp tài liệu, rà soát ca biên của các hàm thống kê/mô phỏng trong `starter/`, thiết kế bộ điều khiển vòng kín `safe_policy_action`, và đối chiếu số liệu từ `results/*.json` để hoàn thiện Phiếu phát hành.

## 2. Kiểm chứng độc lập

- **Kiểm chứng toàn bộ kiểm thử đơn vị và chấm công khai:** Chạy `python run.py test` đạt `26/26` test công khai (`CP1`–`CP5`) và `python evaluate.py` đạt `70.0/70.0` điểm công khai trên cả hai bộ fixture `P1, P2` (trong đó thử thách mở `safe_policy_action` đạt `15.0/15.0` với `0%` va chạm và điểm `1.00` trên `P1`, `0.98` trên `P2`).
- **Kiểm chứng độc lập bằng số trên dự đoán #5 và quy tắc cổng:** Khi đối chiếu số đo thực tế trong `results/cp2_open_vs_closed.json` cho `MSHV 202604037`, phát hiện trực giác ban đầu ở dự đoán #5 (cho rằng `PercMLP_plus` sẽ có L2 vòng hở tệ hơn `PercMLP`) là chưa đúng trên tập dữ liệu này (`PercMLP_plus` có `ADE = 0.570 m` thấp hơn `PercMLP = 0.860 m` do trần phanh `-0.68 m/s²` của `PercMLP` gây trôi quỹ đạo trên các cửa sổ phanh). Ngoài ra đã kiểm tra trực tiếp `results/cp5_release_gate.json` để xác nhận đường cong trễ `0 / 100 / 200 ms` phẳng (`drop = 0.0`) và kiểm tra tính toàn vẹn tệp đóng băng cùng chứng cứ qua `python run.py submit-check`.
