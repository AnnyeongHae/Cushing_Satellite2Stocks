"""Stage 1 (Tuesday 21:00 UTC): Log immutable pre-release M1 & M4 weekly forecast.

Appends a single timestamped, SHA-256 sealed row to:
    live_tracker/data/weekly_live_forecasts.csv

Captures 100% public context at the exact Tuesday cutoff:
- Latest Sentinel-1 SLC pass over Cushing (ASF Vertex API) -> sar_fresh_flag (1 if <=7d, else 0)
- Pass-centered KCUH (Cushing Municipal Airport) weather (IEM ASOS/METAR API)
- Pre-release M1 (Ground Only) and M4 (Dual-Track U-FUSE) point forecasts

Usage:
    python live_tracker/scripts/log_tuesday_forecast.py --fri-dt 2026-12-04 --m1 -450.0 --m4 -820.0
    python live_tracker/scripts/log_tuesday_forecast.py --fri-dt 2026-12-04 --dry-run
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from public_data_fetchers import fetch_kcuh_weather_window, fetch_latest_sentinel1_pass

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
FORECAST_CSV = DATA_DIR / "weekly_live_forecasts.csv"

FIELDNAMES = [
    "fri_dt",
    "wed_dt",
    "forecast_logged_utc",
    "pred_m1_ground_kbbl",
    "pred_m4_ufuse_kbbl",
    "sar_fresh_flag",
    "sar_age_days",
    "latest_sar_pass_utc",
    "latest_sar_platform",
    "kcuh_rain_12h_mm",
    "kcuh_max_wind_kt",
    "kcuh_min_dew_spread_c",
    "data_fetch_status",
    "sha256_seal",
]


def compute_seal(row: dict[str, object]) -> str:
    payload = json.dumps({k: row[k] for k in FIELDNAMES if k != "sha256_seal"}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def main() -> None:
    parser = argparse.ArgumentParser(description="Log Tuesday 21:00 UTC pre-release M1 & M4 forecast.")
    parser.add_argument("--fri-dt", required=True, help="EIA week-ending Friday date (YYYY-MM-DD).")
    parser.add_argument("--m1", type=float, default=None, help="M1 Ground-Only forecast (kbbl).")
    parser.add_argument("--m4", type=float, default=None, help="M4 Dual-Track U-FUSE forecast (kbbl).")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and print without writing CSV.")
    args = parser.parse_args()

    now_utc = datetime.now(timezone.utc)
    fri_dt = datetime.strptime(args.fri_dt, "%Y-%m-%d")
    wed_dt = (fri_dt + timedelta(days=5)).strftime("%Y-%m-%d")

    sar = fetch_latest_sentinel1_pass(now_utc)
    if sar["latest_pass_utc"]:
        pass_dt = datetime.fromisoformat(sar["latest_pass_utc"].replace("Z", "+00:00"))
    else:
        pass_dt = now_utc
    wx = fetch_kcuh_weather_window(pass_dt, hours_back=12, hours_forward=1)

    row = {
        "fri_dt": args.fri_dt,
        "wed_dt": wed_dt,
        "forecast_logged_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pred_m1_ground_kbbl": "" if args.m1 is None else round(args.m1, 2),
        "pred_m4_ufuse_kbbl": "" if args.m4 is None else round(args.m4, 2),
        "sar_fresh_flag": sar["sar_fresh_flag"],
        "sar_age_days": "" if sar["sar_age_days"] is None else sar["sar_age_days"],
        "latest_sar_pass_utc": sar["latest_pass_utc"],
        "latest_sar_platform": sar["platform"],
        "kcuh_rain_12h_mm": "" if wx["rain_12h_mm"] is None else wx["rain_12h_mm"],
        "kcuh_max_wind_kt": "" if wx["max_wind_kt"] is None else wx["max_wind_kt"],
        "kcuh_min_dew_spread_c": "" if wx["min_dew_spread_c"] is None else wx["min_dew_spread_c"],
        "data_fetch_status": f"asf:{sar['status']}|iem:{wx['status']}",
    }
    row["sha256_seal"] = compute_seal(row)

    print(json.dumps(row, indent=2))
    if args.dry_run:
        return

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    exists = FORECAST_CSV.exists() and FORECAST_CSV.stat().st_size > 0
    if exists:
        with FORECAST_CSV.open("r", encoding="utf-8", newline="") as f:
            existing_dates = {r["fri_dt"] for r in csv.DictReader(f)}
        if args.fri_dt in existing_dates:
            raise SystemExit(f"Immutable guard: fri_dt={args.fri_dt} already sealed in {FORECAST_CSV.name}.")

    with FORECAST_CSV.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if not exists:
            writer.writeheader()
        writer.writerow(row)
    print(f"SEALED -> {FORECAST_CSV} (sha256_seal={row['sha256_seal']})")


if __name__ == "__main__":
    main()
