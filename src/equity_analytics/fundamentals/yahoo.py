"""Annual financial statements from Yahoo Finance's fundamentals time series.

The endpoint serves about the four most recent fiscal years, as Yahoo holds
them on the day of the download: a restated year replaces the figures first
published, and share counts are restated for later splits and bonus issues,
so they are on the same basis as Yahoo's split-adjusted prices. Yahoo does not
say when a figure was published. Each download is therefore saved unchanged
with its retrieval time, and research applies its own publication lag.
"""

import json
import math
import time
from datetime import UTC, datetime
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from ..market.store import iso_date, utc_timestamp

ENDPOINT = (
    "https://query2.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/"
)
PROVIDER = "Yahoo Finance fundamentals time series"

# Annual items from the income statement, balance sheet and cash-flow
# statement, using Yahoo's names.
ANNUAL = (
    "OperatingRevenue",
    "TotalRevenue",
    "EBIT",
    "PretaxIncome",
    "NetIncome",
    "NetIncomeCommonStockholders",
    "NetIncomeFromContinuingOperationNetMinorityInterest",
    "NetIncomeDiscontinuousOperations",
    "NormalizedIncome",
    "CommonStockEquity",
    "StockholdersEquity",
    "TotalAssets",
    "TotalDebt",
    "CashAndCashEquivalents",
    "OrdinarySharesNumber",
    "ShareIssued",
    "OperatingCashFlow",
    "CapitalExpenditure",
    "FreeCashFlow",
    "CashDividendsPaid",
)
# Quarterly share counts show how recently Yahoo restated the share basis.
QUARTERLY = ("OrdinarySharesNumber",)
FREQUENCIES = {"annual": "12M", "quarterly": "3M"}
SHARE_ITEMS = {"OrdinarySharesNumber", "ShareIssued"}
INSTRUMENT_KEYS = ("instrument_id", "ticker", "name", "currency", "kind")


def request_url(ticker, start, end):
    """URL for every configured item of one ticker between two dates."""
    first, last = iso_date(start), iso_date(end)
    if first >= last:
        raise ValueError("Start must precede the end date")
    types = [f"annual{name}" for name in ANNUAL] + [
        f"quarterly{name}" for name in QUARTERLY
    ]
    params = {
        "symbol": ticker,
        "type": ",".join(types),
        "period1": int(datetime.combine(first, datetime.min.time(), UTC).timestamp()),
        "period2": int(datetime.combine(last, datetime.min.time(), UTC).timestamp()),
    }
    return ENDPOINT + quote(ticker, safe="") + "?" + urlencode(params, safe=",")


def _split_type(name):
    for frequency in FREQUENCIES:
        if name.startswith(frequency):
            return frequency, name[len(frequency) :]
    raise ValueError(f"Unexpected item type {name}")


def normalize(raw, instrument, url, retrieved_at):
    """Turn one provider response into a validated snapshot.

    Observations whose period type does not match their frequency are left
    out and counted, so nothing labelled quarterly is read as annual.
    """
    try:
        block = raw["timeseries"]
        results = block["result"]
    except (KeyError, TypeError):
        raise ValueError("Provider response has no timeseries result") from None
    if block.get("error"):
        raise ValueError(f"Provider error: {block['error']}")
    periods, skipped = {}, 0
    for item in results or []:
        meta = item.get("meta", {})
        name = meta.get("type", [None])[0]
        symbol = meta.get("symbol", [instrument["ticker"]])[0]
        if str(symbol).upper() != instrument["ticker"].upper():
            raise ValueError(f"Provider returned {symbol} for {instrument['ticker']}")
        frequency, field = _split_type(name)
        for obs in item.get(name) or []:
            value = ((obs or {}).get("reportedValue") or {}).get("raw")
            if value is None:
                continue
            if obs.get("periodType") != FREQUENCIES[frequency]:
                skipped += 1
                continue
            currency = obs.get("currencyCode")
            if currency not in (None, instrument["currency"]):
                raise ValueError(
                    f"{instrument['ticker']} {field}: currency {currency} differs "
                    f"from {instrument['currency']}"
                )
            values = periods.setdefault((frequency, obs["asOfDate"]), {})
            values[field] = float(value)
    if not periods:
        raise ValueError(f"No financial statements for {instrument['ticker']}")
    snapshot = {
        "schema_version": 1,
        "instrument": {k: instrument[k] for k in INSTRUMENT_KEYS},
        "source": {
            "provider": PROVIDER,
            "url": url,
            "retrieved_at": retrieved_at,
            "skipped_observations": skipped,
            "note": "Figures as Yahoo held them on the retrieval date: restated "
            "years replace published ones and share counts are restated for later "
            "splits and bonus issues. Publication dates are not provided.",
        },
        "periods": [
            {
                "frequency": frequency,
                "period_end": day,
                "values": dict(sorted(values.items())),
            }
            for (frequency, day), values in sorted(periods.items())
        ],
    }
    validate_snapshot(snapshot)
    return snapshot


def validate_snapshot(s):
    """Reject a snapshot whose structure or values could mislead research."""
    if s.get("schema_version") != 1:
        raise ValueError("Unsupported fundamentals snapshot schema")
    instrument = s["instrument"]
    for key in INSTRUMENT_KEYS:
        if not isinstance(instrument.get(key), str) or not instrument[key]:
            raise ValueError(f"Snapshot instrument needs {key}")
    if instrument["kind"] != "equity":
        raise ValueError("Financial statements apply to equities only")
    source = s["source"]
    if source.get("provider") != PROVIDER:
        raise ValueError("Unknown fundamentals provider")
    if not str(source.get("url", "")).startswith("https://"):
        raise ValueError("Snapshot source needs an https URL")
    if not isinstance(source.get("retrieved_at"), str):
        raise TypeError("Snapshot source needs a retrieval time")
    utc_timestamp(source["retrieved_at"])
    periods = s.get("periods")
    if not isinstance(periods, list) or not periods:
        raise ValueError("Snapshot has no periods")
    seen = set()
    for p in periods:
        key = (p.get("frequency"), p.get("period_end"))
        if key[0] not in FREQUENCIES:
            raise ValueError(f"Unknown frequency {key[0]}")
        iso_date(key[1])
        if key in seen:
            raise ValueError(f"Duplicate period {key}")
        seen.add(key)
        values = p.get("values")
        if not isinstance(values, dict) or not values:
            raise ValueError(f"Period {key} has no values")
        for field, value in values.items():
            allowed = ANNUAL if key[0] == "annual" else QUARTERLY
            if field not in allowed:
                raise ValueError(f"Unexpected item {field} in {key}")
            if type(value) is not float or not math.isfinite(value):
                raise ValueError(f"{field} in {key} must be a finite number")
            if field in SHARE_ITEMS and value <= 0:
                raise ValueError(f"{field} in {key} must be positive")
    if [(p["frequency"], p["period_end"]) for p in periods] != sorted(seen):
        raise ValueError("Periods must be sorted by frequency and date")
    return s


def download(instrument, start, end, *, attempts=3, opener=urlopen, sleep=time.sleep):
    """Fetch and normalise one instrument; retries briefly on rate limits."""
    url = request_url(instrument["ticker"], start, end)
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(attempts):
        try:
            with opener(request, timeout=30) as response:
                raw = json.load(response)
            break
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise
            sleep(2**attempt)
    retrieved_at = datetime.now(UTC).isoformat(timespec="seconds")
    return normalize(raw, instrument, url, retrieved_at)
