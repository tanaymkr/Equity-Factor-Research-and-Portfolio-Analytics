# Low volatility in Indian large caps, 2022–2026

**Question.** Did the calmest Nifty 100 stocks (lowest 12-month volatility of
daily returns) earn better returns, or better returns for their risk?

**Answer.** Not better returns; lower risk. The signal did not predict next
month's returns (information coefficient 0.019, t = 0.59). But a portfolio
of the calmest fifth was much less volatile than the index (14.1% against
15.3%) and the equal-weighted universe (16.9%), with a smaller worst fall
(−17.3% against −21.2% for the universe), and returned 10.4% a year after
costs against 9.5% for the index. Its Sharpe ratio (0.28) was above the
index's (0.20) but below the equal-weighted universe's (0.37).

Run it: double-click `scripts/Run_Low_Volatility_Study.bat`, or
`python scripts/run_factor_study.py --rules examples/low_volatility_study.json`.

## Rules

Identical to the [momentum study](momentum-study.md) except the signal, and
fixed in [`examples/low_volatility_study.json`](../../examples/low_volatility_study.json)
before the first run.

| Item | Rule |
| --- | --- |
| Universe | Nifty 100 members on each date (point-in-time), corrected prices |
| Signal | Minus the annualised standard deviation of daily returns over the last 12 months (252 sessions, at least 80% present), so calmer stocks score higher; winsorised and standardised across members |
| Portfolio | Top 20% of members by signal, equal weights, monthly, 20 bps per side |
| Test period | Holding months ending on or after 1 October 2025 (14 months) |

## Results (May 2022 to November 2026, 56 months)

| Period | Mean IC | t-stat |
| --- | --- | --- |
| Full period | 0.019 | 0.59 |
| In-sample (42 months) | 0.019 | 0.48 |
| Test (14 months) | 0.020 | 0.34 |

Average next-month return by fifth, from most to least volatile: 1.13%,
1.12%, 1.16%, 1.22% and 0.96% for the calmest. Results are the same with 3-
or 6-month volatility windows (IC 0.015 and 0.018).

| Series, after costs | Return a year | Volatility | Sharpe | Max drawdown |
| --- | --- | --- | --- | --- |
| Low volatility, top fifth | 10.4% | 14.1% | 0.28 | −17.3% |
| Equal-weighted universe | 12.7% | 16.9% | 0.37 | −21.2% |
| NIFTY 100 index | 9.5% | 15.3% | 0.20 | −16.4% |

Turnover averaged 12% a month, half that of momentum, because volatility
rankings change slowly; costs took 0.7 points a year. In the held-back 14
months the portfolio returned 3.1% a year against 5.8% for the index, with
lower volatility (17.2% against 20.2%).

## What it means

Low volatility behaved as the "low-risk anomaly" literature would lead you to
expect in a short sample: it did not rank returns, but it delivered close to
market returns with less risk. That makes it a better basis for an index or a
defensive portfolio than for return prediction, which is how the
[factor indices](../indices/factor-indices.md) and the
[portfolio study](portfolio-study.md) use it.

Limitations are the same as for the momentum study: about four and a half
years of data, about 1.4% of member-months without vendor prices, and
price-only returns. Low-volatility stocks tend to pay higher dividends, so
excluding dividends probably understates this portfolio slightly.
