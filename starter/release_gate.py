"""CP5 · Cổng phát hành tự động 6 quy tắc, kiểm định suy giảm độ trễ và thiết kế lá chắn an toàn."""
from __future__ import annotations

import numpy as np


def stress_degradation_drop(success_0ms: float, success_200ms: float) -> float:
    """Tính mức suy giảm tỷ lệ thành công khi tăng thêm 200 ms độ trễ toàn chuỗi.

    Giá trị DƯƠNG nghĩa là hệ thống bị tụt hiệu năng dưới áp lực độ trễ (ví dụ 0.90 -> 0.58 => drop = +0.32).
    """
    return float(success_0ms) - float(success_200ms)


def evaluate_release_gate(evidence: dict, thresholds: dict) -> dict:
    """Chấm một gói ứng viên qua cổng phát hành 6 quy tắc đã chốt trước khi đo.

    Các trường trong `evidence`:
        - `manifest_valid`          (bool)
        - `replay_within_tol`       (bool)
        - `frame_drop_rate`         (float)
        - `min_slice_delta`         (float, ví dụ -0.07 nghĩa là có lát cắt tụt 7 điểm %)
        - `closed_loop_wilson_low`  (float, cận dưới 95 % Wilson của tỷ lệ thành công vòng kín)
        - `reactive_grid_crash_rate`(float, tỷ lệ ô va chạm trên lưới kịch bản với tác nhân phản ứng)
        - `stress_200ms_success`    (float, tỷ lệ thành công vòng kín khi cộng thêm 200 ms độ trễ)

    Sáu quy tắc cần kiểm tra (theo đúng tên khoá):
        - `R1_replay_reproducible`: `manifest_valid and replay_within_tol`
        - `R2_realtime_latency`   : `frame_drop_rate <= thresholds["max_frame_drop_rate"]`
        - `R3_slice_non_regression`: `min_slice_delta >= -thresholds["max_slice_regression"]`
        - `R4_closed_loop_wilson` : `closed_loop_wilson_low >= thresholds["min_wilson_low"]`
        - `R5_scenario_grid_safety`: `reactive_grid_crash_rate <= thresholds["max_grid_crash_rate"]`
        - `R6_latency_robustness` : `stress_200ms_success >= thresholds["min_stress_200ms_success"]`

    Quy tắc ra quyết định `decision`:
        1. `"ROLLBACK"` (chặn khẩn cấp) nếu suy giảm nghiêm trọng:
           `min_slice_delta < thresholds["rollback_slice_delta"]` HOẶC
           `reactive_grid_crash_rate > thresholds["rollback_crash_rate"]`.
        2. `"PROMOTE"` nếu không rơi vào ROLLBACK và **cả 6 quy tắc đều True**.
        3. `"HOLD"` trong các trường hợp còn lại (giữ lại để bổ sung dữ liệu / chạy bóng).

    Trả về `{"passed_all": bool, "rules": dict[str, bool], "failed_rules": list[str], "decision": str}`.
    """
    rules = {
        "R1_replay_reproducible": bool(evidence["manifest_valid"]) and bool(evidence["replay_within_tol"]),
        "R2_realtime_latency": float(evidence["frame_drop_rate"]) <= float(thresholds["max_frame_drop_rate"]),
        "R3_slice_non_regression": float(evidence["min_slice_delta"]) >= -float(thresholds["max_slice_regression"]),
        "R4_closed_loop_wilson": float(evidence["closed_loop_wilson_low"]) >= float(thresholds["min_wilson_low"]),
        "R5_scenario_grid_safety": float(evidence["reactive_grid_crash_rate"]) <= float(thresholds["max_grid_crash_rate"]),
        "R6_latency_robustness": float(evidence["stress_200ms_success"]) >= float(thresholds["min_stress_200ms_success"]),
    }
    failed_rules = [k for k, ok in rules.items() if not ok]
    passed_all = len(failed_rules) == 0

    is_rollback = (
        float(evidence["min_slice_delta"]) < float(thresholds["rollback_slice_delta"])
        or float(evidence["reactive_grid_crash_rate"]) > float(thresholds["rollback_crash_rate"])
    )
    if is_rollback:
        decision = "ROLLBACK"
    elif passed_all:
        decision = "PROMOTE"
    else:
        decision = "HOLD"

    return {
        "passed_all": passed_all,
        "rules": rules,
        "failed_rules": failed_rules,
        "decision": decision,
    }


def choose_release_plan(candidate_reports: dict[str, dict]) -> dict:
    """Chọn phương án phát hành từ bảng kết quả cổng của các ứng viên.

    Mỗi mục `candidate_reports[name]` có dạng:
        `{"gate": <kết quả từ evaluate_release_gate>, "closed_loop_wilson_low": float}`.

    Quy tắc:
        - Nhóm đạt cổng (`promoted`): các ứng viên có `gate["decision"] == "PROMOTE"`.
        - Nếu có ít nhất 1 ứng viên đạt cổng: chọn ứng viên có `closed_loop_wilson_low` cao nhất
          (nếu bằng nhau trong 1e-12 thì ưu tiên theo thứ tự chữ cái tên ứng viên), đặt `action = "PROMOTE"`.
        - Nếu KHÔNG có ứng viên nào đạt cổng: giữ nguyên bản đang chạy `selected_candidate = "keep_v1"`,
          đặt `action = "HOLD_ALL"`.

    Trả về dict:
        `{"selected_candidate": str, "action": str, "promoted_candidates": list[str], "blocked_candidates": list[str]}`.
    """
    promoted = sorted(
        name for name, rep in candidate_reports.items() if rep["gate"]["decision"] == "PROMOTE"
    )
    blocked = sorted(
        name for name, rep in candidate_reports.items() if rep["gate"]["decision"] != "PROMOTE"
    )
    if promoted:
        max_w = max(float(candidate_reports[n]["closed_loop_wilson_low"]) for n in promoted)
        selected = min(
            n for n in promoted if abs(float(candidate_reports[n]["closed_loop_wilson_low"]) - max_w) <= 1e-12
        )
        action = "PROMOTE"
    else:
        selected = "keep_v1"
        action = "HOLD_ALL"

    return {
        "selected_candidate": selected,
        "action": action,
        "promoted_candidates": promoted,
        "blocked_candidates": blocked,
    }


def tune_safety_shield(tuning_scenarios: list[dict], run_episode_fn) -> dict:
    """Tinh chỉnh tham số lá chắn an toàn vòng kín `(shield_ttc_s, shield_brake)` bọc quanh `PercMLP` trên tập tuning.

    Mục tiêu thực chiến: `PercMLP` bị trần phanh yếu nên va chạm ở các ca cắt ngang sát.
    Thay vì bỏ hẳn `PercMLP`, hãy chọn cặp `(shield_ttc_s, shield_brake)` trên tập `tuning_scenarios`
    sao cho khi chạy `run_episode_fn("PercMLP", sc, follower_mode="reactive", shield_ttc_s=ttc, shield_brake=brk)`:
        1. Tỷ lệ va chạm (`collision_rate`) thấp nhất (lý tưởng = `0.0`).
        2. Trong các cặp đạt `collision_rate` nhỏ nhất, tối đa hoá điểm trung bình (`mean_score`, trong đó
           mỗi lượt không va chạm tính `progress * (0.8 ** near_misses) * (0.9 ** hard_brakes)` và va chạm = `0.0`)
           để tránh đặt `shield_ttc_s` quá lớn làm robot phanh gắt liên tục!

    Gợi ý không gian tìm kiếm: `shield_ttc_s` trong `[0.8, 1.1, 1.4, 1.8, 2.4]`, `shield_brake` trong `[1.6, 2.0, 2.3]`.
    Quy tắc hoà: nếu hai cặp có cùng `collision_rate` và cùng `mean_score` (chênh không quá `1e-9`), giữ cặp xuất hiện
    TRƯỚC khi duyệt lưới (vòng ngoài `shield_ttc_s` tăng dần, vòng trong `shield_brake` tăng dần).

    Sự thật về mô phỏng (đọc từ `lib/sim.py`, `run_episode`), để bạn không phải đoán:
        - Lá chắn chỉ chạy khi bộ nhận thức đang thấy vật cản; TTC cảm nhận = `obs_gap / (v_ego - obs_v_lead)`.
          Khi TTC cảm nhận `< shield_ttc_s`, lệnh gia tốc bị ép `min(lệnh, -shield_brake)` (m/s²).
        - Lệnh còn đi qua hàng đợi độ trễ (mặc định cơ sở 0,10 s) trước khi robot thực thi.
        - Một lượt bị tính 1 lần `hard_brake` mỗi khi gia tốc thực thi xuống dưới `-1.95` m/s² (chuỗi bước liên tục
          chỉ tính 1 lần); do đó `shield_brake` = 1.6 không bao giờ gây `hard_brake`, còn 2.0 và 2.3 thì có.
        - Một lượt bị tính 1 lần `near_miss` khi tốc độ áp sát `> 0` và `khoảng hở thật / tốc độ áp sát < 0.75` s.
        - Tham số `shield_brake` mặc định của `run_episode` là `2.2`, không nằm trong lưới `[1.6, 2.0, 2.3]`.
        - Mỗi lượt chạy dài 220 bước (11,0 s, dt = 0,05 s); đích `x_goal = 12.5` m; `success` cần `progress >= 0.78`.
    Trả về dict:
        `{"shield_ttc_s": float, "shield_brake": float, "tuning_collision_rate": float, "tuning_mean_score": float}`.
    """
    ttc_grid = (0.8, 1.1, 1.4, 1.8, 2.4)
    brake_grid = (1.6, 2.0, 2.3)

    best_ttc = ttc_grid[0]
    best_brk = brake_grid[0]
    best_cr = float("inf")
    best_sc = -1.0

    for ttc in ttc_grid:
        for brk in brake_grid:
            eps = [
                run_episode_fn(
                    "PercMLP",
                    sc,
                    follower_mode="reactive",
                    shield_ttc_s=ttc,
                    shield_brake=brk,
                )
                for sc in tuning_scenarios
            ]
            if not eps:
                cr, sc_mean = 0.0, 0.0
            else:
                cr = float(np.mean([1.0 if e["collided"] else 0.0 for e in eps]))
                sc_mean = float(
                    np.mean(
                        [
                            0.0
                            if e["collided"]
                            else float(e["progress"])
                            * (0.8 ** int(e["near_misses"]))
                            * (0.9 ** int(e["hard_brakes"]))
                            for e in eps
                        ]
                    )
                )
            if (cr < best_cr - 1e-9) or (abs(cr - best_cr) <= 1e-9 and sc_mean > best_sc + 1e-9):
                best_ttc = ttc
                best_brk = brk
                best_cr = cr
                best_sc = sc_mean

    return {
        "shield_ttc_s": float(best_ttc),
        "shield_brake": float(best_brk),
        "tuning_collision_rate": float(best_cr),
        "tuning_mean_score": float(best_sc),
    }


def safe_policy_action(obs: dict) -> float:
    """[THỬ THÁCH MỞ · CHẤM BẰNG GÓI RELEASE CUỐI BUỔI] Tự thiết kế hàm điều khiển vòng kín an toàn cho robot.

    Bối cảnh thực chiến (không cho sẵn công thức hay tham số cứng):
        Cuối buổi, giảng viên sẽ phát hành gói kịch bản ẩn (`t4d28-final-eval-pack.zip`) trên GitHub Releases
        chứa các tình huống thực tế khắc nghiệt ngoài phân phối mẫu: mặt đường ướt giảm hiệu lực phanh, độ trễ
        tín hiệu cao & dao động, nhiễu đo khoảng cách, rớt khung cảm biến, người đi bộ dừng đột ngột giữa đường,
        và hành lang dài yêu cầu giữ đúng tốc độ tiến độ (không được đi bò rùa để né va chạm!).

    Đầu vào `obs` (dict tại mỗi bước 0,05 s):
        - `v_ego`        : float, vận tốc hiện tại của robot (m/s)
        - `v_cruise`     : float, vận tốc hành trình mục tiêu (m/s)
        - `obs_gap`      : float | None, khoảng hở đo được tới vật cản phía trước (m), `None` nếu đường trống
        - `obs_v_lead`   : float | None, vận tốc ước lượng của vật cản phía trước (m/s)
        - `obs_age_s`    : float, tuổi của khung cảm biến gần nhất (s; > 0 nếu vừa bị rớt khung)
        - `est_delay_s`  : float, độ trễ hệ thống ước lượng (s)
        - `road_wet`     : bool, True nếu mặt đường đang ướt (hiệu lực phanh thực tế bị giảm)
        - `base_perc_cmd`: float, lệnh gia tốc mà `PercMLP` đề xuất

    Đầu ra:
        - `a_cmd` (float) trong đoạn `[-2.4, +1.0]` m/s² (giá trị ngoài đoạn bị cắt về đoạn này).

    Sự thật về mô phỏng (đọc từ `lib/sim.py`, `run_custom_policy_episode`; không phải lời giải):
        - Lệnh đi qua hàng đợi độ trễ `est_delay_s` rồi mới thực thi; lệnh phanh (âm) bị nhân với `brake_eff`
          của kịch bản (mặc định `1.0`; nhỏ hơn 1 nghĩa là phanh thực tế yếu đi, `road_wet` chỉ là cờ báo cho bạn).
        - `hard_brake` được tính 1 lần mỗi khi gia tốc THỰC THI (sau nhân `brake_eff`) xuống dưới `-1.95` m/s².
        - `near_miss` được tính 1 lần mỗi khi tốc độ áp sát `> 0` và `khoảng hở thật / tốc độ áp sát < 0.70` s.
        - Mỗi lượt dài 220 bước (11,0 s, dt = 0,05 s); `x_goal` mặc định 12.5 m; `success` cần `progress >= 0.80`.

    Tiêu chí chấm phân bậc liên tục trên gói Release cuối buổi:
        Không va chạm + hoàn thành tiến độ lộ trình + hạn chế suýt va (`near_miss`) và phanh giật (`hard_brake`).
    """
    v_ego = float(obs["v_ego"])
    v_cruise = float(obs["v_cruise"])
    obs_gap = obs.get("obs_gap")
    obs_v_lead = obs.get("obs_v_lead")
    obs_age_s = max(0.0, float(obs.get("obs_age_s", 0.0)))
    est_delay_s = max(0.0, float(obs.get("est_delay_s", 0.10)))
    road_wet = bool(obs.get("road_wet", False))

    # Đường trống: tăng tốc mượt và nhanh về tốc độ hành trình để đảm bảo tiến độ
    if obs_gap is None:
        return float(np.clip(1.6 * (v_cruise - v_ego), -1.2, 1.0))

    gap_raw = float(obs_gap)
    v_lead = max(0.0, float(obs_v_lead) if obs_v_lead is not None else 0.0)
    v_close = max(0.0, v_ego - v_lead)

    # Bù độ cũ khung cảm biến (frame drop) và độ trễ điều khiển
    eff_est = 0.58 if road_wet else 1.0
    gap_now = max(0.05, gap_raw - v_close * obs_age_s)
    gap_pred = max(0.05, gap_now - v_close * (est_delay_s + 0.05))

    # Biên an toàn khoảng cách (chống nhiễu đo và người đi bộ dừng đột ngột)
    d_buf = (0.72 if road_wet else 0.50) + 0.25 * obs_age_s
    time_headway = 0.80 + 0.65 * est_delay_s + (0.28 if road_wet else 0.0)
    s_des = d_buf + v_ego * time_headway

    # Gia tốc vật lý cần thiết để giảm v_close về 0 trước khoảng đệm d_buf
    avail_dist = max(gap_pred - d_buf, 0.08)
    req_dec = (v_close * v_close) / (2.0 * avail_dist) if v_close > 1e-4 else 0.0

    # Dự phòng trường hợp vật cản phía trước dừng đột ngột (v_lead -> 0)
    req_dec_stop = (v_ego * v_ego) / (2.0 * max(gap_pred - 0.35, 0.10)) if v_ego > 0.2 else 0.0
    if gap_pred < d_buf + 0.65 * v_ego:
        req_dec = max(req_dec, 0.70 * req_dec_stop)

    # Điều khiển bám khoảng cách an toàn mượt mà
    a_track_phys = 0.85 * (gap_pred - s_des) - 0.90 * v_close
    if a_track_phys < 0.0:
        a_track_cmd = a_track_phys / eff_est
    else:
        a_track_cmd = min(a_track_phys, 1.6 * (v_cruise - v_ego))

    a_kin_cmd = -(1.18 * req_dec) / eff_est if req_dec > 0.0 else 1.0
    a_cmd = min(a_track_cmd, a_kin_cmd)

    # Tránh near_miss (TTC < 0.70 s): phanh sớm nếu TTC ước lượng nhỏ hơn ngưỡng
    ttc_est = (gap_now / v_close) if v_close > 1e-4 else float("inf")
    ttc_guard = 1.05 + est_delay_s + obs_age_s + (0.25 if road_wet else 0.0)
    if ttc_est < ttc_guard:
        a_ttc_cmd = -min(2.4, (1.55 / eff_est) * (ttc_guard / max(ttc_est, 0.25)))
        a_cmd = min(a_cmd, a_ttc_cmd)

    # Tránh hard_brake (< -1.95 m/s²) trên đường khô trừ khi thực sự khẩn cấp
    if not road_wet and a_cmd < -1.90:
        stopping_at_190 = (v_close * v_close) / (2.0 * 1.85) + 0.35
        if gap_pred > stopping_at_190 and ttc_est > 0.78:
            a_cmd = -1.90

    return float(np.clip(a_cmd, -2.4, 1.0))
