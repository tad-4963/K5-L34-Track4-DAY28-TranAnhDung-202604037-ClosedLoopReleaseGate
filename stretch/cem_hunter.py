"""ST2 (+5 điểm) · Săn kịch bản thất bại hiếm của PercMLP_plus bằng Cross-Entropy Method (CEM) vs Monte Carlo đều."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))

from lib import sim  # noqa: E402
from starter.scenarios import min_ttc  # noqa: E402


def eval_point(v_init: float, gap_cut: float, extra_delay_s: float) -> dict:
    sc = {
        "v_init": float(v_init),
        "t_cut": 2.0,
        "gap_cut": float(gap_cut),
        "v_lead": 0.05,
    }
    ep = sim.run_episode(
        "PercMLP_plus",
        sc,
        follower_mode="reactive",
        extra_delay_s=float(extra_delay_s),
    )
    ttc = min_ttc(ep["gaps_m"], ep["ego_speeds"], ep["lead_speeds"])
    collided = bool(ep["collided"])
    is_failure = collided or (ttc < 0.4)
    # Hàm mục tiêu càng nhỏ càng nguy hiểm: va chạm -> -1.0, ngược lại -> min_ttc (cắt ở 10.0 s)
    obj = -1.0 if collided else float(min(ttc, 10.0))
    return {
        "v_init": float(v_init),
        "gap_cut": float(gap_cut),
        "extra_delay_s": float(extra_delay_s),
        "collided": collided,
        "min_ttc_s": float(ttc) if math.isfinite(ttc) else 999.0,
        "is_failure": bool(is_failure),
        "objective": obj,
    }


def run_uniform_mc(
    bounds: np.ndarray,
    budget: int = 120,
    seed: int = 42,
) -> list[dict]:
    rng = np.random.default_rng(seed)
    lo, hi = bounds[:, 0], bounds[:, 1]
    pts = rng.uniform(lo, hi, size=(budget, 3))
    return [eval_point(p[0], p[1], p[2]) for p in pts]


def run_cem(
    bounds: np.ndarray,
    budget: int = 120,
    n_iters: int = 6,
    elite_frac: float = 0.25,
    seed: int = 42,
) -> list[dict]:
    """Cross-Entropy Method tìm vùng (v_init, gap_cut, extra_delay_s) nguy hiểm nhất trong đúng `budget` lượt gọi."""
    rng = np.random.default_rng(seed)
    lo, hi = bounds[:, 0], bounds[:, 1]
    span = hi - lo

    mu = 0.5 * (lo + hi)
    sigma = 0.35 * span
    min_sigma = 0.04 * span

    per_iter = budget // n_iters
    remainder = budget - per_iter * n_iters
    history: list[dict] = []

    for it in range(n_iters):
        n_samp = per_iter + (1 if it < remainder else 0)
        if it == 0:
            # Vòng đầu rải đều trên toàn miền để thăm dò không bị mù góc
            samples = rng.uniform(lo, hi, size=(n_samp, 3))
        else:
            samples = rng.normal(loc=mu, scale=sigma, size=(n_samp, 3))
            samples = np.clip(samples, lo, hi)

        batch = [eval_point(p[0], p[1], p[2]) for p in samples]
        history.extend(batch)

        n_elite = max(3, int(round(n_samp * elite_frac)))
        order = np.argsort([r["objective"] for r in batch])
        elites = samples[order[:n_elite]]
        mu = 0.75 * np.mean(elites, axis=0) + 0.25 * mu
        sigma = np.maximum(0.75 * np.std(elites, axis=0) + 0.25 * sigma, min_sigma)

    return history


def summarize_search(records: list[dict]) -> dict:
    n = len(records)
    fails = [r for r in records if r["is_failure"]]
    crashes = [r for r in records if r["collided"]]
    best = min(records, key=lambda r: (r["objective"], r["min_ttc_s"]))
    first_fail_idx = next((i + 1 for i, r in enumerate(records) if r["is_failure"]), None)
    delays = np.array([r["extra_delay_s"] for r in records], dtype=float)
    fail_flags = np.array([1.0 if r["is_failure"] else 0.0 for r in records], dtype=float)
    if np.std(delays) > 1e-9 and np.std(fail_flags) > 1e-9:
        delay_corr = float(np.corrcoef(delays, fail_flags)[0, 1])
    else:
        delay_corr = 0.0
    return {
        "budget_calls": n,
        "failures_found": len(fails),
        "failure_rate": round(len(fails) / n, 4) if n else 0.0,
        "collisions_found": len(crashes),
        "first_failure_eval": first_fail_idx,
        "delay_failure_corr": round(delay_corr, 4),
        "worst_case": {
            "v_init": round(best["v_init"], 3),
            "gap_cut": round(best["gap_cut"], 3),
            "extra_delay_s": round(best["extra_delay_s"], 3),
            "collided": best["collided"],
            "min_ttc_s": round(best["min_ttc_s"], 4),
        },
    }


def run_st2(budget: int = 120, seed: int = 42) -> dict:
    domains = {
        "cp3_domain_delay_0_to_0.2s": np.array([[1.4, 2.0], [1.4, 3.4], [0.0, 0.20]]),
        "cp3_domain_delay_0_to_0.8s": np.array([[1.4, 2.0], [1.4, 3.4], [0.0, 0.80]]),
        "tight_gap_delay_0_to_0.2s": np.array([[1.4, 2.2], [0.8, 3.0], [0.0, 0.20]]),
    }
    out = {}
    for name, bounds in domains.items():
        mc_rec = run_uniform_mc(bounds, budget=budget, seed=seed)
        cem_rec = run_cem(bounds, budget=budget, n_iters=6, elite_frac=0.25, seed=seed)
        mc_sum = summarize_search(mc_rec)
        cem_sum = summarize_search(cem_rec)
        speedup = (
            round(cem_sum["failures_found"] / mc_sum["failures_found"], 2)
            if mc_sum["failures_found"] > 0
            else float("inf") if cem_sum["failures_found"] > 0 else 1.0
        )
        out[name] = {
            "bounds": {
                "v_init": bounds[0].tolist(),
                "gap_cut": bounds[1].tolist(),
                "extra_delay_s": bounds[2].tolist(),
            },
            "uniform_mc": mc_sum,
            "cem": cem_sum,
            "cem_over_mc_failure_ratio": speedup,
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="ST2: CEM Failure Hunter vs Uniform Monte Carlo")
    ap.add_argument("--budget", type=int, default=120)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    out = run_st2(budget=args.budget, seed=args.seed)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
