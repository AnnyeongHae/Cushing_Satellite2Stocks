# Cushing_Satellite2Stocks

**Public Verification Artifact for Paper 1 (v5.0): Multi-Axis Spaceborne SAR and Uncertainty-Aware Filtering for Weekly Crude Oil Inventory Nowcasting at Cushing, Oklahoma**

This repository provides the clean, audit-ready public verification panel, standalone reproduction script, publication figures, and manuscript for **Paper 1 (v5.0)** (`paper1_uncertainty_fusion/`).

---

## Quick Verification (One Command)

```bash
pip install -r requirements.txt
python paper1_uncertainty_fusion/scripts/reproduce_paper1_v5.py
```

Running the script reproduces all standalone **Table 1** metrics (`RMSE`, `MAE`, Pearson $r$, Directional Hit Rate), pass-regime breakdowns, and Newey–West (`lag=1`) Diebold–Mariano tests directly from `paper1_uncertainty_fusion/data/paper1_v5_weekly_evaluation_panel.csv`.

---

## Verified Standalone Benchmark Summary (Table 1 Scope)

| Model Specification | Full WF RMSE (`n=376`, 2019–2026) | Full WF MAE | Full WF Hit% | Late-Period RMSE (`n=98`, 2025–2026) | Late-Period Hit% |
|---|---:|---:|---:|---:|---:|
| **M0: AR(1)** | 1,245.4 kbbl | 952.2 kbbl | 63.56% | 1,115.3 kbbl | 57.14% |
| **M1: Ground Only** | 1,225.8 kbbl | 949.7 kbbl | 65.16% | 1,101.5 kbbl | 60.20% |
| **M3: SAR + Lagged EIA** | 1,011.4 kbbl | 775.4 kbbl | 74.73% | 929.2 kbbl | 74.49% |
| **M4: Dual-Track U-FUSE (Standalone)** | **985.2 kbbl** | **755.7 kbbl** | **74.73%** | **884.4 kbbl** | **73.47%** |

- **Diebold–Mariano (`M4 vs M1`)**: Full WF `DM = -4.628 (p < 0.0001***)` | Late-Period `DM = -2.197 (p = 0.0280*)`.

---

## Repository Structure

```text
Cushing_Satellite2Stocks/
├── paper1_uncertainty_fusion/
│   ├── data/
│   │   └── paper1_v5_weekly_evaluation_panel.csv   # 376-week verification panel (M0/M1/M3/M4)
│   ├── figures/
│   │   ├── fig1_v5_sar_double_bounce_physics.png
│   │   ├── fig2_v5_bw_pipeline_architecture.png
│   │   ├── fig3_v5_constellation_and_eia813.png
│   │   └── fig4_v5_6model_ablation_and_victory.png
│   ├── manuscript/
│   │   └── Paper1_Submission_v5_Final.md
│   └── scripts/
│       └── reproduce_paper1_v5.py
├── paper2_price_formation/                         # Reserved for future research
├── paper3_wti_forecasting/                         # Reserved for future research
├── requirements.txt
└── LICENSE
```

---

## Data Dictionary & Integrity Checksum

- **File**: `paper1_uncertainty_fusion/data/paper1_v5_weekly_evaluation_panel.csv` (`376` rows, `2019-09-06` to `2026-11-13`)
- **SHA-256**: `b0b8f47a06f09a941e3b237ba761d571ed1be68cc94b4946fb68ae64f950660a`

| Column | Type | Description |
|---|---|---|
| `fri_dt` | `YYYY-MM-DD` | EIA reporting week-ending Friday date |
| `wed_dt` | `YYYY-MM-DD` | EIA Weekly Petroleum Status Report release date (Wednesday) |
| `eval_window` | `string` | `early_2019_2024` (`n=278`) or `late_2025_2026` (`n=98`) |
| `y_delta_kbbl` | `float` | Official EIA weekly change in Cushing, OK crude oil stocks (`WCESTUS1`, kbbl) |
| `pred_m0_ar1` | `float` | M0 expanding-window AR(1) weekly change forecast (kbbl) |
| `pred_m1_ground` | `float` | M1 Ground-Only expanding-window Ridge forecast (kbbl) |
| `pred_m3_sar_lageia` | `float` | M3 SAR + Lagged EIA forecast (kbbl) |
| `pred_m4_ufuse` | `float` | M4 Standalone Dual-Track U-FUSE forecast (kbbl) |
| `pelyr_fresh_flag` | `int (0/1)` | Calendar indicator (`1` = fresh external optical/SAR update week, `0` = stale week) |

---

## Third-Party Data Non-Redistribution & Proprietary Scope Policy

1. **External Benchmark Data (Pelyr)**: To respect third-party licensing and terms of use, raw Pelyr CSV files and derived `M2` (Pelyr-Index Ridge) / `M5` (Combined Ridge) weekly series are **not redistributed** in this repository. Researchers wishing to independently replicate external benchmark comparisons may obtain the public index directly from [Pelyr Oil Storage Research](https://pelyr.com/research/oil-storage/).
2. **Primary Public Data Sources**:
   - Sentinel-1 IW SLC imagery: ESA Copernicus / Alaska Satellite Facility (ASF) Vertex (`https://search.asf.alaska.edu/`)
   - Weekly Cushing crude oil stocks & Form EIA-813 capacity: U.S. Energy Information Administration (`https://www.eia.gov/petroleum/supply/weekly/`)
   - Surface meteorology (METAR): Iowa Environmental Mesonet (IEM) (`https://mesonet.agron.iastate.edu/request/download.phtml`)
3. **Proprietary Scope Disclosure**: The raw sub-pixel SAR extraction kernel, facility-level tank geolocation registry, and downstream proprietary forecasting engines are retained as commercial intellectual property and are not distributed in this public verification package.
