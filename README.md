# Housing Market Analytics

US home values for the 100 largest metro areas since 2000 (Zillow) and 2,930 individual house sales (Ames, Iowa), used to answer three questions:
where prices are heading, which markets and sales are out of line, and what a single feature is really worth. Delivered as an interactive Streamlit dashboard, a 15-page PDF report in English and Arabic, and ten presentation sheets in both languages.

![State map](reports/figures/03_state_map.png)

## Main findings

- **Market.** The typical US home is worth $364K, up 48% since the end of 2019 and +1.1% in the last year.
  28 of the 100 largest metros are cheaper than a year ago, and the metros that rose most in the pandemic have fallen back the most (rank correlation -0.63).
- **Forecasting.** Over 2,827 walk-forward forecasts, a damped-trend model missed by 3.7% a year ahead, against 6.1% for assuming no change.
  In 2020 to 2022 no model did better than 8%. Current US forecast: +0.1% (80% range -4.0% to +6.5%).
- **Anomalies.** 50 of 2,930 sales were priced far from what their features predict. 72% of them were foreclosures, family transfers or unfinished homes,
  4.1 times the base rate, although the sale type was never shown to the model. At market level, 42 metros have at some point left the pack; none does today.
- **Like-for-like test.** Houses with a fireplace sell for 49% more. After matching each to a similar house without one the difference is 6.3%, and regression gives 4.5%:
  about nine tenths of the raw gap belongs to the house, not the fireplace.

![Fireplace premium](reports/figures/20_fireplace_estimates.png)

## Data

| Dataset | Source |
|---|---|
| Zillow Home Value Index (metro and state) and Observed Rent Index (metro) | zillow.com/research/data, monthly to 2026-10-31 |
| Ames housing data | De Cock, D. (2011), Journal of Statistics Education 19(3) |

## Methods

Walk-forward forecasting with four models at 3, 6 and 12 months; forecast ranges from the spread of past errors; cross-sectional robust z-scores for markets;
an out-of-fold hedonic pricing model for sale-level anomalies, checked against the recorded sale type; propensity-score matching with balance diagnostics, plus regression adjustment.

## Run it

```
pip install -r requirements.txt
python src/download.py      # fetch the public data into data/raw
python src/analysis.py      # compute every table and number
python src/report.py        # draw the figures and write the English PDF
python src/report.py --lang ar        # Arabic PDF: reports/Housing_Market_Analytics_Report_AR.pdf, figures in reports/figures_ar
python src/showcase.py --lang en      # ten 16:9 showcase sheets in showcase/en
python src/showcase.py --lang ar      # the same ten sheets in Arabic, same file names, in showcase/ar
python -m streamlit run app.py
```

Every sheet prints `ok` when its content fits the page, or `CHECK` with the reason when it does not.

The processed tables in `data/processed` are included, so the dashboard and the report run without downloading anything.
Static figure export uses Kaleido, which needs a Chromium-based browser (Chrome, Brave or Edge) on the machine.
The showcase sheets (`src/sheets.py`) and the Arabic PDF are laid out as HTML and printed by the same installed browser, so they need it too.
If the browser is not found, set `BROWSER_PATH` to its executable.

## Dashboard

Five tabs, each with its own controls: start year, map measure, ranking measure and metros to compare (Market today); horizon, model and region (Forecasting);
flag thresholds, metros to trace and neighbourhood (Anomaly detection); quality and area sliders and the methods shown (Like-for-like test); a table browser with a text filter (Data and method).
On a phone the page stacks into one column, legends move above the charts and long labels are shortened; add `?view=phone` to the address to force that layout on a desktop.
The dashboard is in English only.

## Layout

| Path | What it holds |
|---|---|
| `app.py` | Streamlit dashboard (interactive, also laid out for phones) |
| `src/analysis.py` | Cleaning, statistics and models; writes `data/processed/*.parquet` and `outputs/results.json` |
| `src/charts.py` | Every figure, as Plotly, in English and Arabic; shared by the dashboard, the reports and the sheets |
| `src/report.py`, `src/pdfkit.py` | PDF report: ReportLab for English, HTML printed by the browser for Arabic (`--lang ar`) |
| `src/showcase.py`, `src/sheets.py` | The ten showcase sheets (`--lang en` or `ar`) and the page kit that lays them out |
| `src/style.py` | One palette and chart template (colour-blind checked) for dashboard and PDF |
| `reports/` | The two PDF reports and their figures as PNG (`figures`, `figures_ar`) |
| `showcase/` | The showcase sheets as PNG (`en`, `ar`) |
