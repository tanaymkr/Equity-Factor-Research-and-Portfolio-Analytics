"""Covariance estimation and portfolio weighting schemes.

All schemes are long-only and fully invested, with an optional cap on any
one stock. Optimised schemes use SciPy's SLSQP solver.
"""

import numpy as np
import pandas as pd
from scipy.optimize import minimize


def sample_covariance(returns):
    """Annualised sample covariance of daily returns (complete rows only)."""
    clean = returns.dropna()
    if len(clean) < 2:
        raise ValueError("Need at least two complete days of returns")
    return clean.cov() * 252


def ledoit_wolf(returns):
    """Ledoit-Wolf (2004) shrinkage of the sample covariance towards a scaled
    identity, with the optimal shrinkage intensity estimated from the data.

    With about 250 days and 20-100 stocks the sample covariance is noisy and
    its smallest eigenvalues are too small, so minimum-variance portfolios
    built on it pile into a few names. Shrinkage corrects most of that.
    Returns (annualised covariance, shrinkage intensity).
    """
    x = returns.dropna()
    n, p = x.shape
    if n < 2:
        raise ValueError("Need at least two complete days of returns")
    x = x - x.mean()
    s = (x.T @ x).to_numpy() / n
    mu = np.trace(s) / p
    target = mu * np.eye(p)
    d2 = np.sum((s - target) ** 2) / p
    xv = x.to_numpy()
    b2 = sum(np.sum((np.outer(r, r) - s) ** 2) for r in xv) / (n * n * p)
    b2 = min(b2, d2)
    shrink = b2 / d2 if d2 > 0 else 1.0
    cov = shrink * target + (1 - shrink) * s
    return pd.DataFrame(
        cov * 252, index=returns.columns, columns=returns.columns
    ), float(shrink)


def equal(names):
    return pd.Series(1 / len(names), index=list(names))


def inverse_volatility(vol, cap=1.0):
    w = 1 / vol
    return cap_weights(w / w.sum(), cap)


def cap_weights(weights, cap):
    """Cap weights and spread the excess pro rata over the rest."""
    w = weights.astype(float).copy()
    if cap * len(w) < 1 - 1e-12:
        raise ValueError("The cap is too low for the number of names")
    for _ in range(len(w)):
        over = w > cap + 1e-12
        if not over.any():
            break
        excess = (w[over] - cap).sum()
        w[over] = cap
        free = ~over & (w < cap)
        w[free] += excess * w[free] / w[free].sum()
    return w / w.sum()


def _solve(objective, n, cap, start=None):
    x0 = np.full(n, 1 / n) if start is None else start
    result = minimize(
        objective,
        x0,
        method="SLSQP",
        bounds=[(0.0, cap)] * n,
        constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}],
        options={"maxiter": 500, "ftol": 1e-12},
    )
    if not result.success:
        raise ValueError(f"Optimiser failed: {result.message}")
    w = np.clip(result.x, 0, None)
    return w / w.sum()


def minimum_variance(cov, cap=0.1):
    c = cov.to_numpy()
    w = _solve(lambda w: w @ c @ w, len(c), cap)
    return _tidy(pd.Series(w, index=cov.index))


def mean_variance(scores, cov, risk_aversion, cap=0.1):
    """Maximise score exposure minus risk_aversion x variance.

    The standardised signal stands in for expected return, so the result
    leans towards high scores while keeping risk and concentration down.
    """
    z = scores.reindex(cov.index).to_numpy()
    c = cov.to_numpy()
    w = _solve(lambda w: -(z @ w) + risk_aversion * (w @ c @ w), len(c), cap)
    return _tidy(pd.Series(w, index=cov.index))


def _tidy(w, floor=1e-4):
    """Drop dust positions below ``floor`` and renormalise."""
    w = w[w >= floor]
    return w / w.sum()


def portfolio_volatility(weights, cov):
    w = weights.reindex(cov.index).fillna(0).to_numpy()
    return float(np.sqrt(w @ cov.to_numpy() @ w))
