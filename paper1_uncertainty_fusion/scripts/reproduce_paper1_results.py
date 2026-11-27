"""
Paper 1 Self-Contained Replication Script (v5.3 Baseline: 0.40R SAR Core + Adaptive Delta-Space Kalman)
Reproduces all Paper 1 empirical results strictly from the public CSV files in ../data/:
  1. Form EIA-813 Capacity Reconciliation (2015-2024 MAE & MAPE)
  2. Pure-MLE State-Space Discovery (U-shaped utilization error, rainfall attenuation, EIA noise)
  3. Out-of-Sample Evaluation (2017-2026 Full n=515, 2025-2026 Held-Out n=98, Fresh-Pass Held-Out n=76):
     r, CRPS, MAE, Directional Hit%, 90% Coverage, PIT KS p-value, DM p-value vs Fund-GA
  4. Ex-Ante Conviction Tiers (|Pred| >= 0, 0.5M, 1.0M, 1.5M) with 95% Wilson CI & Binomial p-values
"""
import math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import optimize, stats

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
    df["year"] = pd.to_datetime(df["fri_dt"]).dt.year
    df["u_scaled"] = (df["util_lag1_pct"].fillna(50.0) - 50.0) / 25.0
    df["log_precip"] = np.log1p(df["precip_2d_mm"].fillna(0.0).clip(lower=0.0))

    n = len(df)
    cols = ["pred_ar1", "pred_fund_grpa", "pred_level_kf", "pred_fixed_delta", "pred_ufuse_zerotune", "pred_ufuse"]
    sigs = {c: np.full(n, np.nan) for c in cols}
    bufs = {c: [] for c in cols}
    for i in range(n):
        for c in cols:
            if pd.notna(df.loc[i, c]):
                sigs[c][i] = float(np.std(bufs[c], ddof=1)) if len(bufs[c]) >= 25 else 1150.0
                if pd.notna(df.loc[i, "y_delta_kbbl"]):
                    bufs[c].append(float(df.loc[i, "y_delta_kbbl"]) - float(df.loc[i, c]))

    # Pure-MLE State-Space Discovery (Train 2018-2024 ONLY)
    def run_mle(params):
        log_q, log_reia, beta, g0, g1, u_mid, g2 = params
        Q, R_eia = math.exp(log_q), math.exp(log_reia)
        mu_o, sig_o = np.full(n, np.nan), np.full(n, np.nan)
        nll, cnt = 0.0, 0
        for i in range(n):
            yr = df.loc[i, "year"]
            pf = df.loc[i, "pred_fund_grpa"]
            if yr < 2017 or not pd.notna(pf):
                continue
            mu_p = beta * float(pf)
            z = df.loc[i, "sat_d7_gated_kbbl"]
            if pd.notna(z):
                R_s = math.exp(np.clip(g0 + g1 * ((df.loc[i, "u_scaled"] - u_mid) ** 2) + g2 * df.loc[i, "log_precip"], 10.0, 24.0))
                K = Q / (Q + R_s)
                mu_post, P_post = (1.0 - K) * mu_p + K * float(z), (1.0 - K) * Q
            else:
                mu_post, P_post = mu_p, Q
            var_p = P_post + R_eia
            mu_o[i], sig_o[i] = mu_post, math.sqrt(var_p)
            if 2018 <= yr <= 2024 and pd.notna(df.loc[i, "y_delta_kbbl"]):
                nll += 0.5 * (math.log(2.0 * math.pi * var_p) + ((float(df.loc[i, "y_delta_kbbl"]) - mu_post) ** 2) / var_p)
                cnt += 1
        return mu_o, sig_o, nll / max(cnt, 1)

    opt = optimize.minimize(
        lambda p: run_mle(p)[2],
        np.array([13.8, 11.5, 1.0, 15.0, 0.5, 0.0, 0.5]),
        method="L-BFGS-B",
        bounds=[(10.0, 17.0), (6.0, 15.0), (0.7, 1.2), (11.0, 21.0), (0.0, 4.0), (-0.8, 0.8), (0.0, 4.0)],
    )
    mu_mle, sig_mle, _ = run_mle(opt.x)
    df["mu_mle"], sigs["mu_mle"] = mu_mle, sig_mle
    print("\n=== 2. Pure-MLE Discovered Physics (Train <2025 ONLY) ===")
    print(f"  Optimal Util = {50.0 + opt.x[5]*25.0:.1f}% | U-shape g1 = {opt.x[4]:.3f} | Rain g2 = {opt.x[6]:.3f} | sigma_EIA = {math.sqrt(math.exp(opt.x[1])):.1f} kbbl")

    splits = [
        ("2017-2026 Full (n=515)", df["fri_dt"] >= "2017-01-01"),
        ("2025-2026 Held-Out (n=98)", df["fri_dt"] >= "2025-01-01"),
        ("2025-2026 Fresh Sat (n=76)", (df["fri_dt"] >= "2025-01-01") & (df["sat_d7_gated_kbbl"].notna())),
    ]
    for sname, mask in splits:
        sub = df[mask].dropna(subset=["y_delta_kbbl", "pred_ufuse"])
        y = sub["y_delta_kbbl"].values
        bench = sub["pred_fund_grpa"].values
        print(f"\n=== 3. Model Comparison: {sname} (actual n={len(sub)}) ===")
        for label, c in [
            ("B0: AR(1)", "pred_ar1"),
            ("B1: Fund-GrpA", "pred_fund_grpa"),
            ("B2: Level-KF", "pred_level_kf"),
            ("B3: Fixed-Delta", "pred_fixed_delta"),
            ("U-FUSE-0 (ZeroTune)", "pred_ufuse_zerotune"),
            ("U-FUSE (Ours)", "pred_ufuse"),
        ]:
            r = eval_series(y, sub[c].values, sigs[c][sub.index], mu_bench=bench)
            print(f"  {label:20s} | r={r['r']:+.4f} | CRPS={r['CRPS']:6.1f} | MAE={r['MAE']:6.1f} | Hit={r['Hit%']:5.2f}% | Cov90={r['Cov90%']:5.1f}% | PIT_p={r['PIT_p']:.3f} | DM_p={r.get('DM_p', np.nan):.4f}")

    sub17 = df[df["fri_dt"] >= "2017-01-01"].dropna(subset=["y_delta_kbbl", "pred_ufuse"])
    print("\n=== 4. U-FUSE Ex-Ante Conviction Tiers (2017-2026, n=515) ===")
    for thr in [0, 500, 1000, 1500]:
        s = sub17[sub17["pred_ufuse"].abs() >= thr]
        k = int((np.sign(s["y_delta_kbbl"]) == np.sign(s["pred_ufuse"])).sum())
        nt = len(s)
        lo, hi = wilson_ci(k, nt)
        p_val = float(stats.binomtest(k, nt, 0.5, alternative="greater").pvalue)
        print(f"  |Pred| >= {thr:4d} kbbl: {k:3d}/{nt:3d} = {k/nt*100:5.2f}% (95% CI [{lo:4.1f}%, {hi:4.1f}%], p={p_val:.2e})")

    sub_lb = df[df["fri_dt"] >= "2025-01-01"].dropna(subset=["y_delta_kbbl", "pred_ufuse"])
    s_lb15 = sub_lb[sub_lb["pred_ufuse"].abs() >= 1500]
    k_lb = int((np.sign(s_lb15["y_delta_kbbl"]) == np.sign(s_lb15["pred_ufuse"])).sum())
    print(f"  Held-Out 2025-2026 |Pred| >= 1500 kbbl: {k_lb}/{len(s_lb15)} = {k_lb/len(s_lb15)*100:.1f}%")


if __name__ == "__main__":
    main()
