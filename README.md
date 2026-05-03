# Bitcoin Next Hour Predictor — AlphaI × Polaris Challenge

This repository contains a full solution for the AlphaI × Polaris Challenge to predict Bitcoin's price range for the next hour.

## Features
- **Data Layer:** Fetches live 1-hour `BTCUSDT` klines directly from Binance Public API.
- **Model Layer:** Uses a custom Geometric Brownian Motion (GBM) model calibrated with:
  - **Volatility Clustering:** Uses short rolling standard deviation and mean-reverts to long-run volatility.
  - **Fat Tails:** Fits a Student-t distribution to actual log returns for accurate extreme-move modeling.
- **Backtest Engine:** 30-day "no peeking" backtest evaluating ~720 hourly predictions.
- **Live Dashboard:** Streamlit application providing real-time pricing, 95% confidence bounds, and visual charting.

## Backtest Performance
Based on the latest run (`backtest_summary.json`):
- **Coverage:** ~93% (Target: 95%)
- **Average Range Width:** ~$1,054
- **Mean Winkler Score:** ~1,701

## How to Run

1. Install requirements:
```bash
pip install -r requirements.txt
```

2. Run the backtest (optional, to regenerate metrics):
```bash
python backtest.py
```

3. Start the dashboard:
```bash
streamlit run app.py
```
