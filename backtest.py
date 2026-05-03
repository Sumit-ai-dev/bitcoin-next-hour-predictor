import argparse
import json
from data_loader import fetch_btc_data
from model import get_prediction_range
from tqdm import tqdm

def winkler_score(low, high, actual, alpha=0.05):
    width = high - low
    if actual < low:
        return width + (2/alpha) * (low - actual)
    elif actual > high:
        return width + (2/alpha) * (actual - high)
    else:
        return width

def run_backtest(days=30, n_sims=5000, seed_base=None):
    print(f"Fetching data for {days} days backtest...")
    # Fetch more data than needed to have historical context for the first prediction
    df = fetch_btc_data(limit=1000) 
    if df is None or len(df) < 720:
        print("Not enough data for backtest.")
        return
    
    # We want to predict the last 720 bars
    backtest_size = 720
    start_idx = len(df) - backtest_size
    
    results = []
    coverage_count = 0
    total_winkler = 0
    total_width = 0
    
    print("Running backtest (this may take a few minutes)...")
    for i in tqdm(range(start_idx, len(df))):
        # Data up to i-1
        historical_data = df["close"].iloc[:i]
        actual_price = df["close"].iloc[i]
        timestamp = df["open_time"].iloc[i]
        
        # Predict range for bar i
        seed = None if seed_base is None else (seed_base + i)
        low, high = get_prediction_range(historical_data, n_sims=n_sims, seed=seed)
        
        if low is None:
            continue
            
        # Evaluation
        is_inside = low <= actual_price <= high
        if is_inside:
            coverage_count += 1
            
        w_score = winkler_score(low, high, actual_price)
        total_winkler += w_score
        total_width += (high - low)
        
        results.append({
            "timestamp": str(timestamp),
            "actual": float(actual_price),
            "predicted_low": float(low),
            "predicted_high": float(high),
            "is_inside": bool(is_inside),
            "winkler_score": float(w_score)
        })
        
    # Metrics
    coverage = float(coverage_count / len(results))
    avg_width = float(total_width / len(results))
    avg_winkler = float(total_winkler / len(results))
    
    print("\nBacktest Results:")
    print(f"Coverage: {coverage:.4f}")
    print(f"Average Width: {avg_width:.2f}")
    print(f"Average Winkler Score: {avg_winkler:.2f}")
    
    # Save to JSONL
    with open("backtest_results.jsonl", "w") as f:
        for entry in results:
            f.write(json.dumps(entry) + "\n")
            
    # Save summary for dashboard
    summary = {
        "coverage": coverage,
        "avg_width": avg_width,
        "avg_winkler": avg_winkler
    }
    with open("backtest_summary.json", "w") as f:
        json.dump(summary, f)

    return summary

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run BTCUSDT 1h next-bar interval backtest.")
    parser.add_argument("--days", type=int, default=30, help="Backtest horizon in days (default: 30)")
    parser.add_argument("--n-sims", type=int, default=5000, help="Monte Carlo paths per prediction (default: 5000)")
    parser.add_argument("--seed-base", type=int, default=None, help="Optional base seed for reproducible runs")
    args = parser.parse_args()

    run_backtest(days=args.days, n_sims=args.n_sims, seed_base=args.seed_base)
