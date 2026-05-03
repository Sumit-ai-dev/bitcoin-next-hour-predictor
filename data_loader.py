import time
import requests
import pandas as pd

def fetch_btc_data(symbol="BTCUSDT", interval="1h", limit=1000, timeout=15, max_retries=3):
    """
    Fetches historical kline data from Binance Public API.
    Uses retry + timeout so dashboard loads more reliably on flaky networks.
    """
    base_url = "https://data-api.binance.vision/api/v3/klines"
    params = {
        "symbol": symbol,
        "interval": interval,
        "limit": limit
    }

    for attempt in range(1, max_retries + 1):
        try:
            response = requests.get(base_url, params=params, timeout=timeout)
            response.raise_for_status()
            data = response.json()

            # Columns: [Open time, Open, High, Low, Close, Volume, Close time, Quote asset volume, Number of trades, Taker buy base asset volume, Taker buy quote asset volume, Ignore]
            df = pd.DataFrame(data, columns=[
                "open_time", "open", "high", "low", "close", "volume",
                "close_time", "quote_asset_volume", "number_of_trades",
                "taker_buy_base_asset_volume", "taker_buy_quote_asset_volume", "ignore"
            ])

            # Convert timestamps and prices
            df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
            df["close_time"] = pd.to_datetime(df["close_time"], unit="ms", utc=True)

            for col in ["open", "high", "low", "close", "volume"]:
                df[col] = df[col].astype(float)

            return df
        except Exception as e:
            if attempt == max_retries:
                print(f"Error fetching data after {max_retries} attempts: {e}")
                return None
            time.sleep(0.5 * attempt)

if __name__ == "__main__":
    # Quick test
    df = fetch_btc_data(limit=10)
    if df is not None:
        print("Successfully fetched BTC data:")
        print(df[["open_time", "close"]].head())
    else:
        print("Failed to fetch BTC data.")
