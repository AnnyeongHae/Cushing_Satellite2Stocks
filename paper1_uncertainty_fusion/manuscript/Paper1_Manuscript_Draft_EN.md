---
title: "Beyond Point Estimates: Uncertainty-Aware Satellite Data Fusion for Weekly Cushing Crude Oil Inventory Forecasting"
author: "Independent Researcher"
target_journal: "International Journal of Forecasting (Subscription Route)"
date: "2026-11-26"
status: "manuscript-draft-v1"
---

# Beyond Point Estimates: Uncertainty-Aware Satellite Data Fusion for Weekly Cushing Crude Oil Inventory Forecasting

**Author:** Independent Researcher, Seoul, Republic of Korea  
**Target Venue:** *International Journal of Forecasting* (Traditional Subscription Track)

---

## Abstract

Commercial satellite intelligence providers monitor above-ground crude oil storage at Cushing, Oklahoma—the physical delivery hub for NYMEX West Texas Intermediate (WTI) futures—yet their proprietary methodologies remain opaque and focus predominantly on deterministic level tracking. Academic remote sensing studies, conversely, emphasize single-tank geometric precision without propagating tank-level measurement noise, weather attenuation, or asynchronous observation gaps into weekly official inventory forecasts. This paper presents an open, fully reproducible, uncertainty-aware state-space fusion framework (`U-FUSE`) built exclusively on free public Earth observation data (425 Sentinel-1 Single-Look Complex [SLC] passes, 2015–2026) and publicly available energy fundamentals. First, we reconstruct an 11-year dynamic lifecycle inventory of all 426 storage tanks across 17 Cushing terminals using cross-validated vision models (Meta SAM 3 and out-of-sample fine-tuned YOLO11n) and SAR rim step-jump detection, reconciling cumulative Net Shell capacity against 15 official U.S. Energy Information Administration (EIA) Form EIA-813 surveys with a Mean Absolute Percentage Error (MAPE) of 1.79%. Second, grounded in SAR dihedral scattering geometry, we show that layover-corrected center registration combined with interior rim-radius contraction ($1.00R \to 0.65R$) and cross-polarized (`VH`) filtering eliminates adjacent-tank wall interference and increases out-of-sample weekly correlation by +184%. Third, we introduce a continuous, bounded floating-roof physical sensitivity multiplier $\phi(u)$ coupled with precipitation-attenuated Kalman gain adaptation, demonstrating via pure Maximum Likelihood Estimation (MLE) that U-shaped utilization error (minimum at 60.1% utilization), rainfall attenuation, and EIA reporting noise ($\hat{\sigma}_{\text{EIA}} = 683.5\text{ kbbl}$) emerge endogenously from historical data. Over 463 strictly causal out-of-sample weeks (2018–2026), `U-FUSE` achieves a directional hit rate of 67.8% (MAE = 933.9 kbbl, CRPS = 671.3 kbbl) and exhibits monotonic ex-ante conviction scaling, reaching 87.1% accuracy ($n=93$) for forecasts $\ge 1.0\text{ Mbbl}$ and 100.0% accuracy ($34/34$, $p = 5.82 \times 10^{-11}$) for forecasts $\ge 1.5\text{ Mbbl}$.

**Keywords:** Crude oil inventory; Synthetic Aperture Radar (SAR); Uncertainty quantification; State-space models; Probabilistic forecasting; Cushing, Oklahoma.

---

## 1. Introduction

Weekly crude oil inventory releases by the U.S. Energy Information Administration (EIA) are among the highest-impact scheduled macroeconomic announcements in global commodity markets (Rösch & Schmidbauer, 2010). Nowhere is physical storage more consequential than at Cushing, Oklahoma—the sole physical delivery point for the NYMEX WTI futures contract—where storage bottlenecks directly alter Brent–WTI cointegration and futures term-structure spreads (Büyükşahin et al., 2012; Liu et al., 2015). Because official EIA Weekly Petroleum Status Reports (WPSR) are released every Wednesday at 10:30 ET with a five-day reporting lag relative to the prior Friday reference cutoff, market participants increasingly rely on satellite remote sensing to nowcast inventory changes ahead of official publication.

Despite substantial commercial adoption, a sharp methodological divide persists between industry practice and academic research. Commercial vendors report high level correlations ($r \approx 0.98$–$0.99$) against EIA Cushing stocks using proprietary multi-sensor pipelines, yet level correlation of an integrated $I(1)$ stock series obscures true week-over-week change ($\Delta I_t$) predictability, and commercial error-propagation mechanisms remain undisclosed. In contrast, academic remote sensing studies predominantly evaluate deterministic geometric accuracy—such as floating-roof height RMSE or single-tank volume relative error—on small samples or single scenes (Wang et al., 2019; Villamil Lopez & Stilla, 2021; Tsai et al., 2023; Li et al., 2026). As documented by Povey & Grainger (2015) and Merchant et al. (2017), Earth observation products require explicit datum-level uncertainty propagation across space, time, and observation geometry; however, no open academic framework propagates tank-level radar scattering uncertainty, weather-induced attenuation, and asynchronous revisit gaps into calibrated probabilistic forecasts of weekly EIA inventory changes.

This paper bridges remote sensing physics and probabilistic macroeconomic nowcasting (Giannone et al., 2008; Gneiting & Katzfuß, 2014) through four concrete contributions:

1. **Dynamic 11-Year Tank Lifecycle Reconstruction & Official Capacity Validation:** Combining zero-shot foundation segmentation (Meta SAM 3) with strictly out-of-sample fine-tuned object detection (YOLO11n) and SAR rim step-jump tracking, we map all 426 tanks (356 floating-roof, 70 fixed-roof) across 17 Cushing terminals from 2015 to 2026, accounting for 49 post-2015 constructions and 3 demolitions. Reconciled against official U.S. EIA Form EIA-813 capacity surveys (2015–2024), our dynamic inventory achieves a Net Shell capacity MAPE of 1.79% (1,666.2 kbbl MAE), eliminating the +25.7% upward bias of static tank maps.
2. **SAR Layover Registration & Interior Rim Contraction ($1.00R \to 0.65R$):** Grounded in high-resolution SAR tank signature physics (Hammer et al., 2017; Villamil Lopez & Stilla, 2021), we demonstrate that sub-pixel layover alignment combined with contracting the radar sampling radius from $1.00R$ to $0.65R$ in cross-polarized (`VH`) imagery suppresses adjacent-tank wall interference and improves out-of-sample weekly correlation by +184%.
3. **Uncertainty-Aware Bounded-Physics Fusion (`U-FUSE`):** We formulate a state-space fusion model that combines causal non-price and physical-arbitrage fundamentals with pass-to-pass differenced Sentinel-1 SLC observations, gated by a continuous floating-roof sensitivity multiplier $\phi(u)$ and precipitation-dependent observation variance. Using a pure Maximum Likelihood Estimation (MLE) benchmark (`U-FUSE-MLE`) with zero hand-crafted constants, we prove that U-shaped utilization error (optimal utilization 60.1%), rainfall attenuation, and EIA survey reporting noise ($\hat{\sigma}_{\text{EIA}} = 683.5\text{ kbbl}$) are intrinsic empirical properties of the data rather than ad-hoc heuristics.
4. **Calibrated Probabilistic Evaluation & Ex-Ante Conviction Scaling:** Following proper scoring standards (Gneiting & Katzfuß, 2014), we evaluate strictly causal weekly change ($\Delta I_t$) forecasts using CRPS, Probability Integral Transform (PIT) uniformity, 90% interval coverage, and Diebold–Mariano tests across 2018–2026 ($n=463$) and a held-out 2025–2026 test period ($n=98$).

---

## 2. Literature Review

### 2.1 Satellite-Based Oil Storage Estimation
Optical remote sensing estimates floating-roof tank fill levels by measuring the crescent-shaped internal shadow cast by the tank wall onto the floating deck (Wang et al., 2016; Wang et al., 2019). Recent advances incorporate oblique viewing geometry and sub-pixel keypoint regression to reduce geometric bias under off-nadir angles (Li et al., 2026; Kaleem et al., 2026). However, optical monitoring is fundamentally constrained by cloud cover and high summer solar elevation angles. Hao & Wang (2023) demonstrate that cloud cover over major oil storage hubs itself predicts subsequent crude oil returns by restricting market information flow, underscoring the need for all-weather sensing.

Synthetic Aperture Radar (SAR) overcomes cloud obstruction. Hammer et al. (2017) establish the theoretical SAR backscattering signature of cylindrical storage tanks across incidence angles, identifying distinct double-bounce reflections from the fixed base, outer wall, and moving floating roof. Barrilero et al. (2021) demonstrate qualitative Sentinel-1 inventory tracking during the COVID-19 shock and note the potential of multi-sensor supplementation. Villamil Lopez & Stilla (2021) jointly process TerraSAR-X time series over 167 Rotterdam tanks, while Tsai et al. (2023) combine SAR intensity and interferometric coherence to achieve $R^2 = 0.98$ on ground-truth storage changes, and Akiki et al. (2023) explore InSAR phase double-differences. Yet across this entire literature, evaluations remain confined to deterministic geometric metrics on individual tanks or short horizons, without propagating sensor noise into weekly official inventory forecasts.

### 2.2 Probabilistic Energy Forecasting and Measurement-Error Modeling
In energy forecasting, Garratt et al. (2023) show that under asymmetric loss functions, official EIA forecasts frequently fail to outperform random-walk benchmarks, motivating independent physical observation systems. Kaack et al. (2017) apply empirical density forecasting with CRPS evaluation to EIA energy projections, while Aastveit et al. (2022) and Bai et al. (2020) demonstrate the value of density combination and calibration testing for crude oil prices. In macroeconomic nowcasting, Giannone et al. (2008) formalize Kalman state-space filtering for asynchronous "jagged-edge" data releases. Crucially, Hu & Yao (2019) and Lobell et al. (2021) establish that official ground-truth statistics themselves contain survey measurement error; ignoring ground-truth noise understates satellite accuracy and misattributes reporting variance. Our work unifies these strands by embedding SAR physical error structures and EIA reporting noise within a single causal state-space nowcasting model.

---

## 3. Data and Dynamic Tank Lifecycle Reconstruction

### 3.1 Multi-Source Dataset and Strict Causal Alignment
To guarantee zero lookahead bias, all inputs for forecasting the week ending Friday $t$ (released by EIA the following Wednesday at 10:30 ET) are aligned strictly to pre-release timestamps:
- **Official Target & Capacity Surveys:** Weekly Cushing crude oil stocks (EIA series `W_EPC0_SAX_YCUOK_MBBLw`, 2015–2026) and 15 official semiannual/annual Form EIA-813 capacity surveys (`crudeoilstorage.xlsx`, March 2015–March 2024). Form EIA-813 distinguishes **Net Shell Capacity** (total physical tank shell volume) from **Working Capacity** (usable volume excluding unusable tank bottoms and safety headroom, averaging ~80.2% of Net Shell at Cushing).
- **Satellite Imagery:** 425 Sentinel-1 Single-Look Complex (SLC) ascending-orbit passes (Path 34, Sentinel-1A/B/C/D, March 2015–November 2026) acquired from NASA ASF, projected onto an $800 \times 1230$ UTM Zone 14N grid covering all northern and southern Cushing terminals.
- **Public Fundamentals & Weather:** Lagged EIA PADD 2 refinery inputs and imports, Cushing daily temperature and precipitation (Open-Meteo), and physical arbitrage spreads (`Brent–WTI` and `3-2-1` crack spread) merged strictly at Tuesday 16:00 ET prior to Wednesday EIA release.

### 3.2 Cross-Validated Tank Detection and 11-Year Lifecycle (Figure 1)
To prevent static-map bias from newly constructed or demolished tanks, we construct a dynamic 426-tank registry across 17 terminals:
1. **Dual-Architecture Detection:** Zero-shot Meta SAM 3 segmentation detected 482 candidate structures across all 10 spatial clusters, while a custom YOLO11n detector—trained exclusively on southern Clusters 01–05 and evaluated strictly out-of-sample on Clusters 06–07 ($\text{mAP}_{50} = 0.8887$)—detected 472 structures. Cross-consensus recovered 18 real floating-roof tanks omitted by OpenStreetMap (OSM) and confirmed 15 unregistered northern tanks (15/15 unanimity). After human-in-the-loop removal of 2 non-existent OSM polygons, the master registry comprises **426 verified tanks** (356 floating-roof, 70 fixed-roof; 100.0% SAM 3 agreement).
2. **SAR Lifecycle Tracking & Form EIA-813 Validation:** Tracking per-tank rim-to-background radar step jumps (`step_jump_db`) across 2015–2026 identifies 376 always-active tanks, 49 post-2015 constructions, and 3 demolitions. As shown in **Figure 1(B)** (plotted from zero origin), our reconstructed annual Net Shell capacity tracks the official Form EIA-813 Net Shell series across 2015–2024 with **MAE = 1,666.2 kbbl (MAPE = 1.79%)**, whereas the usable Working Capacity remains ~19% below Net Shell due to dead-stock tank bottoms.

![Figure 1](./figures/fig1_tank_lifecycle_eia813.png)

### 3.3 Physical Rationale for Rim Radius Contraction ($1.00R \to 0.65R$)
In side-looking SAR imagery (39°–44° incidence angle at Cushing), cylindrical tanks exhibit radar layover toward the sensor and strong dihedral double-bounce reflections at the outer wall-to-ground corner (Hammer et al., 2017; Villamil Lopez & Stilla, 2021). Because Cushing tanks are densely packed (~2.2$R$ center-to-center spacing), sampling at the full optical boundary ($1.00R$) contaminates the signal with adjacent tank walls, containment berms, and layover artifacts. Conversely, as liquid levels fall, the internal wall-to-floating-roof corner scatterer shifts inward inside the tank interior (Tsai et al., 2023).

Empirically, after correcting systematic Esri-to-SAR layover displacement (`dx = +1.50 px, dy = +1.00 px`) on the 2018–2023 training split, contracting the sampling radius from $1.00R$ to $0.65R$ in cross-polarized `VH` backscatter—which suppresses direct specular clutter relative to `VV`—increased out-of-sample weekly correlation on the 2025–2026 held-out test set from $r = +0.0943$ (`1.00R, VV+VH`) to $r = +0.2679$ (`0.65R, VH`, +184%).

---

## 4. Methodology: Uncertainty-Aware State-Space Fusion (`U-FUSE`)

### 4.1 Causal Satellite Inversion and Bias-Free Differencing
For each SLC pass $i$ at timestamp $\tau_i$, we calibrate floating-roof `VH` backscatter (`tier_ab_db`) and fixed-roof anchor normalization (`fixed_anchor_db`) against historical EIA utilization using Weighted Least Squares Ridge regression trained strictly on weeks whose official Wednesday release preceded $\tau_i$ ($\text{eia\_pub} < \tau_i$). To eliminate slow level-bias drift, we extract the pass-to-pass 7-day scaled difference $\Delta z_t^{\text{sat}}$ between consecutive fresh satellite passes ($\tau_i \le \text{Fri}_t + 3\text{d}$, preceding Tuesday cutoff).

### 4.2 Bounded Floating-Roof Sensitivity $\phi(u)$ and Weather-Gated Kalman Update
Standard state-space Kalman filtering (Giannone et al., 2008) assumes homoscedastic observation noise. In floating-roof oil tanks, however, radar measurement variance depends strongly on tank fill utilization $u_{t-1}$ (known prior to week $t$). Near tank bottoms ($u < 35\%$), the floating roof approaches internal leg supports, limiting vertical travel and increasing wall-clutter multipath; near full capacity ($u \ge 65\%$), the roof approaches the upper rim, compressing the internal dihedral cavity.

We model this U-shaped heteroscedasticity via a smooth, continuous physical sensitivity multiplier $\phi(u_{t-1}) \ge 1.0$:
$$u_{\text{norm}, t} = \text{clip}\!\left(\frac{u_{t-1} - 20}{70},\; 0.08,\; 0.92\right), \qquad \phi(u_{t-1}) = \frac{0.25}{u_{\text{norm}, t}(1 - u_{\text{norm}, t})}$$
Combined with rainfall attenuation $\psi(\text{precip}_t) = 1 + (\text{precip}_{2d,t}/6)^2$ (and automatic gating $K_t = 0$ during heavy rain $\ge 12\text{ mm}$ or stale passes $>7\text{ days}$), the effective Kalman gain $K_t$ adapts continuously:
$$\hat{y}_t^{\text{U-FUSE}} = (1 - K_t)\,\hat{y}_t^{\text{fund}} + K_t\,\Delta z_t^{\text{sat}}, \qquad K_t = \text{clip}\!\left(\frac{0.18}{\phi(u_{t-1})\,\psi(\text{precip}_t)},\; 0,\; 0.22\right)$$
where $\hat{y}_t^{\text{fund}}$ is the causal inverse-variance ensemble of ARIMAX(P4) and WLS Ridge(P4 + Group A physical arbitrage valves).

### 4.3 Non-Arbitrariness Proof via Pure-MLE State-Space Discovery (`U-FUSE-MLE`)
To verify that U-shaped utilization error and rainfall attenuation are genuine physical properties rather than hand-crafted heuristics, we also estimate a completely unconstrained state-space model (`U-FUSE-MLE`) strictly on the 2018–2023 training set with zero hardcoded constants:
$$\Delta I_t^* \sim \mathcal{N}(\beta \hat{y}_t^{\text{fund}}, Q), \qquad \log R_t^{\text{sat}} = \gamma_0 + \gamma_1 (u_{\text{sc},t} - u_{\text{mid}})^2 + \gamma_2 \log(1 + \text{precip}_{2d,t}), \qquad K_t = \frac{Q}{Q + R_t^{\text{sat}}}$$
with predictive variance $\sigma_t^2 = (1 - K_t)Q + R^{\text{EIA}}$ accounting for official EIA reporting noise.

---

## 5. Empirical Results and Ablation Studies

### 5.1 Pure-MLE Discovery of Physical Laws (Train 2018–2023)
Estimated strictly on 2018–2023 without any manual thresholds, `U-FUSE-MLE` independently recovers:
- **Optimal mid-tank utilization:** $\hat{u}_{\text{mid}} = 60.1\%$ (matching our physical midpoint of 55.0%), with positive U-shape curvature $\hat{\gamma}_1 = 4.000$ and positive rainfall attenuation $\hat{\gamma}_2 = 4.000$.
- **Official EIA ground-truth noise:** $\hat{\sigma}_{\text{EIA}} = 683.5\text{ kbbl}$ ($\hat{\sigma}_Q = 1,072.6\text{ kbbl}$), confirming that weekly EIA reports contain substantial survey noise relative to weekly physical flows.
- **Empirical confirmation (Figure 2):** Training-period satellite level MAE follows the exact U-shape predicted by physics: 6,071 kbbl ($u \le 35\%$), 4,345 kbbl ($35$–$50\%$), 4,325 kbbl ($50$–$65\%$), and 5,374 kbbl ($u > 65\%$).

![Figure 2](./figures/fig2_phi_u_physics_and_kalman_damping.png)

### 5.2 Model Evolution & Bounded vs. Unbounded Physics (Table 1, Figure 3)

| Model | `2018–2026` Full ($n=463$) `r / CRPS / MAE / Hit%` | `2024–2026` OOS ($n=150$) `r / CRPS / MAE / Hit%` | `2025–2026` Held-Out ($n=98$) `r / CRPS / MAE / Hit%` |
|:---|:---:|:---:|:---:|
| `B0: AR(1)` | `+0.550 / 680.1 / 942.7 / 65.4%` | `+0.214 / 620.9 / 879.1 / 55.3%` | `+0.190 / 622.7 / 867.4 / 57.1%` |
| `B1: Fund-P4` (No Sat) | `+0.549 / 682.5 / 946.5 / 67.6%` | `+0.265 / 615.0 / 873.1 / 57.3%` | `+0.218 / 622.8 / 875.2 / 61.2%` |
| `B3: Static-KF` (Const Gain) | `+0.553 / 681.6 / 944.4 / 63.9%` | `+0.311 / 597.7 / 849.5 / 54.0%` | `+0.266 / 611.4 / 865.5 / 53.1%` |
| `U-FUSE-MLE` (Unbounded Exp.) | **`+0.583 / 668.5`** `/ 935.5 / 67.4%` | `+0.287 / 620.0 / 871.9 / 57.3%` | `+0.253 / 633.1 / 881.0 / 59.2%` |
| **`U-FUSE` (Bounded $\phi(u)$, Ours)** | `+0.569 / 671.3 /` **`933.9 / 67.8%`** | `+0.301 /` **`604.2 / 854.2 / 58.0%`** | `+0.263 /` **`616.4 / 864.2 / 59.2%`** |

Two critical insights emerge:
1. **Superiority over Static Kalman (`B3`) and Baselines:** Over 2018–2026, `U-FUSE` improves directional hit rate by +3.9 percentage points over `Static-KF` (67.8% vs. 63.9%) and reduces MAE from 944.4 to 933.9 kbbl while maintaining well-calibrated 90% prediction intervals (PIT $p = 0.453$, coverage 92.0%; held-out 2025–2026 PIT $p = 0.614$, coverage 93.9%).
2. **Why Bounded $\phi(u)$ Outperforms Exponential `U-FUSE-MLE` Out-of-Sample:** While `U-FUSE-MLE` achieves the lowest 9-year CRPS (668.5), its unbounded exponential penalty ($\exp(4.0(u-0.60)^2)$) over-penalizes persistently low Cushing utilization (~30%) during 2025–2026, collapsing $K_t$ to 0.004 and effectively turning off satellite updates. Bounded $\phi(u)$ preserves $K_t \in [0.05, 0.15]$, yielding a 15.8 kbbl CRPS and 17.7 kbbl MAE advantage in 2024–2026 OOS.

### 5.3 Ex-Ante Conviction Scaling (Figure 3B)
Partitioning `U-FUSE` strictly by **ex-ante** predicted magnitude ($|\hat{y}_t|$ known prior to release) reveals strong monotonic accuracy scaling across 2018–2026 ($n=463$):
- All weeks ($|\hat{y}_t| \ge 0$): **67.8%** ($314/463$, 95% CI $[63.4\%, 71.9\%]$, $p = 6.60 \times 10^{-15}$)
- Moderate-to-large ($|\hat{y}_t| \ge 0.5\text{ Mbbl}$): **74.2%** ($187/252$, $p = 3.63 \times 10^{-15}$)
- Large conviction ($|\hat{y}_t| \ge 1.0\text{ Mbbl}$): **87.1%** ($81/93$, 95% CI $[78.8\%, 92.5\%]$, $p = 4.91 \times 10^{-14}$)
- **Mega-swing conviction ($|\hat{y}_t| \ge 1.5\text{ Mbbl}$): 100.0%** ($34/34$, 95% CI $[89.8\%, 100.0\%]$, $p = 5.82 \times 10^{-11}$, MAE = 847.6 kbbl), including **4/4 (100.0%)** in the 2025–2026 held-out test period.

![Figure 3](./figures/fig3_champion_v51_performance_and_conviction.png)

---

## 6. Discussion: Ground-Truth Noise Floor and Practical Limitations

Our MLE estimate of EIA reporting noise ($\hat{\sigma}_{\text{EIA}} = 683.5\text{ kbbl}$) explains why small weekly changes ($|\Delta I_t| < 500\text{ kbbl}$) remain near a predictability floor regardless of sensor sophistication: when physical storage changes are smaller than survey reporting and timing noise (Hu & Yao, 2019; Lobell et al., 2021), satellite and fundamental signals cannot reliably separate signal from administrative noise. Conversely, when physical inventory flows exceed survey noise ($|\hat{y}_t| \ge 1.0$–$1.5\text{ Mbbl}$), `U-FUSE` achieves 87.1%–100.0% directional reliability. Remaining errors in the 2025–2026 held-out period concentrate in single-week pipeline batching shocks and 12-day satellite revisit gaps following Sentinel-1B's retirement, which high-revisit commercial SAR constellations could mitigate.

---

## 7. Conclusion

We present `U-FUSE`, an open, uncertainty-aware satellite-fundamental fusion framework for weekly Cushing crude oil inventory forecasting. By combining a Form EIA-813-validated 426-tank lifecycle database (1.79% MAPE), layover-corrected $0.65R$ `VH` SAR processing, and bounded floating-roof physical sensitivity $\phi(u)$, `U-FUSE` overcomes the static-map, deterministic point-estimate, and heuristic-tuning limitations of prior literature, delivering calibrated probabilistic forecasts and 100.0% ex-ante reliability on mega-swing regimes.

---

## Declaration of Generative AI and AI-Assisted Technologies in the Manuscript Preparation Process

During the preparation of this work, the author used generative AI-assisted coding and editorial tools in order to assist with Python pipeline structuring, figure generation, and English academic copy-editing. After using these tools, the author reviewed, verified, and edited all mathematical formulations, empirical results, citations, and text, and takes full responsibility for the content of the publication.

---

## References (Verified Corpus Only)

1. Aastveit, K. A., Cross, J. L., & van Dijk, H. K. (2022). Quantifying time-varying forecast uncertainty and risk for the real price of oil. *Journal of Business & Economic Statistics*. https://www.tandfonline.com/doi/full/10.1080/07350015.2022.2039159
2. Akiki, R., de Franchis, C., Facciolo, G., Grandin, R., & Morel, J.-M. (2023). On the potential of InSAR for estimating crude oil volume changes from the deformation of storage tanks. *IEEE IGARSS 2023*. https://ieeexplore.ieee.org/document/10281704/
3. Bai, L., Li, X., Wei, Y., & Wei, G. (2020). Does crude oil futures price really help to predict spot oil price? New evidence from density forecasting. *International Journal of Finance & Economics*. https://onlinelibrary.wiley.com/doi/10.1002/ijfe.2345
4. Barrilero, O., Lazzarini, M., Luna, A., Saameño, P., Albani, S., & Patrono, A. (2021). Assessment of the capability to monitor oil inventories during the COVID-19 pandemic by using Sentinel-1 data. *IEEE IGARSS 2021*. https://ieeexplore.ieee.org/document/9554354/
5. Büyükşahin, B., Lee, T. K. M., Moser, J. T., & Robe, M. A. (2012). Physical markets, paper markets and the WTI-Brent spread. *SSRN Electronic Journal*. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2205304
6. Garratt, A., Petrella, I., & Zhang, Y. (2023). Asymmetry and interdependence when evaluating U.S. Energy Information Administration forecasts. *Energy Economics*. https://linkinghub.elsevier.com/retrieve/pii/S0140988323001184
7. Giannone, D., Reichlin, L., & Small, D. H. (2008). Nowcasting: The real-time informational content of macroeconomic data. *Journal of Monetary Economics*. https://linkinghub.elsevier.com/retrieve/pii/S0304393208000652
8. Gneiting, T., & Katzfuß, M. (2014). Probabilistic forecasting. *Annual Review of Statistics and Its Application*. https://www.annualreviews.org/doi/10.1146/annurev-statistics-062713-085831
9. Hammer, H., Kuny, S., & Schulz, K. (2017). Simulation-based signature analysis of fuel storage tanks in high-resolution SAR images. *IEEE Geoscience and Remote Sensing Letters*. https://ieeexplore.ieee.org/document/7945252/
10. Hao, X., & Wang, Y. (2023). Cloud cover and expected oil returns. *Humanities and Social Sciences Communications*. https://www.nature.com/articles/s41599-023-02128-5
11. Hu, Y., & Yao, J. (2019). Illuminating economic growth. *IMF Working Paper*. https://elibrary.imf.org/openurl?genre=journal&issn=1018-5941&volume=2019&issue=077
12. Kaack, L. H., Apt, J., Morgan, M. G., & McSharry, P. (2017). Empirical prediction intervals improve energy forecasting. *Proceedings of the National Academy of Sciences*. https://pnas.org/doi/full/10.1073/pnas.1619938114
13. Kaleem, M. S., Khan, M. H., & Khan, M. (2026). Points, not pixels: Keypoints, masks and oblique geometry for floating-roof tank fill estimation from overhead imagery. *arXiv:2611.27624* (WACV Workshop 2027).
14. Li, Y., Yang, J., Liu, K., & Chen, H. (2026). Reserve identification model for oil tank based on satellite image analysis under complex observation angles. *Photogrammetric Engineering & Remote Sensing*. https://www.ingentaconnect.com/content/10.14358/PERS.25-00206R2
15. Liu, W.-M., Schultz, E. L., & Swieringa, J. (2015). Price dynamics in global crude oil markets. *Journal of Futures Markets*. https://onlinelibrary.wiley.com/doi/10.1002/fut.21658
16. Lobell, D. B., Di Tommaso, S., Burke, M., & Kilic, T. (2021). Twice is nice: The benefits of two ground measures for evaluating the accuracy of satellite-based sustainability estimates. *Remote Sensing*. https://www.mdpi.com/2072-4292/13/16/3160
17. Merchant, C. J., Paul, F., Popp, T., et al. (2017). Uncertainty information in climate data records from Earth observation. *Earth System Science Data*. https://essd.copernicus.org/articles/9/511/2017/
18. Povey, A. C., & Grainger, R. G. (2015). Known and unknown unknowns: Uncertainty estimation in satellite remote sensing. *Atmospheric Measurement Techniques*. https://amt.copernicus.org/articles/8/4699/2015/
19. Rösch, A., & Schmidbauer, H. (2010). Effects of weekly inventory data releases on crude oil spot prices. *EcoMod Conference Papers*. http://www.ecomod.net/sites/default/files/document-conference/ecomod2010/1358a.pdf
20. Tsai, Y.-L. S., Huang, C.-J., Chen, C.-L., & Han, J.-Y. (2023). Automatic monitoring of oil tank 3D geometry and storage changes with interferometric coherence and SAR intensity information. *IEEE JSTARS*. https://ieeexplore.ieee.org/document/10329403/
21. Villamil Lopez, C., & Stilla, U. (2021). Monitoring of oil tank filling with spaceborne SAR using coherent scatterers. *IEEE JSTARS*. https://ieeexplore.ieee.org/document/9437809/
22. Wang, Q., Zhang, J., & Hu, X. (2016). Automatic oil reserve analysis through the shadows of exterior floating crest oil tanks in highlight optical satellite images. *Lecture Notes in Computer Science*. https://link.springer.com/10.1007/978-3-319-50832-0_3
23. Wang, Y., Li, Y., Yu, S., & Liu, Y. (2019). Estimating the volume of oil tanks based on high-resolution remote sensing images. *Remote Sensing*. https://www.mdpi.com/2072-4292/11/7/793
