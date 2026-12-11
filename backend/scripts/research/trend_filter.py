"""Does trading with the higher-timeframe trend help? Grid over EMA length and timeframe.

    python scripts/research/trend_filter.py <1m csv> <delay_minutes> <export.csv> [<export.csv> ...]

A setup is "with trend" when, at its decision time (created_at + delay_minutes: 5 for setups without
1m confirmation, 1 with it), the last fully closed 15m / 1h / daily (18:00 NY day) close is above its
EMA(N) for longs, or below it for shorts. Only closed bars are used, so there is no lookahead.
Prints net R of with-trend vs counter-trend setups, per exit, and for each half of the years.
"""
import sys

import numpy as np
import pandas as pd

TIMEFRAMES = (("15m", "15min", {}), ("1h", "1h", {}), ("1d", "1D", {"offset": "18h"}))
LENGTHS = (20, 50, 200)


def closed_bars(csv_path: str) -> dict[str, pd.Series]:
    df = pd.read_csv(csv_path, usecols=["timestamp", "close"], parse_dates=["timestamp"]).set_index("timestamp")
    ny = df.close.tz_convert("America/New_York")
    out = {}
    for name, rule, kw in TIMEFRAMES:
        bars = ny.resample(rule, label="left", closed="left", **kw).last().dropna()
        bars.index = (bars.index + pd.Timedelta(rule)).tz_convert("UTC")  # index = bar close time
        out[name] = bars
    return out


def add_trend(setups: pd.DataFrame, bars: dict[str, pd.Series], delay: pd.Timedelta) -> pd.DataFrame:
    decision = pd.DatetimeIndex(pd.to_datetime(setups.created_at, utc=True) + delay)
    for name, closes in bars.items():
        for n in LENGTHS:
            ema = closes.ewm(span=n, adjust=False).mean()
            idx = closes.index.searchsorted(decision, side="right") - 1
            safe = np.clip(idx, 0, None)
            setups[f"up_{name}_{n}"] = np.where(idx >= n, closes.values[safe] > ema.values[safe], np.nan)
    return setups


def report(s: pd.DataFrame) -> None:
    s = s[s.filled == True]  # noqa: E712
    years = sorted(s.year.unique())
    split = years[len(years) // 2]
    print(f"filled={len(s)}  halves: <{split} / >={split}")
    print(f"{'feature':12} {'exit':4} {'n_with':>6} {'with_R':>7} {'se':>6} {'n_ctr':>6} {'ctr_R':>7} | "
          f"{'half A':>7} {'half B':>7} {'yrs+':>4}")
    for f in [c for c in s.columns if c.startswith("up_")]:
        d = s.dropna(subset=[f])
        long = d.direction == "LONG"
        with_trend = (long & (d[f] == 1)) | (~long & (d[f] == 0))
        for k in (1, 2, 3):
            r = d[f"net_r_tp{k}"]
            a, c = r[with_trend], r[~with_trend]
            ya = d.year[with_trend]
            half_a, half_b = a[ya < split].mean(), a[ya >= split].mean()
            positive_years = sum(a[ya == y].mean() > 0 for y in years)
            print(f"{f:12} TP{k}  {len(a):6} {a.mean():+7.3f} {a.std() / np.sqrt(len(a)):6.3f} {len(c):6} "
                  f"{c.mean():+7.3f} | {half_a:+7.3f} {half_b:+7.3f} {positive_years:4}")


if __name__ == "__main__":
    data_csv, delay, *exports = sys.argv[1:]
    setups = pd.concat([pd.read_csv(p) for p in exports], ignore_index=True)
    report(add_trend(setups, closed_bars(data_csv), pd.Timedelta(minutes=int(delay))))
