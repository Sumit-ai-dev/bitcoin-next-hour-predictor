import numpy as np
import pandas as pd
from scipy import stats

# ─── Helpers ──────────────────────────────────────────────────────────────────

def rolling_entropy(x, window=60, bins=20):
    """Shannon entropy of the distribution of values in a rolling window."""
    def ent(v):
        p, _ = np.histogram(v, bins=bins, density=True)
        p = p[p > 0]
        return float(-np.sum(p * np.log(p)))
    return x.rolling(window).apply(ent, raw=True)


def update_params(p, sigma2, bar_sigma2, t):
    """Adaptive learning-rate update for mean-reversion strength gamma."""
    err = sigma2 - bar_sigma2
    lr = p['eta'] / (1 + t**0.55)
    p['gamma'] = float(np.clip(p['gamma'] + lr * err, 0.01, 0.5))
    return p


# ─── Core GBM Simulator ───────────────────────────────────────────────────────

def simulate_cyber_gbm(S0, mu, sigma2_now, bar_sigma2, params, nu,
                       rng, n_steps=1, dt=1, eps=1e-9):
    """
    Simulate one path of the Cyber GBM model.

    Key design:
      - sigma2 is initialised from calibrated rolling vol, not raw sigma_fig.
      - Student-t draws (not Normal) to capture fat tails.
      - Variance rescaled so draws have unit variance before multiplying sigma.
    """
    S = np.empty(n_steps + 1)
    S[0] = S0
    sigma2 = sigma2_now

    for t in range(1, n_steps + 1):
        # Mean-reversion toward long-run variance
        sigma2 = sigma2 + params['gamma'] * (bar_sigma2 - sigma2)
        sigma2 = float(np.clip(sigma2, eps, 0.5))

        # Student-t innovation (rescaled to unit variance)
        Z = float(rng.standard_t(nu) * np.sqrt((nu - 2.0) / nu))

        S[t] = S[t - 1] * np.exp(
            (mu - 0.5 * sigma2) * dt + np.sqrt(sigma2 * dt) * Z
        )
        params = update_params(params, sigma2, bar_sigma2, t)

    return S


# ─── Public API ───────────────────────────────────────────────────────────────

def get_prediction_range(prices: pd.Series, n_sims: int = 5000, n_steps: int = 1,
                         vol_window: int = 20, long_vol_window: int = 168,
                         seed: int = None):
    """
    Compute the 95 % prediction interval for the *next* 1-hour bar.

    Parameters
    ----------
    prices      : pd.Series of close prices (most recent last), at least 100 bars
    n_sims      : number of Monte-Carlo paths
    n_steps     : bars to simulate ahead (1 = next hour)
    vol_window  : short rolling window for current vol estimate
    long_vol_window : window for long-run vol (mean-reversion target)

    Returns
    -------
    (low, high) : 2.5th and 97.5th percentile of simulated final prices
    """
    if len(prices) < max(100, long_vol_window):
        return None, None

    # Log-returns (most recent last)
    log_ret = np.log(prices).diff().dropna()
    mu = float(log_ret.mean())

    # ── Volatility Calibration ────────────────────────────────────────────────
    # Use RECENT rolling std so the model responds to volatility clustering.
    # Annot: we work in log-return space; sigma is per-bar std.
    sigma_series = log_ret.rolling(vol_window).std()
    sigma_now = float(sigma_series.iloc[-1]) * 1.30

    # Long-run sigma (mean-reversion target)
    sigma_long = float(sigma_series.rolling(long_vol_window).mean().iloc[-1]) * 1.30
    if np.isnan(sigma_long):
        sigma_long = sigma_now

    sigma2_now = sigma_now ** 2
    bar_sigma2 = sigma_long ** 2

    # ── Student-t tail calibration ────────────────────────────────────────────
    # Fit degrees-of-freedom to the actual return distribution.
    try:
        resid = log_ret - mu
        nu_fit = float(stats.t.fit(resid.values, floc=0)[0])
        nu = max(3.0, min(nu_fit, 30.0))   # clamp to reasonable range
    except Exception:
        nu = 5.0

    # ── Monte-Carlo Simulation ────────────────────────────────────────────────
    S0 = float(prices.iloc[-1])
    base_params = {'alpha': 0.5, 'delta': 0.3, 'gamma': 0.15, 'kappa': 0.1, 'eta': 5e-4}

    rng = np.random.default_rng(seed)
    final_prices = np.empty(n_sims)
    for i in range(n_sims):
        p = base_params.copy()
        path = simulate_cyber_gbm(
            S0, mu, sigma2_now, bar_sigma2, p, nu, rng=rng, n_steps=n_steps
        )
        final_prices[i] = path[-1]

    low, high = float(np.percentile(final_prices, 2.5)), float(np.percentile(final_prices, 97.5))
    return low, high


# ─── Quick self-test ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    np.random.seed(42)
    test_prices = pd.Series(
        np.exp(np.cumsum(np.random.normal(0.0002, 0.01, 500))) * 78000
    )
    low, high = get_prediction_range(test_prices)
    current = test_prices.iloc[-1]
    print(f"Current price: {current:,.2f}")
    print(f"95% range:     {low:,.2f} — {high:,.2f}")
    print(f"Width:         {high - low:,.2f}  ({(high-low)/current*100:.2f}%)")
