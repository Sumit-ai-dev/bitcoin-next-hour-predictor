import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from data_loader import fetch_btc_data
from model import get_prediction_range
import json, os
from datetime import datetime

# ─── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="BTC Next Hour Predictor | AlphaI × Polaris",
    page_icon="🚀",
    layout="wide"
)

st.markdown("""
<style>
  .block-container { padding-top: 1.5rem; }
  .metric-label { font-size: 0.75rem !important; }
</style>
""", unsafe_allow_html=True)

# ─── Header ──────────────────────────────────────────────────────────────────
st.title("🚀 Bitcoin Next Hour Predictor — AlphaI × Polaris")
st.caption(f"Page loaded at {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")

# ─── Part A: Backtest Metrics ────────────────────────────────────────────────
st.subheader("📊 30-Day Backtest Metrics (Part A)")
SUMMARY_FILE = "backtest_summary.json"

if os.path.exists(SUMMARY_FILE):
    with open(SUMMARY_FILE) as f:
        summary = json.load(f)

    c1, c2, c3 = st.columns(3)
    coverage = summary["coverage"]
    delta_cov = round(coverage - 0.95, 4)
    c1.metric("Coverage₉₅", f"{coverage:.2%}", delta=f"{delta_cov:+.2%} vs target 95%")
    c2.metric("Avg Range Width", f"${summary['avg_width']:,.2f}")
    c3.metric("Mean Winkler Score", f"{summary['avg_winkler']:,.2f}")
else:
    st.warning("⚠️ Backtest results not yet generated. Run `python3 backtest.py` first.")

st.divider()

# ─── Part B: Live Dashboard ───────────────────────────────────────────────────
st.subheader("⚡ Live Prediction (Part B)")

with st.spinner("Fetching latest BTCUSDT 1h data from Binance..."):
    df = fetch_btc_data(symbol="BTCUSDT", interval="1h", limit=500)

if df is None or df.empty:
    st.error("❌ Failed to fetch live data from Binance. Check your internet connection.")
    st.stop()

current_price = float(df["close"].iloc[-1])
last_bar_time = df["open_time"].iloc[-1]
next_bar_time = last_bar_time + pd.Timedelta(hours=1)

with st.spinner("Running GBM model (5,000 simulations)..."):
    low, high = get_prediction_range(df["close"])

if low is None:
    st.error("Not enough data for prediction (need ≥ 168 bars).")
    st.stop()

# ─── Metrics row ─────────────────────────────────────────────────────────────
m1, m2, m3, m4 = st.columns(4)
m1.metric("Current BTC Price", f"${current_price:,.2f}")
m2.metric("Predicted Low (2.5%)", f"${low:,.2f}")
m3.metric("Predicted High (97.5%)", f"${high:,.2f}")
m4.metric("Range Width", f"${high - low:,.2f}")

st.success(f"**95% Confidence Range for next hour:** ${low:,.2f} — ${high:,.2f}")
st.caption(f"Last closed bar: {last_bar_time}  |  Prediction valid until: {next_bar_time}")

# ─── Chart ─────────────────────────────────────────────────────────────────
st.subheader("📈 Price History + Prediction Ribbon (Last 50 Bars)")

plot_df = df.tail(50).copy()
fig = go.Figure()

# Candlestick bars
fig.add_trace(go.Candlestick(
    x=plot_df["open_time"],
    open=plot_df["open"],
    high=plot_df["high"],
    low=plot_df["low"],
    close=plot_df["close"],
    name="OHLC",
    increasing_line_color="#00ffcc",
    decreasing_line_color="#ff4d6d"
))

# Shaded prediction ribbon for the next bar
fig.add_trace(go.Scatter(
    x=[last_bar_time, next_bar_time, next_bar_time, last_bar_time, last_bar_time],
    y=[high, high, low, low, high],
    fill='toself',
    fillcolor='rgba(255, 200, 0, 0.15)',
    line=dict(color='rgba(255, 200, 0, 0.6)', width=1, dash='dot'),
    name="95% Predicted Range",
    hoverinfo="skip"
))

# Marker at current price
fig.add_trace(go.Scatter(
    x=[last_bar_time],
    y=[current_price],
    mode="markers",
    marker=dict(color="#FFD700", size=10, symbol="diamond"),
    name=f"Now: ${current_price:,.2f}"
))

fig.update_layout(
    template="plotly_dark",
    xaxis_title="Time (UTC)",
    yaxis_title="Price (USDT)",
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    margin=dict(l=0, r=0, t=10, b=0),
    height=450,
    xaxis_rangeslider_visible=False
)
st.plotly_chart(fig, use_container_width=True)

# ─── Part C: Persist & show prediction history ────────────────────────────────
HISTORY_FILE = "live_predictions.jsonl"

prediction_entry = {
    "prediction_time": datetime.utcnow().isoformat(),
    "last_bar_time": last_bar_time.isoformat(),
    "last_price": round(current_price, 2),
    "predicted_low": round(low, 2),
    "predicted_high": round(high, 2),
    "width": round(high - low, 2)
}

# Only write if this bar hasn't been saved yet
already_saved = False
if os.path.exists(HISTORY_FILE):
    with open(HISTORY_FILE) as f:
        for line in f:
            entry = json.loads(line)
            if entry.get("last_bar_time") == last_bar_time.isoformat():
                already_saved = True
                break

if not already_saved:
    with open(HISTORY_FILE, "a") as f:
        f.write(json.dumps(prediction_entry) + "\n")

st.divider()
st.subheader("🕐 Prediction History (Part C)")

if os.path.exists(HISTORY_FILE):
    hist_df = pd.read_json(HISTORY_FILE, lines=True)
    # Reorder columns for display
    cols = ["prediction_time", "last_bar_time", "last_price",
            "predicted_low", "predicted_high", "width"]
    hist_df = hist_df[[c for c in cols if c in hist_df.columns]]
    st.dataframe(hist_df.sort_values("prediction_time", ascending=False),
                 use_container_width=True, hide_index=True)
else:
    st.info("No prediction history yet. Refresh the page to save the first entry.")

# ─── Refresh button ───────────────────────────────────────────────────────────
st.divider()
if st.button("🔄 Refresh Prediction"):
    st.rerun()
