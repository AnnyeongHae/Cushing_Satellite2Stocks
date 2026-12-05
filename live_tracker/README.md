# Cushing Prospective Weekly Live Forecast & Anomaly Tracker

This directory maintains an **append-only, SHA-256 sealed prospective live forecast log** comparing **`M1: Ground Only`** vs. **`M4: Dual-Track U-FUSE`** prior to every Wednesday U.S. EIA Weekly Petroleum Status Report release.

## What is `sar_fresh_flag`?
- **`sar_fresh_flag = 1` (Fresh Week):** At least one Copernicus Sentinel-1 IW SLC overpass occurred over Cushing, Oklahoma within the 7 days preceding the Tuesday 21:00 UTC forecast cutoff (`sar_age_days <= 7.0`).
- **`sar_fresh_flag = 0` (Stale Week):** No Sentinel-1 overpass occurred in the preceding 7 days (e.g., during 12-day revisit gaps), so `M4` relies on continuous-time Kalman velocity propagation + ground fundamentals.
- Recording **both Fresh (`1`) and Stale (`0`) weeks** prospectively proves exactly which weeks satellite observations add measurable value over ground fundamentals.

## 100% Public Data Sources Collected Automatically
1. **Sentinel-1 Overpass Metadata:** Alaska Satellite Facility (ASF) Vertex Public API (`POINT(-96.767 35.985)`).
2. **Pass-Centered Airport Weather (`KCUH`):** Iowa Environmental Mesonet (IEM) FAA AWOS-3/METAR archive (12 h rainfall, max wind speed, min dewpoint spread around the latest SAR pass).
3. **Official Inventory Target:** U.S. EIA Weekly Petroleum Status Report (`WCESTUS1`, Cushing, OK commercial crude oil stocks).

> **Isolation Policy:** This tracker is strictly isolated from proprietary production codebases and never redistributes third-party commercial datasets.

## Two-Stage Weekly Workflow

### Stage 1 — Tuesday 21:00 UTC (Pre-Release Seal)
```bash
python live_tracker/scripts/log_tuesday_forecast.py --fri-dt YYYY-MM-DD --m1 <M1_KBBL> --m4 <M4_KBBL>
```
Appends one immutable, SHA-256 sealed row to `live_tracker/data/weekly_live_forecasts.csv`.

### Stage 2 — Wednesday Post-EIA (Reconciliation & Automatic Root-Cause Diagnosis)
```bash
python live_tracker/scripts/reconcile_wednesday_eia.py --fri-dt YYYY-MM-DD --actual-delta <EIA_DELTA_KBBL>
```
Computes `err_m1`, `err_m4`, `sar_abs_err_diff_kbbl = |err_M4| - |err_M1|` (negative = SAR win), and automatically generates `live_tracker/reports/anomaly_YYYY-MM-DD.md` whenever `|err_M4| >= 1,000 kbbl` (or directional miss with `|err_M4| >= 600 kbbl`), diagnosing orbital staleness (`STALE_ORBIT_GAP`), precipitation (`RAIN_ATTENUATION`), wind (`HIGH_WIND`), dew (`DEW_MOISTURE`), or extreme hub flow shocks (`EXTREME_FLOW_SHOCK`).
