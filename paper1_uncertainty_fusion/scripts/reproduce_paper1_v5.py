"""Reproduce Paper 1 (v5.0) standalone benchmark metrics from the public weekly panel.

Scope & Data Governance:
- Verifies Table 1 standalone models (M0: AR(1), M1: Ground Only, M3: SAR + Lagged EIA,
  M4: Dual-Track U-FUSE) over the Full Walk-Forward window (2019-09-06 to 2026-11-13, n=376)
  and the Retrospective Late-Period Walk-Forward window (2025-01-03 to 2026-11-13, n=98).
- Computes Newey-West (lag=1) Diebold-Mariano tests comparing M4 and M3 against M1/M0,
  plus Fresh vs. Stale pass-regime breakdowns.
- Third-party Pelyr benchmark data (M2, M5) are intentionally NOT redistributed here;
  researchers may obtain the public index directly from https://pelyr.com/research/oil-storage/.

Usage:
    python paper1_uncertainty_fusion/scripts/reproduce_paper1_v5.py
    python paper1_uncertainty_fusion/scripts/reproduce_paper1_v5.py --plot
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats


DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "paper1_v5_weekly_evaluation_panel.csv"

MODELS = [
    ("M0: AR(1)", "pred_m0_ar1"),
    ("M1: Ground Only", "pred_m1_ground"),
    ("M3: SAR + Lagged EIA", "pred_m3_sar_lageia"),
    ("M4: Dual-Track U-FUSE", "pred_m4_ufuse"),
]


def diebold_mariano_nw1(y: np.ndarray, p1: np.ndarray, p2: np.ndarray) -> tuple[float, float]:
    """Two-sided Diebold-Mariano test on squared forecast errors with Newey-West lag=1."""
    d = (y - p1) ** 2 - (y - p2) ** 2
    n = len(d)
    mean_d = float(np.mean(d))
    var_d = float(np.var(d, ddof=1))
    if n > 2:
        cov1 = float(np.mean((d[1:] - mean_d) * (d[:-1] - mean_d)))
        lrv = max(1e-12, var_d + 2.0 * 0.5 * cov1)
    else:
        lrv = max(1e-12, var_d)
    stat = mean_d / np.sqrt(lrv / n)
    pval = float(2.0 * (1.0 - stats.norm.cdf(abs(stat))))
    return float(stat), pval


def compute_metrics(sub: pd.DataFrame, col: str) -> dict[str, float]:
    y = sub["y_delta_kbbl"].to_numpy(dtype=float)
    p = sub[col].to_numpy(dtype=float)
    err = p - y
    fresh = sub["pelyr_fresh_flag"].to_numpy(dtype=int) == 1
    stale = ~fresh
    return {
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "mae": float(np.mean(np.abs(err))),
        "r": float(np.corrcoef(y, p)[0, 1]),
        "hit_pct": float(((p >= 0) == (y >= 0)).mean() * 100.0),
        "fresh_rmse": float(np.sqrt(np.mean(err[fresh] ** 2))),
        "stale_rmse": float(np.sqrt(np.mean(err[stale] ** 2))),
    }


def print_window_report(title: str, sub: pd.DataFrame) -> None:
    print(f"\n{'=' * 88}")
    print(f"{title} (n={len(sub)}, {sub['fri_dt'].min()} to {sub['fri_dt'].max()})")
    print(f"{'=' * 88}")
    print(f"{'Model':24s} | {'RMSE':>7s} | {'MAE':>7s} | {'r':>7s} | {'Hit%':>7s} | {'Fresh':>7s} | {'Stale':>7s}")
    print("-" * 88)
    for label, col in MODELS:
        m = compute_metrics(sub, col)
        print(
            f"{label:24s} | {m['rmse']:7.1f} | {m['mae']:7.1f} | {m['r']:+7.4f} "
            f"| {m['hit_pct']:6.2f}% | {m['fresh_rmse']:7.1f} | {m['stale_rmse']:7.1f}"
        )

    y = sub["y_delta_kbbl"].to_numpy(dtype=float)
    print("\nPairwise Diebold-Mariano Tests (Squared-Error Loss, Newey-West lag=1):")
    for lhs_name, lhs_col, rhs_name, rhs_col in [
        ("M4 (U-FUSE)", "pred_m4_ufuse", "M1 (Ground)", "pred_m1_ground"),
        ("M3 (SAR+LagEIA)", "pred_m3_sar_lageia", "M1 (Ground)", "pred_m1_ground"),
        ("M4 (U-FUSE)", "pred_m4_ufuse", "M0 (AR1)", "pred_m0_ar1"),
    ]:
        stat, pval = diebold_mariano_nw1(y, sub[lhs_col].to_numpy(dtype=float), sub[rhs_col].to_numpy(dtype=float))
        sig = "***" if pval < 0.001 else "**" if pval < 0.01 else "*" if pval < 0.05 else "ns"
        print(f"  {lhs_name:16s} vs {rhs_name:12s}: DM = {stat:+.3f}, p = {pval:.4f} ({sig})")


def make_plot(df: pd.DataFrame, out_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    late = df[df["eval_window"] == "late_2025_2026"]
    labels = ["M0:\nAR(1)", "M1:\nGround\nOnly", "M3:\nSAR +\nLag EIA", "M4:\nU-FUSE\n(Standalone)"]
    cols = ["#94a3b8", "#64748b", "#059669", "#0284c7"]
    x = np.arange(len(MODELS))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4))
    for ax, sub, title, ylim in [
        (ax1, df, f"(a) Full Walk-Forward (n={len(df)})", 1380),
        (ax2, late, f"(b) Late-Period Walk-Forward (n={len(late)})", 1250),
    ]:
        vals = [compute_metrics(sub, col)["rmse"] for _, col in MODELS]
        hits = [compute_metrics(sub, col)["hit_pct"] for _, col in MODELS]
        bars = ax.bar(x, vals, width=0.58, color=cols, edgecolor="#0f172a", lw=0.8)
        for b, v, h in zip(bars, vals, hits):
            ax.text(b.get_x() + b.get_width() / 2, v + 16, f"{v:,.1f}", ha="center", va="bottom", fontweight="bold", fontsize=9)
            ax.text(b.get_x() + b.get_width() / 2, v - 90, f"Hit\n{h:.1f}%", ha="center", va="center", color="white", fontweight="bold", fontsize=8)
        ax.set_title(title, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=8.5)
        ax.set_ylabel("Weekly Change RMSE (kbbl)")
        ax.set_ylim(0, ylim)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="y", linestyle="--", alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved standalone comparison chart to: {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Paper 1 v5.0 standalone benchmark metrics.")
    parser.add_argument("--plot", action="store_true", help="Also generate standalone RMSE comparison PNG.")
    args = parser.parse_args()

    sha256 = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()
    df = pd.read_csv(DATA_PATH)
    print(f"Loaded: {DATA_PATH.name} ({len(df)} rows)")
    print(f"SHA-256: {sha256}")

    print_window_report("FULL WALK-FORWARD (2019-2026)", df)
    print_window_report("RETROSPECTIVE LATE-PERIOD WALK-FORWARD (2025-2026)", df[df["eval_window"] == "late_2025_2026"])

    print(
        "\nNote: External Pelyr benchmark models (M2: Pelyr-Index Ridge, M5: Combined Ridge) are\n"
        "not redistributed in this repository to respect third-party data licensing. Download the\n"
        "public Pelyr index directly from https://pelyr.com/research/oil-storage/."
    )

    if args.plot:
        out_png = Path(__file__).resolve().parents[1] / "figures" / "reproduced_standalone_benchmark.png"
        make_plot(df, out_png)


if __name__ == "__main__":
    main()
