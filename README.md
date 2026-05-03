# BTC Next-Hour Range Forecast (AlphaI x Polaris)

This project predicts a **95% interval** for the next closed 1-hour BTCUSDT bar using a Student-t GBM simulation model.

## What Is Included
- `backtest.py`: 30-day walk-forward backtest (~720 hourly predictions).
- `app.py`: live Streamlit dashboard with current prediction + chart + metrics.
- `model.py`: Student-t GBM interval forecaster.
- `data_loader.py`: Binance public data loader with retries and timeouts.
- `stability_check.py`: repeated backtest runs to show metric stability.

## No-Peeking Guarantee
- For bar `i`, prediction uses only `df["close"].iloc[:i]`.
- Actual for evaluation is `df["close"].iloc[i]`.
- This walk-forward structure prevents future leakage by construction.

## Model Notes
- Uses **recent rolling volatility** for current regime response.
- Uses **longer rolling volatility** as mean-reversion anchor.
- Uses **Student-t innovations** (fat tails) instead of Normal draws.
- Monte Carlo simulation reads 2.5% and 97.5% quantiles as the 95% range.

## Run Locally
```bash
python3 -m pip install -r requirements.txt
python3 backtest.py
python3 -m streamlit run app.py
```

## Backtest Outputs
- `backtest_results.jsonl`: one prediction per row.
- `backtest_summary.json`: `coverage`, `avg_width`, `avg_winkler`.

## Stability Check (recommended for submission)
Run repeated backtests and report average metrics:
```bash
python3 stability_check.py --runs 5 --n-sims 5000
```

This writes `stability_report.json` with per-run and aggregate metrics.

## Live Dashboard Features
- Pulls latest closed BTCUSDT 1h bars from Binance public API.
- Computes fresh next-hour 95% interval from last 500 bars.
- Shows last 50 closes + forecast ribbon.
- Persists each prediction in `live_predictions.jsonl`.
- Auto-fills `actual_close`, `is_inside`, and `winkler_score` once target bar appears.
