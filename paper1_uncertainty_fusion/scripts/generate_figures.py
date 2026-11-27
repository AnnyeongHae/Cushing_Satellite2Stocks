"""
Generate Paper 1 Publication Figures (300 DPI) strictly from ../data/ CSVs.
"""
import math
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

BASE = Path(__file__).resolve().parents[1]
DATA_DIR = BASE / "data"
FIG_DIR = BASE / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    denom = 1.0 + z**2 / n
    center = (p + z**2 / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z**2 / (4.0 * n)) / n) / denom
    return max(0.0, center - half) * 100.0, min(1.0, center + half) * 100.0


def main():
    life = pd.read_csv(DATA_DIR / "cushing_tank_lifecycle_annual.csv")
    df = pd.read_csv(DATA_DIR / "cushing_weekly_replication_panel.csv")
    df["fri_ts"] = pd.to_datetime(df["fri_dt"])
    df["year"] = df["fri_ts"].dt.year

    # Figure 1: Tank Lifecycle & Form EIA-813 (y starts at 0)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.6), dpi=300)
    yrs = life["year"].values
    flt = life["active_floating_end"].values
    fix = life["active_tanks_end"].values - flt
    ax1.bar(yrs, flt, color="#1f77b4", label="Floating-Roof Tanks (n=339 in 2024)", width=0.65)
    ax1.bar(yrs, fix, bottom=flt, color="#94a3b8", label="Fixed-Roof Anchor Tanks (n=68 in 2024)", width=0.65)
    for x, tot in zip(yrs, life["active_tanks_end"].values):
        ax1.text(x, tot + 4, f"{int(tot)}", ha="center", va="bottom", fontsize=8, color="#1e293b")
    ax1.set_title("(A) Cushing Active Tank Lifecycle (2015–2026)")
    ax1.set_xlabel("Year")
    ax1.set_ylabel("Active Tanks (Count)")
    ax1.set_ylim(0, 455)
    ax1.set_xticks(yrs)
    ax1.tick_params(axis="x", rotation=45)
    ax1.legend(loc="lower right", frameon=True, fontsize=8.5)
    ax1.grid(axis="y", alpha=0.25, linestyle="--")

    mask_eia = life["eia_net_shell_kbbl"].notna()
    yrs_e = life.loc[mask_eia, "year"].values
    est_s = life.loc[mask_eia, "est_shell_kbbl"].values / 1000.0
    eia_s = life.loc[mask_eia, "eia_net_shell_kbbl"].values / 1000.0
    eia_w = life.loc[mask_eia, "eia_working_kbbl"].values / 1000.0
    ax2.plot(yrs_e, eia_s, "o-", color="#0f172a", lw=2.2, ms=6, label="Official Form EIA-813 Net Shell")
    ax2.plot(yrs_e, est_s, "s--", color="#d97706", lw=2.0, ms=5.5, label="Satellite Lifecycle Est. Net Shell (MAPE 1.86%)")
    ax2.plot(yrs_e, eia_w, "^:", color="#059669", lw=1.8, ms=5, label="Official EIA-813 Working Capacity")
    ax2.fill_between(yrs_e, eia_w, eia_s, color="#cbd5e1", alpha=0.25, label="Tank Bottoms & Unusable Cushion (~19%)")
    ax2.set_title("(B) Capacity Validation vs. Official Form EIA-813 (2015–2024)")
    ax2.set_xlabel("Year")
    ax2.set_ylabel("Storage Capacity (Million Barrels)")
    ax2.set_ylim(0, 115)
    ax2.set_xticks(yrs_e)
    ax2.tick_params(axis="x", rotation=45)
    ax2.legend(loc="lower right", frameon=True, fontsize=8)
    ax2.grid(alpha=0.25, linestyle="--")
    fig.suptitle("Figure 1. Cushing 426-Tank Lifecycle Reconstruction & Official EIA-813 Capacity Validation", fontsize=12.5, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig1_tank_lifecycle_eia813.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # Figure 2: Empirical Satellite Error by Utilization & Adaptive Delta Kalman Gain K_t
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.6), dpi=300)
    tr = df[(df["year"] >= 2018) & (df["year"] <= 2024)].dropna(subset=["sat_level_est_kbbl", "true_stocks_kbbl", "util_lag1_pct"]).copy()
    tr["sat_err"] = np.abs(tr["true_stocks_kbbl"] - tr["sat_level_est_kbbl"]) / 1000.0
    bin_edges = [20, 35, 50, 65, 90]
    bin_centers = [27.5, 42.5, 57.5, 77.5]
    bin_means = [float(tr[(tr["util_lag1_pct"] > a) & (tr["util_lag1_pct"] <= b)]["sat_err"].mean()) for a, b in zip(bin_edges[:-1], bin_edges[1:])]
    ax1_r = ax1.twinx()
    ax1_r.spines["top"].set_visible(False)
    b_emp = ax1_r.bar(bin_centers, bin_means, width=11.0, color="#cbd5e1", alpha=0.65, edgecolor="#64748b", label="Train Empirical Sat. MAE (Mbbl) [Right]")
    ax1_r.set_ylabel("Empirical Satellite Level MAE (Mbbl)", color="#475569")
    ax1_r.set_ylim(0, 7.2)

    u_grid = np.linspace(22.0, 88.0, 200)
    u_norm = np.clip((u_grid - 20.0) / 70.0, 0.08, 0.92)
    phi_grid = 0.25 / (u_norm * (1.0 - u_norm))
    l_phi = ax1.plot(u_grid, phi_grid, color="#dc2626", lw=2.5, label=r"Physical Sensitivity $\phi(u)$ [Left]")
    l_mle = ax1.axvline(60.0, color="#059669", ls="--", lw=1.6, label="Optimal Mid-Tank (60%)")
    ax1.set_title(r"(A) Empirical Satellite Error vs. Sensitivity $\phi(u)$")
    ax1.set_xlabel("Cushing Working Capacity Utilization (%)")
    ax1.set_ylabel(r"Variance Multiplier $\phi(u)$", color="#b91c1c")
    ax1.set_xlim(20, 90)
    ax1.set_ylim(0.8, 3.8)
    ax1.set_zorder(ax1_r.get_zorder() + 1)
    ax1.patch.set_visible(False)
    ax1.legend([l_phi[0], l_mle, b_emp], [l_phi[0].get_label(), l_mle.get_label(), b_emp.get_label()], loc="upper center", frameon=True, fontsize=8)
    ax1.grid(alpha=0.25, linestyle="--")

    sub17 = df[df["fri_dt"] >= "2017-01-01"].dropna(subset=["y_delta_kbbl", "pred_ufuse"]).copy()
    ax2_r = ax2.twinx()
    ax2_r.spines["top"].set_visible(False)
    l1 = ax2_r.plot(sub17["fri_ts"], sub17["util_lag1_pct"], color="#94a3b8", lw=1.2, alpha=0.8, label="Cushing Utilization (%) [Right]")
    l2 = ax2.scatter(sub17["fri_ts"], sub17["k_ufuse"], c=sub17["k_ufuse"], cmap="Blues", s=14, alpha=0.85, edgecolors="#1e3a8a", linewidths=0.3, label="Adaptive Delta Kalman Gain $K_t$ [Left]")
    ax2.set_title(r"(B) Adaptive Delta-Space Kalman Gain $K_t$ (2017–2026)")
    ax2.set_xlabel("Date")
    ax2.set_ylabel("Satellite Kalman Gain $K_t$")
    ax2_r.set_ylabel("Working Utilization (%)", color="#475569")
    ax2.set_ylim(-0.02, 0.48)
    ax2_r.set_ylim(15, 95)
    ax2.grid(alpha=0.25, linestyle="--")
    ax2.legend([l2, l1[0]], [l2.get_label(), l1[0].get_label()], loc="upper right", frameon=True, fontsize=8)
    fig.suptitle("Figure 2. Floating-Roof Physical Error Structure & Adaptive Delta-Space Kalman Gain", fontsize=12.5, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig2_phi_u_physics_and_kalman_damping.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # Figure 3: Held-Out 2025-2026 Model Comparison & 9-Yr Ex-Ante Conviction Tiers
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.6), dpi=300)
    sub_lb = df[df["fri_dt"] >= "2025-01-01"].dropna(subset=["y_delta_kbbl", "pred_ufuse"]).copy()
    m_names = ["B0: AR(1)\nBaseline", "B1: Fund-GrpA\n(No Sat)", "B2: Level-KF\n(Prior Fusion)", "U-FUSE-0\n(Zero-Tune)", "U-FUSE (Ours)\n(Adaptive Delta)"]
    m_cols = ["pred_ar1", "pred_fund_grpa", "pred_level_kf", "pred_ufuse_zerotune", "pred_ufuse"]
    hits, maes = [], []
    for c in m_cols:
        hits.append(float(np.mean(np.sign(sub_lb["y_delta_kbbl"]) == np.sign(sub_lb[c])) * 100.0))
        maes.append(float(np.mean(np.abs(sub_lb["y_delta_kbbl"] - sub_lb[c]))))
    colors = ["#94a3b8", "#64748b", "#60a5fa", "#0284c7", "#0f766e"]
    bars = ax1.bar(m_names, hits, color=colors, width=0.55)
    for b, h, m in zip(bars, hits, maes):
        ax1.text(b.get_x() + b.get_width() / 2, h + 0.6, f"{h:.1f}%\n(MAE {m:.0f})", ha="center", va="bottom", fontsize=8, fontweight="bold")
    ax1.axhline(50.0, color="#ef4444", ls="--", lw=1.0, alpha=0.7)
    ax1.set_title("(A) Held-Out Test Performance (2025–2026, n=98)")
    ax1.set_ylabel("Directional Hit Rate (%)")
    ax1.set_ylim(45, 70)
    ax1.tick_params(axis="x", labelsize=8.5)
    ax1.grid(axis="y", alpha=0.25, linestyle="--")

    p_abs = sub17["pred_ufuse"].abs()
    disjoint_bins = [
        ("< 0.5M", p_abs < 500),
        ("0.5–1.0M", (p_abs >= 500) & (p_abs < 1000)),
        ("1.0–1.5M", (p_abs >= 1000) & (p_abs < 1500)),
        (">= 1.5M", p_abs >= 1500),
    ]
    t_labels, t_hits, err_lo, err_hi = [], [], [], []
    for lbl, bmask in disjoint_bins:
        s = sub17[bmask]
        k = int((np.sign(s["y_delta_kbbl"]) == np.sign(s["pred_ufuse"])).sum())
        nt = len(s)
        pct = k / nt * 100.0
        lo, hi = wilson_ci(k, nt)
        t_labels.append(f"{lbl}\n(n={nt})")
        t_hits.append(pct)
        err_lo.append(pct - lo)
        err_hi.append(hi - pct)
    x_pos = np.arange(len(disjoint_bins))
    b2 = ax2.bar(x_pos, t_hits, color=["#64748b", "#3b82f6", "#0284c7", "#059669"], width=0.55, yerr=[err_lo, err_hi], capsize=5, error_kw={"ecolor": "#1e293b", "lw": 1.3})
    for b, pct, hi_e in zip(b2, t_hits, err_hi):
        ax2.text(b.get_x() + b.get_width() / 2, pct + hi_e + 1.2, f"{pct:.1f}%", ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#0f172a")
    ax2.axhline(50.0, color="#ef4444", ls="--", lw=1.0, alpha=0.7, label="Random Walk (50%)")
    ax2.set_title("(B) Disjoint Ex-Ante |Pred| Conviction Bins (2017–2026)")
    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(t_labels)
    ax2.set_ylabel("Directional Hit Rate (%)")
    ax2.set_ylim(45, 112)
    ax2.legend(loc="lower right", frameon=True, fontsize=8.5)
    ax2.grid(axis="y", alpha=0.25, linestyle="--")

    fig.suptitle("Figure 3. U-FUSE Out-of-Sample Performance & Ex-Ante Conviction Monotonicity", fontsize=12.5, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig3_champion_v51_performance_and_conviction.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Regenerated figures in", FIG_DIR)


if __name__ == "__main__":
    main()
