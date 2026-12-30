# UFC Weight-Cut Stress & Fight Outcome Analysis

An empirical investigation into whether extreme weight cutting in Mixed Martial Arts (MMA) provides a competitive edge beyond Vegas betting odds, or compromises fighter durability and win probability.

## Executive Summary & Key Findings

* **Research Question:** Do fighters who cut and rehydrate more weight achieve higher win rates once market-implied odds are accounted for, or does dehydration stress erode durability with age?
* **Dual-Track Dataset:** Combines ground-truth fight-night rehydration weights scraped from **California State Athletic Commission (CSAC)** public releases (**N = 97** verified unique UFC fighters across **921** career bouts) with anthropometric frame proxies across **N = 13,130 UFC fighter-bouts** via TidyTuesday / `{fightr}`.
* **Headline Results:**
  * **No Independent Win-Rate Edge from Weight Regain:** Deduplicating to unique CSAC athletes (`n = 97`) reveals no statistically significant correlation between typical overnight weight regain (`regain_pct`) and career UFC win rate (**Spearman ρ = 0.096, p = 0.3485**), even after standardizing regain *within* weight divisions (`regain_z`, **ρ = 0.160, p = 0.1190**). In a fighter-clustered logistic regression controlling for closing betting odds (`own_implied_prob`, **p < 0.001**) and age (**p = 0.003**), weight regain adds no significant predictive power (**β = +0.0171, p = 0.220**).
  * **Lower Career KO Loss Rate Among Heavy Cutters:** Across unique CSAC athletes, higher typical weight regain correlates modestly with a *lower* career KO/TKO loss rate (**Spearman ρ = -0.236, p = 0.0198**; **10.2%** KO loss rate for fighters regaining **≥10%** vs. **17.9%** for moderate cutters), largely driven by division composition and survivorship bias.
  * **Gender Divergence:** Unique female CSAC athletes (`n = 19`) regain significantly less overnight (**median 9.19% / mean 11.57 lbs**) than male athletes (`n = 78`, **median 11.59% / mean 16.89 lbs**), while exhibiting lower career KO loss rates (**4.7%** vs. **14.4%**).
  * **The Age ~31.4 Anthropometric Tipping Point:** Bout-clustered multivariate logistic regression (**N = 12,680** across unique `fight_id` clusters) controlling for closing betting odds confirms that carrying a larger relative frame (`frame_z_diff`) significantly boosts win probability (**β = +0.3233, p = 0.007**), **but the `Frame Z × Age` interaction is significantly negative (β = -0.0103, p = 0.009)**—indicating that size advantages provide a net edge before **age ~31.4**, after which physiological recovery decline erodes the frame advantage.

![Fight-Night Weight Regain vs Win Rate](docs/regain_vs_winrate.png)

---

![Competing-Risks Cumulative Incidence](docs/km_survival_curve.png)

---

## Methodology & Statistical Framework

To overcome the lack of public fight-night weight records outside California while preventing repeated-measures inflation, this project uses a two-tier analytical design:

1. **Ground-Truth Rehydration Analysis (CSAC Subset, n = 97 Unique Fighters):**
   * Scraped post-fight CSAC cage weights from 11 MMA journalism reports via `BeautifulSoup` and regex parsing.
   * Calculated overnight weight regain (\(\text{Regain \%} = \frac{\text{Cage Weight} - \text{Weigh-In Weight}}{\text{Weigh-In Weight}} \times 100\)), deduplicated to one typical profile per athlete (`n = 97`) to prevent career-bout inflation, and segmented fighters using `right=False` intervals aligned with the official CSAC 10% medical flag (**Light `<8%`**, **Moderate `8–9.9%`**, **Extreme `≥10%`**).
   * Standardized regain within primary weight divisions (`regain_z`) to control for divisional scaling (e.g., Flyweight median **14.64%** vs. Light Heavyweight **3.43%**).
2. **Full-Dataset Anthropometric Proxy Modeling (All UFC Events, N = 13,130 Fighter-Bouts):**
   * Standardized fighter height and reach within each weight class (`frame_z`) to approximate divisional size advantages at scale across non-heavyweight UFC bouts.
   * Engineered longitudinal flags for fighters dropping down a weight class (`dropped_down`) and competing-risks outcomes (`event_finished_loss`, `total_fight_time_secs`).
3. **Statistical Tests Applied:**
   * **Spearman Rank Correlation (`scipy.stats`):** Evaluates non-parametric monotonic relationships between unique fighter `regain_pct` / `regain_z` and career UFC win rate and KO/TKO loss rate.
   * **Cluster-Robust Multivariate Logistic Regression (`statsmodels`):** Uses `cov_type="cluster"` grouped by `fight_id` (Full Dataset Model, `N = 12,680`) and by `fighter` (CSAC Market-Efficiency Model, `N = 869`) to correct for paired-bout and repeated-athlete dependence while controlling for Vegas closing implied probability (`own_implied_prob`).
   * **Competing-Risks Cumulative Incidence (`lifelines.AalenJohansenFitter`):** Models time-to-finish loss across 3-round UFC bouts (900 seconds) while properly treating decisions and wins as competing terminal events rather than right-censored observations.

---

## Project Architecture

```text
ufc-weight-cut-analysis/
├── data/
│   ├── raw/                 # Cached CSAC scrape (csac_weights.csv) & TidyTuesday CSVs
│   └── processed/           # Merged fighter-bout dataset (fighter_weight_cuts.csv)
├── docs/
│   ├── regain_vs_winrate.png
│   └── km_survival_curve.png
├── notebooks/
│   └── weight_cut_eda.ipynb # Deduplicated EDA, clustered regressions & cumulative incidence
├── src/
│   ├── scrape_csac.py       # BeautifulSoup + regex parser for CA fight-night weights
│   └── build_dataset.py     # Merges UFC data with CSAC & engineers proxy features
├── main.py                  # CLI pipeline orchestrator
├── requirements.txt
└── README.md
```

---

## Quickstart & Reproducibility

1. **Clone the repository and activate a virtual environment:**

   ```bash
   git clone https://github.com/jdegand/ufc_weight_cut_analysis.git
   cd ufc_weight_cut_analysis
   python -m venv .venv
   # Windows: .venv\Scripts\activate | Mac/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Build the processed dataset:**

   ```bash
   # Uses cached CSAC CSV by default for offline reproducibility
   python main.py

   # Optional: Re-scrape live CSAC news articles
   python main.py --scrape
   ```

3. **Run the analysis notebook:**
   Open `notebooks/weight_cut_eda.ipynb` in VS Code or Jupyter and run all cells.

---

## Limitations & Methodological Safeguards

* **Statistical Power & Data Scarcity (`n = 97` vs. `N = 12,680`):** Because California is the only major commission that consistently releases fight-night cage weights, the direct rehydration subset (`n = 97` unique fighters) is underpowered to detect modest win-rate edges (e.g., a 3–5% boost) once Vegas closing odds absorb public size information. Expanding the analysis to the full anthropometric proxy dataset (`N = 12,680` fighter-bouts) provides the statistical power needed to confirm that larger athletes cutting down into lighter divisions carry a significant physical edge (`frame_z_diff` β = +0.3233, p = 0.007).
* **Selection Bias & Baseline Win Rate:** CSAC rehydration records cover 97 unique athletes (7% of total UFC bouts) who competed on major California cards. These athletes exhibit a higher career UFC win rate (~60.8% across unique fighters) than the 50% roster baseline; deduplicating to unique athletes and controlling for Vegas implied probability (`own_implied_prob`) prevents card-selection bias from being misattributed to weight cutting.
* **Fighter-Level Aggregation:** Because public CSAC releases are matched at the athlete level (`n = 97`), `regain_pct` represents an athlete's documented rehydration tendency rather than bout-by-bout weight fluctuations. All CSAC hypothesis tests are conducted at the unique-fighter level or clustered by `fighter`.
* **Survivorship Bias:** Fighters who experience severe dehydration emergencies (e.g., failing to make weight or medical withdrawals before fight night) are excluded from cage-weight observations, truncating the extreme right tail of weight-cut risk.
* **Heavyweight Exclusion:** Heavyweight bouts (206–265 lbs) are excluded from percentage-regain and frame Z-score models since many athletes compete without cutting water weight.
