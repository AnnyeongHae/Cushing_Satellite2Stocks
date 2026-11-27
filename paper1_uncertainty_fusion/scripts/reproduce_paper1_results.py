"""
Paper 1 Self-Contained Replication Script (True-Date Unified Baseline: 0.40R SAR Core + Adaptive Delta-Space Kalman)
Reproduces all Paper 1 empirical results strictly from ../data/:
  1. Form EIA-813 Capacity Reconciliation (2015-2024 MAE & MAPE)
  2. Out-of-Sample Evaluation (2017-2026 Full n=515, Post-2019 n=411, 2025-2026 Held-Out n=98):
     r, CRPS, MAE, Directional Hit%, 90% Coverage, PIT KS p-value, DM p-value vs Fund-GrpA
  3. Disjoint Ex-Ante Conviction Bins (<0.5M, 0.5-1.0M, 1.0-1.5M, >=1.5M) with 95% Wilson CI & Binomial p-values
"""
import math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path(__file__).resolve().parents[1]
DATA_DIR = BASE / "data"


def crps_gaussian(y: np.ndarray, mu: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    sigma = np.maximum(sigma, 1e-6)
    z = (y - mu) / sigma
    return sigma * (z * (2.0 * stats.norm.cdf(z) - 1.0) + 2.0 * stats.norm.pdf(z) - 1.0 / math.sqrt(math.pi))


def dm_test_ae(y: np.ndarray, mu_m: np.ndarray, mu_b: np.ndarray) -> tuple[float, float]:
    d = np.abs(y - mu_m) - np.abs(y - mu_b)
    n = len(d)
    if n < 10:
        return np.nan, np.nan
    v = np.var(d, ddof=1)
    if v <= 1e-12:
        return 0.0, 1.0
    t = np.mean(d) / math.sqrt(v / n)
    return float(t), float(2.0 * stats.t.sf(abs(t), df=n - 1))


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    denom = 1.0 + z**2 / n
    center = (p + z**2 / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z**2 / (4.0 * n)) / n) / denom
    return max(0.0, center - half) * 100.0, min(1.0, center + half) * 100.0


def eval_series(y: np.ndarray, mu: np.ndarray, sigma: np.ndarray, mu_bench: np.ndarray = None) -> dict:
    m = np.isfinite(y) & np.isfinite(mu) & np.isfinite(sigma)
    y, mu, sigma = y[m], mu[m], np.maximum(sigma[m], 1.0)
    crps_v = crps_gaussian(y, mu, sigma)
    lo, hi = mu - 1.6448536 * sigma, mu + 1.6448536 * sigma
    out = {
        "n": int(len(y)),
        "r": float(np.corrcoef(y, mu)[0, 1]),
        "CRPS": float(np.mean(crps_v)),
        "MAE": float(np.mean(np.abs(y - mu))),
        "Hit%": float(np.mean(np.sign(y) == np.sign(mu)) * 100.0),
        "Cov90%": float(np.mean((y >= lo) & (y <= hi)) * 100.0),
        "PIT_p": float(stats.kstest(stats.norm.cdf((y - mu) / sigma), "uniform").pvalue),
    }
    if mu_bench is not None:
        _, out["DM_p"] = dm_test_ae(y, mu, mu_bench[m])
    return out


def main():
    life = pd.read_csv(DATA_DIR / "cushing_tank_lifecycle_annual.csv")
    eia_valid = life.dropna(subset=["eia_net_shell_kbbl"])
    cap_mae = float(np.mean(np.abs(eia_valid["est_shell_kbbl"] - eia_valid["eia_net_shell_kbbl"])))
    cap_mape = float(np.mean(np.abs(eia_valid["est_shell_kbbl"] - eia_valid["eia_net_shell_kbbl"]) / eia_valid["eia_net_shell_kbbl"]) * 100.0)
    print(f"=== 1. Form EIA-813 Capacity Validation (2015-2024, n={len(eia_valid)}) ===")
    print(f"  Net Shell MAE = {cap_mae:.1f} kbbl | MAPE = {cap_mape:.2f}%")

    df = pd.read_csv(DATA_DIR / "cushing_weekly_replication_panel.csv")
    n = len(df)
    cols = ["pred_ar1", "pred_fund_p4", "pred_fund_grpa", "pred_level_kf", "pred_constk", "pred_ufuse"]
    sigs = {c: np.full(n, np.nan) for c in cols}
    bufs = {c: [] for c in cols}
    for i in range(n):
        for c in cols:
            if pd.notna(df.loc[i, c]):
                sigs[c][i] = float(np.std(bufs[c], ddof=1)) if len(bufs[c]) >= 25 else 1150.0
                if pd.notna(df.loc[i, "y_delta_kbbl"]):
                    bufs[c].append(float(df.loc[i, "y_delta_kbbl"]) - float(df.loc[i, c]))

    splits = [
        ("2017-2026 Full (n=515)", df["fri_dt"] >= "2017-01-01"),
        ("Post-2019 (n=411)", df["fri_dt"] >= "2019-01-01"),
        ("2025-2026 Held-Out (n=98)", df["fri_dt"] >= "2025-01-01"),
    ]
    for sname, mask in splits:
        sub = df[mask].dropna(subset=["y_delta_kbbl", "pred_ufuse"])
        y = sub["y_delta_kbbl"].values
        bench = sub["pred_fund_grpa"].values
        print(f"\n=== 2. Model Comparison: {sname} (actual n={len(sub)}) ===")
        for label, c in [
            ("B0: AR(1)", "pred_ar1"),
            ("B1: Fund-P4", "pred_fund_p4"),
            ("B2: Fund-GrpA", "pred_fund_grpa"),
            ("B3: Level-KF", "pred_level_kf"),
            ("B4: ConstK-KF", "pred_constk"),
            ("U-FUSE (Ours)", "pred_ufuse"),
        ]:
            r = eval_series(y, sub[c].values, sigs[c][sub.index], mu_bench=bench)
            print(f"  {label:16s} | r={r['r']:+.4f} | CRPS={r['CRPS']:6.1f} | MAE={r['MAE']:6.1f} | Hit={r['Hit%']:5.2f}% | Cov90={r['Cov90%']:5.1f}% | PIT_p={r['PIT_p']:.3f} | DM_p={r.get('DM_p', np.nan):.4f}")

    sub17 = df[df["fri_dt"] >= "2017-01-01"].dropna(subset=["y_delta_kbbl", "pred_ufuse"])
    p_abs = sub17["pred_ufuse"].abs()
    print("\n=== 3. U-FUSE Disjoint Ex-Ante Conviction Bins (2017-2026, n=515) ===")
    for lbl, bmask in [
        ("< 0.5M", p_abs < 500),
        ("0.5-1.0M", (p_abs >= 500) & (p_abs < 1000)),
        ("1.0-1.5M", (p_abs >= 1000) & (p_abs < 1500)),
        (">= 1.5M", p_abs >= 1500),
    ]:
        s = sub17[bmask]
        k = int((np.sign(s["y_delta_kbbl"]) == np.sign(s["pred_ufuse"])).sum())
        nt = len(s)
        lo, hi = wilson_ci(k, nt)
        p_val = float(stats.binomtest(k, nt, 0.5, alternative="greater").pvalue)
        print(f"  {lbl:10s}: {k:3d}/{nt:3d} = {k/nt*100:5.2f}% (95% CI [{lo:4.1f}%, {hi:4.1f}%], p={p_val:.2e})")


if __name__ == "__main__":
    main()
