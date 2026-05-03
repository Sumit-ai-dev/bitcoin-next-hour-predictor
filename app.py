import json
import os
from datetime import datetime, timezone

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data_loader import fetch_btc_data
from model import get_prediction_range

SUMMARY_FILE = "backtest_summary.json"
HISTORY_FILE = "live_predictions.jsonl"


def winkler_score(low, high, actual, alpha=0.05):
    width = high - low
    if actual < low:
        return width + (2 / alpha) * (low - actual)
    if actual > high:
        return width + (2 / alpha) * (actual - high)
    return width


def load_history(path):
    if not os.path.exists(path):
        return []
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def save_history(path, rows):
    with open(path, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")


def enrich_history_with_actuals(rows, df):
    changed = False
    close_map = {
        ts.isoformat(): float(close)
        for ts, close in zip(df["open_time"], df["close"])
    }

    for row in rows:
        target = row.get("target_bar_time")
        if target is None and row.get("last_bar_time"):
            derived = pd.to_datetime(row["last_bar_time"], utc=True) + pd.Timedelta(hours=1)
            target = derived.isoformat()
            row["target_bar_time"] = target
            changed = True

        if row.get("actual_close") is not None:
            continue
        if target in close_map:
            actual = close_map[target]
            low = float(row["predicted_low"])
            high = float(row["predicted_high"])
            row["actual_close"] = round(actual, 2)
            row["is_inside"] = bool(low <= actual <= high)
            row["winkler_score"] = round(winkler_score(low, high, actual), 2)
            changed = True

    return rows, changed


def upsert_prediction(rows, last_bar_time, next_bar_time, current_price, low, high):
    target_key = next_bar_time.isoformat()
    for row in rows:
        if row.get("target_bar_time") == target_key:
            return rows, False

    rows.append(
        {
            "prediction_time": datetime.now(timezone.utc).isoformat(),
            "last_bar_time": last_bar_time.isoformat(),
            "target_bar_time": next_bar_time.isoformat(),
            "last_price": round(current_price, 2),
            "predicted_low": round(low, 2),
            "predicted_high": round(high, 2),
            "width": round(high - low, 2),
            "actual_close": None,
            "is_inside": None,
            "winkler_score": None,
        }
    )
    return rows, True


@st.cache_data(ttl=120)
def get_live_data(limit=500):
    return fetch_btc_data(symbol="BTCUSDT", interval="1h", limit=limit)


st.set_page_config(
    page_title="BTC Next Hour Predictor | AlphaI × Polaris",
    page_icon="BTC",
    layout="wide",
)

st.title("Bitcoin Next Hour Predictor - AlphaI x Polaris")
st.caption(f"Page loaded at {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")

st.subheader("30-Day Backtest Metrics (Part A)")
if os.path.exists(SUMMARY_FILE):
    with open(SUMMARY_FILE) as f:
        summary = json.load(f)

    c1, c2, c3 = st.columns(3)
    coverage = summary["coverage"]
    delta_cov = coverage - 0.95
    c1.metric("Coverage_95", f"{coverage:.2%}", delta=f"{delta_cov:+.2%} vs 95%")
    c2.metric("Avg Range Width", f"${summary['avg_width']:,.2f}")
    c3.metric("Mean Winkler Score", f"{summary['avg_winkler']:,.2f}")
else:
    st.warning("Backtest summary missing. Run `python3 backtest.py` first.")

st.divider()
st.subheader("Live Prediction (Part B)")

with st.spinner("Fetching latest BTCUSDT 1h bars..."):
    df = get_live_data(limit=500)

if df is None or df.empty:
    st.error("Failed to fetch Binance data. Please refresh.")
    st.stop()

current_price = float(df["close"].iloc[-1])
last_bar_time = df["open_time"].iloc[-1]
next_bar_time = last_bar_time + pd.Timedelta(hours=1)

with st.spinner("Running GBM simulator (5,000 paths)..."):
    low, high = get_prediction_range(df["close"], n_sims=5000)

if low is None:
    st.error("Not enough data for prediction (need >= 168 bars).")
    st.stop()

m1, m2, m3, m4 = st.columns(4)
m1.metric("Current BTC Price", f"${current_price:,.2f}")
m2.metric("Predicted Low (2.5%)", f"${low:,.2f}")
m3.metric("Predicted High (97.5%)", f"${high:,.2f}")
m4.metric("Range Width", f"${(high - low):,.2f}")

st.success(f"95% range for next hour: ${low:,.2f} - ${high:,.2f}")
st.caption(f"Last closed bar: {last_bar_time} | Target bar: {next_bar_time}")

st.subheader("Last 50 Bars + Predicted Range")
plot_df = df.tail(50).copy()
fig = go.Figure()

fig.add_trace(
    go.Scatter(
        x=plot_df["open_time"],
        y=plot_df["close"],
        mode="lines",
        name="BTC close",
        line=dict(color="#1f77b4", width=2),
    )
)

fig.add_trace(
    go.Scatter(
        x=[last_bar_time, next_bar_time, next_bar_time, last_bar_time, last_bar_time],
        y=[high, high, low, low, high],
        fill="toself",
        fillcolor="rgba(255, 165, 0, 0.2)",
        line=dict(color="rgba(255, 140, 0, 0.7)", width=1),
        name="95% predicted range",
        hoverinfo="skip",
    )
)

fig.update_layout(
    template="plotly_white",
    xaxis_title="Time (UTC)",
    yaxis_title="Price (USDT)",
    margin=dict(l=0, r=0, t=10, b=0),
    height=430,
)
st.plotly_chart(fig, use_container_width=True)

history_rows = load_history(HISTORY_FILE)
history_rows, changed_a = enrich_history_with_actuals(history_rows, df)
history_rows, changed_b = upsert_prediction(
    history_rows, last_bar_time, next_bar_time, current_price, low, high
)

if changed_a or changed_b:
    save_history(HISTORY_FILE, history_rows)

st.divider()
st.subheader("Prediction History (Part C)")
if history_rows:
    hist_df = pd.DataFrame(history_rows)
    cols = [
        "prediction_time",
        "last_bar_time",
        "target_bar_time",
        "last_price",
        "predicted_low",
        "predicted_high",
        "width",
        "actual_close",
        "is_inside",
        "winkler_score",
    ]
    hist_df = hist_df[[c for c in cols if c in hist_df.columns]]
    st.dataframe(
        hist_df.sort_values("prediction_time", ascending=False),
        use_container_width=True,
        hide_index=True,
    )

    resolved = hist_df[hist_df["actual_close"].notna()]
    if len(resolved) > 0:
        cov = float(resolved["is_inside"].mean())
        mean_wink = float(resolved["winkler_score"].mean())
        c1, c2 = st.columns(2)
        c1.metric("Live History Coverage", f"{cov:.2%}")
        c2.metric("Live History Mean Winkler", f"{mean_wink:,.2f}")
else:
    st.info("No saved predictions yet. Refresh once to create the first entry.")

st.divider()
if st.button("Refresh Prediction"):
    st.cache_data.clear()
    st.rerun()
