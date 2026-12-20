"""Risk statistics for daily and monthly return series."""

import math

import numpy as np
import pandas as pd


def daily_risk(returns, benchmark, risk_free=0.0):
    """Annualised return and risk of a daily return series."""
    r = returns.dropna()
    if len(r) < 20:
        raise ValueError("Need at least 20 daily returns")
    wealth = (1 + r).cumprod()
    years = len(r) / 252
    annual = wealth.iloc[-1] ** (1 / years) - 1
    vol = r.std() * math.sqrt(252)
    drawdown = wealth / wealth.cummax().clip(lower=1) - 1
    b = benchmark.reindex(r.index)
    both = pd.concat([r, b], axis=1).dropna()
    beta = both.cov().iloc[0, 1] / both.iloc[:, 1].var()
    stats = {
        "days": len(r),
        "annual_return": float(annual),
        "annual_volatility": float(vol),
        "sharpe": float((annual - risk_free) / vol) if vol > 0 else None,
        "max_drawdown": float(min(drawdown.min(), 0.0)),
        "beta": float(beta),
        "correlation": float(both.corr().iloc[0, 1]),
    }
    for level in (0.95, 0.99):
        var, es = value_at_risk(r, level)
        pct = int(level * 100)
        stats[f"var_{pct}"] = var
        stats[f"es_{pct}"] = es
    return stats


def value_at_risk(returns, level=0.95):
    """Historical one-day VaR and Expected Shortfall, as positive losses.

    VaR is the loss exceeded on (1 - level) of days; Expected Shortfall is
    the average loss on those days.
    """
    r = returns.dropna().to_numpy()
    cut = np.quantile(r, 1 - level)
    tail = r[r <= cut]
    return float(-cut), float(-tail.mean())


def window_return(returns, start, end):
    r = returns.loc[start:end].dropna()
    return float((1 + r).prod() - 1) if len(r) else None


def worst_drawdown_window(levels):
    """(peak date, trough date, fall) of the deepest peak-to-trough fall."""
    peak = levels.cummax()
    dd = levels / peak - 1
    trough = dd.idxmin()
    start = levels.loc[:trough].idxmax()
    return start, trough, float(dd.min())


def regression(y, factors):
    """Ordinary least squares with an intercept: coefficients and t-stats.

    ``y`` is a Series and ``factors`` a DataFrame on the same index.
    """
    data = pd.concat([y.rename("y"), factors], axis=1).dropna()
    n, k = len(data), factors.shape[1] + 1
    if n <= k + 2:
        raise ValueError("Too few observations for the regression")
    x = np.column_stack([np.ones(n), data[factors.columns].to_numpy()])
    yv = data["y"].to_numpy()
    coef, *_ = np.linalg.lstsq(x, yv, rcond=None)
    resid = yv - x @ coef
    sigma2 = resid @ resid / (n - k)
    se = np.sqrt(np.diag(sigma2 * np.linalg.inv(x.T @ x)))
    names = ["alpha", *factors.columns]
    r2 = 1 - (resid @ resid) / ((yv - yv.mean()) @ (yv - yv.mean()))
    return {
        "observations": n,
        "r_squared": float(r2),
        "coefficients": {
            name: {"value": float(c), "t_stat": float(c / s) if s > 0 else None}
            for name, c, s in zip(names, coef, se, strict=True)
        },
    }
