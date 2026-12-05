"""Stage 2 (Wednesday post-EIA 10:30 ET): Reconcile actual EIA delta & diagnose large errors.

Computes exact M1 vs. M4 forecast errors, SAR incremental improvement (|err_M4| - |err_M1|),
directional hits, and—whenever |err_M4| >= threshold (default 1,000 kbbl) or direction misses
with |err_M4| >= 600 kbbl—automatically writes a structured root-cause report using public
Sentinel-1 pass freshness and KCUH airport weather diagnostics.

Usage:
    python live_tracker/scripts/reconcile_wednesday_eia.py --fri-dt 2026-12-04 --actual-delta -1200.0
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
FORECAST_CSV = BASE_DIR / "data" / "weekly_live_forecasts.csv"
RECON_CSV = BASE_DIR / "data" / "weekly_live_reconciliation.csv"
REPORT_DIR = BASE_DIR / "reports"

RECON_FIELDS = [
    "fri_dt",
    "wed_dt",
    "reconciled_utc",
    "eia_actual_delta_kbbl",
    "pred_m1_ground_kbbl",
    "pred_m4_ufuse_kbbl",
    "err_m1_kbbl",
    "err_m4_kbbl",
    "sar_abs_err_diff_kbbl",
    "hit_m1",
    "hit_m4",
    "sar_fresh_flag",
    "sar_age_days",
    "kcuh_rain_12h_mm",
    "kcuh_max_wind_kt",
    "anomaly_flag",
    "primary_cause_tag",
]


def classify_error_causes(fc: dict[str, str], actual: float, err_m1: float, err_m4: float) -> tuple[list[str], str]:
    causes: list[str] = []
    tags: list[str] = []

    fresh = int(fc.get("sar_fresh_flag") or 0)
    age = float(fc["sar_age_days"]) if fc.get("sar_age_days") else None
    rain = float(fc["kcuh_rain_12h_mm"]) if fc.get("kcuh_rain_12h_mm") else 0.0
    wind = float(fc["kcuh_max_wind_kt"]) if fc.get("kcuh_max_wind_kt") else 0.0
    dew = float(fc["kcuh_min_dew_spread_c"]) if fc.get("kcuh_min_dew_spread_c") else 9.9

    if fresh == 0:
        causes.append(
            f"**Stale Orbital Revisit Gap (`sar_fresh_flag=0`)**: Last Sentinel-1 pass was `{age}` days old "
            f"(`{fc.get('latest_sar_pass_utc', 'N/A')}`), forcing Kalman velocity extrapolation without a fresh target-week overpass."
        )
        tags.append("STALE_ORBIT_GAP")
    if rain >= 2.0:
        causes.append(
            f"**Precipitation / Surface Wetness at Overpass (`rain_12h={rain} mm`)**: Standing rainwater on floating roofs "
            f"or heavy atmospheric moisture near KCUH likely altered C-band backscatter despite weather-gated R_k inflation."
        )
        tags.append("RAIN_ATTENUATION")
    if wind >= 20.0:
        causes.append(
            f"**High Surface Wind (`max_wind={wind} kt`)**: Gusty conditions at KCUH may have induced surface roughness "
            f"variation on exposed roof water films."
        )
        tags.append("HIGH_WIND")
    if dew <= 1.5 and rain < 2.0:
        causes.append(
            f"**Condensation / Dew Risk (`min_dew_spread={dew} C`)**: Near-saturation humidity at ~00:28 UTC overpass "
            f"can create thin dew films on steel shells."
        )
        tags.append("DEW_MOISTURE")
    if abs(actual) >= 2500.0:
        causes.append(
            f"**Extreme Hub Inventory Shock (`actual={actual:+.1f} kbbl`)**: Large weekly pipeline/refinery flow surge "
            f"exceeding typical 1-sigma weekly volatility (~1,500 kbbl), where Ridge regularization intentionally shrinks extremes."
        )
        tags.append("EXTREME_FLOW_SHOCK")
    if abs(err_m4) > abs(err_m1) + 250.0:
        causes.append(
            f"**SAR-vs-Ground Divergence**: M4 error (`{err_m4:+.1f} kbbl`) exceeded M1 (`{err_m1:+.1f} kbbl`), "
            f"indicating an anomalous SAR innovation or post-pass intra-week inventory reversal before Friday close."
        )
        tags.append("POST_PASS_REVERSAL_OR_SAR_NOISE")

    if not causes:
        causes.append(
            "**Unexplained Residual / EIA Survey Noise**: No orbital staleness or KCUH weather anomaly detected; "
            "residual likely reflects post-pass late-week flows (after Sentinel-1 pass but before Friday close) or Form EIA-803 reporting noise."
        )
        tags.append("LATE_WEEK_FLOW_OR_SURVEY_NOISE")

    return causes, "+".join(tags)


def write_anomaly_report(
    fri_dt: str,
    fc: dict[str, str],
    actual: float,
    m1: float,
    m4: float,
    err_m1: float,
    err_m4: float,
    causes: list[str],
    primary_tag: str,
) -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    out = REPORT_DIR / f"anomaly_{fri_dt}.md"
    diff = abs(err_m4) - abs(err_m1)
    verdict = "M4 (SAR Fusion) outperformed M1" if diff < 0 else "M1 (Ground Only) outperformed M4"
    md = f"""# Weekly Forecast Anomaly & Root-Cause Report — `{fri_dt}`

- **EIA Release Date (Wed):** `{fc['wed_dt']}`
- **Pre-Release Seal (Tue UTC):** `{fc['forecast_logged_utc']}` (`sha256_seal={fc['sha256_seal']}`)
- **Primary Diagnosis Tag:** `{primary_tag}`

## 1. Quantitative Reconciliation (kbbl)

| Metric | Value |
| --- | ---: |
| Official EIA Weekly Change (`y_actual`) | **{actual:+.1f} kbbl** |
| `M1: Ground Only` Forecast / Error | {m1:+.1f} / `{err_m1:+.1f}` kbbl |
| `M4: Dual-Track U-FUSE` Forecast / Error | {m4:+.1f} / `{err_m4:+.1f}` kbbl |
| SAR Abs-Error Difference (`|err_M4| - |err_M1|`) | **`{diff:+.1f} kbbl`** ({verdict}) |

## 2. Public Satellite & KCUH Weather Context

- **Fresh Pass Flag (`sar_fresh_flag`):** `{fc['sar_fresh_flag']}` (`1` = Fresh <=7d, `0` = Stale)
- **Latest Sentinel-1 Pass:** `{fc.get('latest_sar_pass_utc', 'N/A')}` (`{fc.get('latest_sar_platform', 'N/A')}`, age `{fc.get('sar_age_days', 'N/A')}` days)
- **KCUH Airport Weather (12 h Pass Window):** Rain `{fc.get('kcuh_rain_12h_mm', 'N/A')} mm` | Max Wind `{fc.get('kcuh_max_wind_kt', 'N/A')} kt` | Min Dew Spread `{fc.get('kcuh_min_dew_spread_c', 'N/A')} C`

## 3. Automated Root-Cause Analysis

""" + "\n".join(f"- {c}" for c in causes) + "\n"
    out.write_text(md, encoding="utf-8")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Reconcile Wednesday EIA actual against Tuesday forecast.")
    parser.add_argument("--fri-dt", required=True, help="EIA week-ending Friday date (YYYY-MM-DD).")
    parser.add_argument("--actual-delta", required=True, type=float, help="Official EIA weekly Cushing change (kbbl).")
    parser.add_argument("--anomaly-kbbl", type=float, default=1000.0, help="Threshold for automatic root-cause report.")
    args = parser.parse_args()

    if not FORECAST_CSV.exists():
        raise SystemExit(f"No forecast log found at {FORECAST_CSV}. Run log_tuesday_forecast.py first.")

    with FORECAST_CSV.open("r", encoding="utf-8", newline="") as f:
        rows = {r["fri_dt"]: r for r in csv.DictReader(f)}
    if args.fri_dt not in rows:
        raise SystemExit(f"fri_dt={args.fri_dt} not found in {FORECAST_CSV.name}.")

    fc = rows[args.fri_dt]
    m1 = float(fc["pred_m1_ground_kbbl"])
    m4 = float(fc["pred_m4_ufuse_kbbl"])
    actual = float(args.actual_delta)
    err_m1 = round(m1 - actual, 2)
    err_m4 = round(m4 - actual, 2)
    sar_diff = round(abs(err_m4) - abs(err_m1), 2)
    hit_m1 = int((m1 >= 0) == (actual >= 0))
    hit_m4 = int((m4 >= 0) == (actual >= 0))

    is_anomaly = int(abs(err_m4) >= args.anomaly_kbbl or (hit_m4 == 0 and abs(err_m4) >= 600.0))
    causes, primary_tag = classify_error_causes(fc, actual, err_m1, err_m4)

    rec = {
        "fri_dt": args.fri_dt,
        "wed_dt": fc["wed_dt"],
        "reconciled_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "eia_actual_delta_kbbl": round(actual, 1),
        "pred_m1_ground_kbbl": m1,
        "pred_m4_ufuse_kbbl": m4,
        "err_m1_kbbl": err_m1,
        "err_m4_kbbl": err_m4,
        "sar_abs_err_diff_kbbl": sar_diff,
        "hit_m1": hit_m1,
        "hit_m4": hit_m4,
        "sar_fresh_flag": fc["sar_fresh_flag"],
        "sar_age_days": fc["sar_age_days"],
        "kcuh_rain_12h_mm": fc["kcuh_rain_12h_mm"],
        "kcuh_max_wind_kt": fc["kcuh_max_wind_kt"],
        "anomaly_flag": is_anomaly,
        "primary_cause_tag": primary_tag if is_anomaly else "WITHIN_NORMAL_BAND",
    }

    exists = RECON_CSV.exists() and RECON_CSV.stat().st_size > 0
    with RECON_CSV.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RECON_FIELDS)
        if not exists:
            writer.writeheader()
        writer.writerow(rec)

    print(f"RECONCILED {args.fri_dt}: actual={actual:+.1f} | err_M1={err_m1:+.1f} | err_M4={err_m4:+.1f} | diff={sar_diff:+.1f} | anomaly={is_anomaly}")
    if is_anomaly:
        rep = write_anomaly_report(args.fri_dt, fc, actual, m1, m4, err_m1, err_m4, causes, primary_tag)
        print(f"ANOMALY REPORT -> {rep}")


if __name__ == "__main__":
    main()
