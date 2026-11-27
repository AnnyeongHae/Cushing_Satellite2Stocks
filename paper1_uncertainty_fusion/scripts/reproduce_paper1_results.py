"""
Paper 1 Self-Contained Replication Script
Reproduces all Paper 1 empirical results strictly from the public CSV files in ../data/:
  1. Form EIA-813 Capacity Reconciliation (2015-2024 MAE & MAPE = 1.79%)
  2. Pure-MLE State-Space Discovery (U-shaped utilization error, rainfall attenuation, EIA noise)
  3. Out-of-Sample Evaluation (2018-2026 Full, 2024-2026 OOS, 2025-2026 Held-Out):
     r, CRPS, MAE, Directional Hit%, 90% Coverage, PIT KS p-value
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


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    denom = 1.0 + z**2 / n
    center = (p + z**2 / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z**2 / (4.0 * n)) / n) / denom
    return max(0.0, center - half) * 100.0, min(1.0, center + half) * 100.0


def eval_series(y: np.ndarray, mu: np.ndarray, sigma: np.ndarray) -> dict:
    m = np.isfinite(y) & np.isfinite(mu) & np.isfinite(sigma)
    y, mu, sigma = y[m], mu[m], np.maximum(sigma[m], 1.0)
    crps_v = crps_gaussian(y, mu, sigma)
    lo, hi = mu - 1.6448536 * sigma, mu + 1.6448536 * sigma
    return {
        "n": int(len(y)),
        "r": float(np.corrcoef(y, mu)[0, 1]),
        "CRPS": float(np.mean(crps_v)),
        "MAE": float(np.mean(np.abs(y - mu))),
        "Hit%": float(np.mean(np.sign(y) == np.sign(mu)) * 100.0),
        "Cov90%": float(np.mean((y >= lo) & (y <= hi)) * 100.0),
        "PIT_p": float(stats.kstest(stats.norm.cdf((y - mu) / sigma), "uniform").pvalue),
    }


def main():
    life = pd.read_csv(DATA_DIR / "cushing_tank_lifecycle_annual.csv")
    eia_valid = life.dropna(subset=["eia_net_shell_kbbl"])
    cap_mae = float(np.mean(np.abs(eia_valid["est_shell_kbbl"] - eia_valid["eia_net_shell_kbbl"])))
    cap_mape = float(np.mean(np.abs(eia_valid["est_shell_kbbl"] - eia_valid["eia_net_shell_kbbl"]) / eia_valid["eia_net_shell_kbbl"]) * 100.0)
    print(f"=== 1. Form EIA-813 Capacity Validation (2015-2024, n={len(eia_valid)}) ===")
    print(f"  Net Shell MAE = {cap_mae:.1f} kbbl | MAPE = {cap_mape:.2f}%")

    df = pd.read_csv(DATA_DIR / "cushing_weekly_replication_panel.csv")
    df["year"] = pd.to_datetime(df["fri_dt"]).dt.year
    df["lag1_delta"] = df["y_delta_kbbl"].shift(1)
    df["u_scaled"] = (df["util_lag1_pct"].fillna(50.0) - 50.0) / 25.0
    df["log_precip"] = np.log1p(df["precip_2d_mm"].fillna(0.0).clip(lower=0.0))

    # Causal AR(1) and expanding residual sigmas
    n = len(df)
    ar1_mu = np.full(n, np.nan)
    cols = ["ar1_mu", "pred_fund_p4", "pred_static_kf", "pred_ufuse"]
    sigs = {c: np.full(n, np.nan) for c in cols}
    bufs = {c: [] for c in cols}

    for i in range(n):
        if df.loc[i, "year"] >= 2017:
            past = df.iloc[:i][["y_delta_kbbl", "lag1_delta"]].dropna()
            if len(past) >= 30 and pd.notna(df.loc[i, "lag1_delta"]):
                Xa = np.column_stack([np.ones(len(past)), past["lag1_delta"].values])
                ya = past["y_delta_kbbl"].values
                ba, _, _, _ = np.linalg.lstsq(Xa, ya, rcond=None)
                ar1_mu[i] = float(ba[0] + ba[1] * df.loc[i, "lag1_delta"])
        df.loc[i, "ar1_mu"] = ar1_mu[i]
        for c in cols:
            if pd.notna(df.loc[i, c]):
                sigs[c][i] = float(np.std(bufs[c], ddof=1)) if len(bufs[c]) >= 25 else 1150.0
                if pd.notna(df.loc[i, "y_delta_kbbl"]):
                    bufs[c].append(float(df.loc[i, "y_delta_kbbl"]) - float(df.loc[i, c]))

    # Pure-MLE State-Space Discovery (Train 2018-2023 ONLY)
    def run_mle(params):
        log_q, log_reia, beta, g0, g1, u_mid, g2 = params
        Q, R_eia = math.exp(log_q), math.exp(log_reia)
        mu_o, sig_o = np.full(n, np.nan), np.full(n, np.nan)
        nll, cnt = 0.0, 0
        for i in range(n):
            yr = df.loc[i, "year"]
            pf = df.loc[i, "pred_fund_grpa"]
            if yr < 2018 or not pd.notna(pf):
                continue
            mu_p = beta * float(pf)
            z = df.loc[i, "sat_d7_kbbl"]
            if pd.notna(z) and abs(z) < 6000.0:
                R_s = math.exp(np.clip(g0 + g1 * ((df.loc[i, "u_scaled"] - u_mid) ** 2) + g2 * df.loc[i, "log_precip"], 10.0, 24.0))
                K = Q / (Q + R_s)
                mu_post, P_post = (1.0 - K) * mu_p + K * float(z), (1.0 - K) * Q
            else:
                mu_post, P_post = mu_p, Q
            var_p = P_post + R_eia
            mu_o[i], sig_o[i] = mu_post, math.sqrt(var_p)
            if 2018 <= yr <= 2023 and pd.notna(df.loc[i, "y_delta_kbbl"]):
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

    print("\n=== 2. Pure-MLE Discovered Physics (Train 2018-2023 ONLY) ===")
    print(f"  Optimal Util = {50.0 + opt.x[5]*25.0:.1f}% | U-shape g1 = {opt.x[4]:.3f} | Rain g2 = {opt.x[6]:.3f} | sigma_EIA = {math.sqrt(math.exp(opt.x[1])):.1f} kbbl")

    for sname, mask in [("2018-2026 Full", df["year"] >= 2018), ("2024-2026 OOS", df["year"] >= 2024), ("2025-2026 Held-Out", df["year"] >= 2025)]:
        sub = df[mask].dropna(subset=["y_delta_kbbl", "pred_ufuse"])
        y = sub["y_delta_kbbl"].values
        print(f"\n=== 3. Model Comparison: {sname} (n={len(sub)}) ===")
        for label, c in [("B0: AR(1)", "ar1_mu"), ("B1: Fund-P4", "pred_fund_p4"), ("B3: Static-KF", "pred_static_kf"), ("U-FUSE-MLE", "mu_mle"), ("U-FUSE (Ours)", "pred_ufuse")]:
            r = eval_series(y, sub[c].values, sigs[c][sub.index])
            print(f"  {label:15s} | r={r['r']:+.3f} | CRPS={r['CRPS']:6.1f} | MAE={r['MAE']:6.1f} | Hit={r['Hit%']:5.1f}% | Cov90={r['Cov90%']:5.1f}% | PIT_p={r['PIT_p']:.3f}")

    sub18 = df[df["year"] >= 2018].dropna(subset=["y_delta_kbbl", "pred_ufuse"])
    print("\n=== 4. U-FUSE Ex-Ante Conviction Tiers (2018-2026, n=463) ===")
    for thr in [0, 500, 1000, 1500]:
        s = sub18[sub18["pred_ufuse"].abs() >= thr]
        k = int((np.sign(s["y_delta_kbbl"]) == np.sign(s["pred_ufuse"])).sum())
        nt = len(s)
        lo, hi = wilson_ci(k, nt)
        p_val = float(stats.binomtest(k, nt, 0.5, alternative="greater").pvalue)
        print(f"  |Pred| >= {thr:4d} kbbl: {k:3d}/{nt:3d} = {k/nt*100:5.1f}% (95% CI [{lo:4.1f}%, {hi:4.1f}%], p={p_val:.2e})")


if __name__ == "__main__":
    main()
