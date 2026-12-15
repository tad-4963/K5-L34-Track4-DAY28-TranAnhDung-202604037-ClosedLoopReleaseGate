"""ST1 (+5 điểm) · So sánh độ rộng khoảng tin cậy 95 % giữa Episode Bootstrap và Scene-Cluster Bootstrap."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))

from lib import sim  # noqa: E402
from lib.io import load_pack  # noqa: E402
from starter.diagnosis import scene_cluster_bootstrap_ci, wilson_interval  # noqa: E402


def episode_bootstrap_ci(
    ep_success: np.ndarray,
    n_boot: int = 2000,
    seed: int = 42,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """Bootstrap mức từng lượt/khung (giả định độc lập i.i.d.)."""
    ep = np.asarray(ep_success, dtype=float).ravel()
    rng = np.random.default_rng(seed)
    n = len(ep)
    idx = rng.integers(0, n, size=(n_boot, n))
    rates = np.mean(ep[idx], axis=1)
    lo, hi = np.percentile(rates, [100.0 * (alpha / 2.0), 100.0 * (1.0 - alpha / 2.0)])
    return float(lo), float(hi)


def intraclass_correlation(ep_success: np.ndarray, cluster_ids: np.ndarray) -> float:
    """Ước lượng hệ số tương quan nội cụm (ICC) để đo mức phụ thuộc trong cùng một cảnh."""
    ep = np.asarray(ep_success, dtype=float).ravel()
    cids = np.asarray(cluster_ids).ravel()
    uniq = np.unique(cids)
    grand_mean = float(np.mean(ep))
    var_total = float(np.var(ep, ddof=1))
    if var_total <= 1e-12:
        return 0.0
    k = len(ep) / len(uniq)
    ss_between = sum(np.sum(cids == c) * (float(np.mean(ep[cids == c])) - grand_mean) ** 2 for c in uniq)
    ss_within = sum(float(np.sum((ep[cids == c] - np.mean(ep[cids == c])) ** 2)) for c in uniq)
    ms_between = ss_between / max(1, len(uniq) - 1)
    ms_within = ss_within / max(1, len(ep) - len(uniq))
    denom = ms_between + (k - 1.0) * ms_within
    return float((ms_between - ms_within) / denom) if denom > 1e-12 else 0.0


def run_st1(data_dir: Path, n_boot: int = 2000, seed: int = 42) -> dict:
    pack = load_pack(data_dir)
    S = pack.scenarios
    n = len(S["v_init"])
    cluster_ids = np.asarray(S["cluster_id"])
    n_clusters = int(len(np.unique(cluster_ids)))

    sc_list = [
        {
            "v_init": float(S["v_init"][i]),
            "t_cut": float(S["t_cut"][i]),
            "gap_cut": float(S["gap_cut"][i]),
            "v_lead": float(S["v_lead"][i]),
            "gap_rear": float(S["gap_rear"][i]),
        }
        for i in range(n)
    ]

    configs = {
        "v1 (SafeRule + det-v1)": ("SafeRule", S["v1_delay"], S["v1_missed"]),
        "v2_monolith (PercMLP + det-v2)": ("PercMLP", S["v2_delay"], S["v2_missed"]),
        "v2_dagger_only (PercMLP_plus + det-v2)": ("PercMLP_plus", S["v2_delay"], S["v2_missed"]),
        "v2_staged_patch (PercMLP_plus + det-v2p)": ("PercMLP_plus", S["v2_patched_delay"], S["v2_patched_missed"]),
    }

    rows = {}
    for label, (planner, d_arr, m_arr) in configs.items():
        ep_s = np.array(
            [
                1.0
                if sim.run_episode(
                    planner,
                    sc_list[i],
                    follower_mode="reactive",
                    det_detect_delay_s=float(d_arr[i]),
                    det_missed=bool(m_arr[i]),
                )["success"]
                else 0.0
                for i in range(n)
            ],
            dtype=float,
        )
        rows[label] = _summarize(ep_s, cluster_ids, n_boot=n_boot, seed=seed)

    # Thêm 1 ca đối chứng có tương quan theo cảnh mạnh (12 cụm đạt 4/4, 3 cụm trượt 0/4 -> tỷ lệ 80%)
    # để minh họa rõ hiện tượng khoảng i.i.d. hẹp giả tạo khi các khung trong cùng đoạn phố 10 s phụ thuộc nhau.
    corr_ep = np.array([1.0 if int(c) < 12 else 0.0 for c in cluster_ids], dtype=float)
    rows["correlated_scene_demo (12/15 cụm đạt)"] = _summarize(corr_ep, cluster_ids, n_boot=n_boot, seed=seed)

    return {
        "n_episodes": n,
        "n_clusters": n_clusters,
        "n_boot": n_boot,
        "seed": seed,
        "results": rows,
    }


def _summarize(ep_s: np.ndarray, cluster_ids: np.ndarray, n_boot: int, seed: int) -> dict:
    k = int(np.sum(ep_s))
    n = len(ep_s)
    rate = float(k / n)
    w_lo, w_hi = wilson_interval(k, n, z=1.96)
    e_lo, e_hi = episode_bootstrap_ci(ep_s, n_boot=n_boot, seed=seed)
    c_lo, c_hi = scene_cluster_bootstrap_ci(ep_s, cluster_ids, n_boot=n_boot, seed=seed)
    e_w = e_hi - e_lo
    c_w = c_hi - c_lo
    return {
        "success_rate": round(rate, 4),
        "icc": round(intraclass_correlation(ep_s, cluster_ids), 4),
        "wilson_95": [round(w_lo, 4), round(w_hi, 4)],
        "wilson_width": round(w_hi - w_lo, 4),
        "episode_boot_95": [round(e_lo, 4), round(e_hi, 4)],
        "episode_width": round(e_w, 4),
        "cluster_boot_95": [round(c_lo, 4), round(c_hi, 4)],
        "cluster_width": round(c_w, 4),
        "width_ratio_cluster_over_episode": round(c_w / e_w, 3) if e_w > 1e-9 else 1.0,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="ST1: Scene-Cluster Bootstrap vs Episode Bootstrap")
    ap.add_argument("--data", default="data/my_data")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    out = run_st1(LAB / args.data, n_boot=args.n_boot, seed=args.seed)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
