"""Parameters chosen on 2025 cases only, by the rules in reports/testdata/designs/, and fixed here on 10 Dec 2026 before any
2026 result was computed. Do not change them after looking at 2026."""
LEADS_D_KM = 2.0            # leads: earlier cases within this distance ...
LEADS_T_DAYS = 365          # ... and this many days before the case   (grid: reports/testdata/p18_metrics/leads_2025.json)
QTY_REL = 0.01              # quantity check: relative tolerance ...
QTY_FLOOR_L = 0.05          # ... with this absolute floor in litres    (grid: reports/testdata/p18_metrics/quantity_2025.json)
HABITUAL_MIN_CASES = 3      # habitual-offender list: this many cases ...
HABITUAL_SPAN_DAYS = 365    # ... inside a span of this many days (a fixed rule, not tuned)
AGE_BANDS = ((0, 90, "0-90"), (91, 180, "91-180"), (181, 365, "181-365"), (366, 10 ** 6, "over 365"))   # pending arrests, days

# ---- P19: chosen on 2025 only, fixed on 10 Dec 2026 before any 2026 result (grids in reports/testdata/p19_metrics/*_2025.json)
FORECAST_VILLAGE_H = 2      # where next, villages: half-life in months
FORECAST_CELL_H = 6         # where next, map cells: half-life in months ...
FORECAST_CELL_KM = 5.0      # ... and cell size. The top-20 hit rate favours large cells; the index is the size-neutral figure.
SPIKE_ALPHA = 0.01          # spike alerts: Poisson tail probability

# ---- P20: chosen on 2025 only (Jan-Sep against Oct-Dec), fixed on 10 Dec 2026 before any 2026 result (reports/testdata/p20_metrics/charging_2025.json)
CHARGING_NO_STATION = ("tree", 8)        # charging practice across stations: decision tree, depth 8
CHARGING_WITH_STATION = ("logreg", 10.0)  # charging practice with station and district: logistic regression, C = 10

# P21 risk study (reports/testdata/designs/risk_study.md). Chosen on 2025 only by 5-fold cross-validation grouped by person
# (reports/testdata/p21_metrics/risk_2025.json), fixed before the 2026 run. A study: no screen reads this.
RISK_C = 1.0
RISK_HORIZON_DAYS = 182
