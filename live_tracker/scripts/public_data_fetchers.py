"""Public-data fetchers for the Cushing Weekly Live Forecast Tracker.

Strictly uses 100% PUBLIC sources (zero proprietary code, zero third-party redistribution):
1. Alaska Satellite Facility (ASF) Vertex API -> Latest Sentinel-1 IW SLC passes over Cushing, OK
2. Iowa Environmental Mesonet (IEM) ASOS/METAR API -> Cushing Municipal Airport (KCUH) weather
3. U.S. EIA Open Data -> Official weekly Cushing crude oil stocks (WCESTUS1)
"""
from __future__ import annotations

import csv
import io
import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

# Cushing, OK hub approximate center (public geographic coordinate)
CUSHING_WKT = "POINT(-96.767 35.985)"
ASF_SEARCH_URL = "https://api.daac.asf.alaska.edu/services/search/param"
IEM_ASOS_URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
EIA_XLS_URL = "https://www.eia.gov/dnav/pet/hist_xls/WCESTUS1w.xls"

USER_AGENT = "CushingSatellite2Stocks-LiveTracker/1.0 (Academic Verification)"


def _http_get_text(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_latest_sentinel1_pass(as_of_utc: datetime | None = None, lookback_days: int = 24) -> dict[str, Any]:
    """Query public ASF Vertex API for the latest Sentinel-1 IW SLC pass over Cushing."""
    now = as_of_utc or datetime.now(timezone.utc)
    start = now - timedelta(days=lookback_days)
    params = urllib.parse.urlencode({
        "platform": "Sentinel-1A,Sentinel-1B,Sentinel-1C,Sentinel-1D",
        "processingLevel": "SLC",
        "beamMode": "IW",
        "intersectsWith": CUSHING_WKT,
        "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "output": "jsonlite",
        "maxResults": "25",
    })
    url = f"{ASF_SEARCH_URL}?{params}"
    try:
        raw = _http_get_text(url, timeout=25)
        data = json.loads(raw)
        results = data.get("results", [])
        if not results:
            return {
                "status": "no_pass_found",
                "latest_pass_utc": "",
                "platform": "",
                "sar_age_days": None,
                "sar_fresh_flag": 0,
            }
        # Sort by startTime descending
        results.sort(key=lambda r: r.get("startTime", ""), reverse=True)
        top = results[0]
        pass_str = top.get("startTime", "")
        pass_dt = datetime.fromisoformat(pass_str.replace("Z", "+00:00"))
        age_days = round((now - pass_dt).total_seconds() / 86400.0, 2)
        granule = top.get("granuleName", "")
        platform = top.get("platform") or (granule[:3] if granule else "")
        return {
            "status": "ok",
            "latest_pass_utc": pass_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "platform": platform,
            "granule": granule,
            "sar_age_days": age_days,
            "sar_fresh_flag": 1 if age_days <= 7.0 else 0,
        }
    except Exception as exc:
        return {
            "status": f"fetch_error: {type(exc).__name__}",
            "latest_pass_utc": "",
            "platform": "",
            "sar_age_days": None,
            "sar_fresh_flag": 0,
        }


def fetch_kcuh_weather_window(center_utc: datetime, hours_back: int = 12, hours_forward: int = 1) -> dict[str, Any]:
    """Query public IEM ASOS/METAR archive for KCUH (Cushing Municipal Airport) weather."""
    t0 = center_utc - timedelta(hours=hours_back)
    t1 = center_utc + timedelta(hours=hours_forward)
    params = urllib.parse.urlencode({
        "station": "CUH",
        "data": "tmpc,dwpc,sknt,p01m",
        "year1": t0.year, "month1": t0.month, "day1": t0.day,
        "year2": t1.year, "month2": t1.month, "day2": t1.day,
        "tz": "Etc/UTC",
        "format": "onlycomma",
        "latlon": "no",
        "elev": "no",
        "missing": "empty",
        "trace": "0.0001",
        "direct": "no",
        "report_type": "3",
    })
    url = f"{IEM_ASOS_URL}?{params}"
    try:
        raw = _http_get_text(url, timeout=25)
        reader = csv.DictReader(io.StringIO(raw))
        rains, winds, spreads = [], [], []
        n_obs = 0
        for row in reader:
            v = row.get("valid", "")
            if not v:
                continue
            try:
                obs_dt = datetime.strptime(v, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if not (t0 <= obs_dt <= t1):
                continue
            n_obs += 1
            if row.get("p01m"):
                rains.append(float(row["p01m"]))
            if row.get("sknt"):
                winds.append(float(row["sknt"]))
            if row.get("tmpc") and row.get("dwpc"):
                spreads.append(float(row["tmpc"]) - float(row["dwpc"]))
        return {
            "status": "ok" if n_obs > 0 else "no_obs",
            "n_obs": n_obs,
            "rain_12h_mm": round(sum(rains), 2) if rains else 0.0,
            "max_wind_kt": round(max(winds), 1) if winds else None,
            "min_dew_spread_c": round(min(spreads), 1) if spreads else None,
        }
    except Exception as exc:
        return {
            "status": f"fetch_error: {type(exc).__name__}",
            "n_obs": 0,
            "rain_12h_mm": None,
            "max_wind_kt": None,
            "min_dew_spread_c": None,
        }
