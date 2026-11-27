# Cushing_Satellite2Stocks

Open academic replication repository for the three-paper research program on **satellite-based physical crude oil storage estimation, uncertainty modeling, and energy market price formation**.

## Research Portfolio Structure

| Directory | Paper | Core Research Question | Status |
|:---|:---|:---|:---:|
| [`paper1_uncertainty_fusion/`](./paper1_uncertainty_fusion) | **Paper 1:** *Beyond Point Estimates: Uncertainty-Aware Satellite Data Fusion for Weekly Cushing Crude Oil Inventory Forecasting* | Does modeling tank-level SAR physical sensitivity and weather uncertainty improve out-of-sample weekly EIA inventory forecasting? | Active (Draft + Replication Package) |
| [`paper2_price_formation/`](./paper2_price_formation) | **Paper 2:** *Does Cushing Crude Oil Inventory Matter Beyond the WTI Delivery Point?* | Do Cushing and U.S. total inventories convey distinct information across WTI spot prices, M1–M2 spreads, and long-dated futures curves? | Planned |
| [`paper3_wti_forecasting/`](./paper3_wti_forecasting) | **Paper 3:** *The Incremental Value of Physical Inventory Information in WTI Futures Forecasting* | Does combining physical inventory signals with market variables generate incremental out-of-sample predictability for WTI futures? | Planned |

---

## Quick Start: Reproducing Paper 1

All Paper 1 empirical tables, Pure-MLE physics discovery checks, and ex-ante conviction tiers can be reproduced directly from the anonymized weekly replication panel (`paper1_uncertainty_fusion/data/`):

```bash
pip install -r requirements.txt
python paper1_uncertainty_fusion/scripts/reproduce_paper1_results.py
```

### Data & Privacy Notice
To respect third-party redistribution terms and operational security, raw Sentinel-1 SLC imagery (~63 GB from NASA ASF) and proprietary terminal-level coordinate databases are excluded. All open-data sources (NASA ASF Sentinel-1 SLC, U.S. EIA `W_EPC0_SAX_YCUOK_MBBLw` and Form EIA-813, Open-Meteo weather) are documented in `paper1_uncertainty_fusion/manuscript/Paper1_Manuscript_Draft_EN.md`, and the complete causal weekly replication panel (`2015–2026`, `n=610` weeks) is provided in CSV format.
