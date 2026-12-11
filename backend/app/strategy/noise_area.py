"""Noise-area intraday momentum (Zarattini, Aziz & Barbon, "Beat the Market"), frozen as pre-registered.

Rules: docs/PREREGISTRO_ESTRATEGIAS_PUBLICADAS.md (S3). This is the exact code that was backtested on
2015-2026 and validated once on 2010-2014; the forward test runs it unchanged. Prices are NQ points on
roll-adjusted 1m bars; one contract.
"""
import math
import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

RTH_START, SLOTS = 9 * 60 + 30, 390          # 09:30 .. 15:59 bar opens, New York time
MIN_NOISE_DAYS = 10                          # of the 14-day noise lookback


@dataclass
class Trades:
    """Trades plus each trade's gross P&L per day (one row per day it contributes)."""
    rows: list = field(default_factory=list)      # dict per trade
    contrib: list = field(default_factory=list)   # (trade_index, day_index, gross points)

    def add(self, row: dict, contributions: list[tuple[int, float]]) -> None:
        i = len(self.rows)
        self.rows.append(row)
        self.contrib.extend((i, d, g) for d, g in contributions)


def load_sessions(paths):
    return sessions_from_frame(pd.concat([pd.read_csv(p) for p in paths], ignore_index=True))


def sessions_from_frame(df: pd.DataFrame) -> dict:
    """Regular-session 1m bars as (days x 390) arrays: open, high, low, close, volume, day_close, last_slot, days."""
    ts = pd.to_datetime(df.timestamp, utc=True).dt.tz_convert("America/New_York")
    slot = ts.dt.hour * 60 + ts.dt.minute - RTH_START
    keep = (slot >= 0) & (slot < SLOTS)
    df, ts, slot = df[keep], ts[keep], slot[keep]
    dates = ts.dt.date
    days = np.array(sorted(dates.unique()))
    d_idx = pd.Index(days).get_indexer(dates)
    shape = (len(days), SLOTS)
    m = {}
    for col in ("open", "high", "low", "close", "volume"):
        a = np.full(shape, np.nan)
        a[d_idx, slot.values] = df[col].values
        m[col] = a
    last = np.array([np.flatnonzero(~np.isnan(row)).max() for row in m["close"]])
    m["day_close"] = m["close"][np.arange(len(days)), last]
    m["last_slot"] = last
    m["days"] = pd.to_datetime(days)
    return m


def noise_area(m, lookback: int = 14) -> Trades:
    t = Trades()
    O, H, L, C, V = m["open"], m["high"], m["low"], m["close"], m["volume"]
    move = np.abs(C - O[:, [0]])
    typical = (H + L + C) / 3
    pv = np.nan_to_num(typical * V).cumsum(axis=1)
    vol = np.nan_to_num(V).cumsum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        vwap = pv / vol
    checks = range(29, 360, 30)                                  # closes of 09:59, 10:29, ..., 15:29
    for d in range(lookback + 1, len(m["days"])):
        if np.isnan(O[d, 0]):
            continue
        window = move[d - lookback:d]
        # Early-close days leave afternoon minutes empty; average the days that have them (at least 10 of 14).
        enough = (~np.isnan(window)).sum(axis=0) >= MIN_NOISE_DAYS
        with np.errstate(invalid="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            sigma = np.where(enough, np.nanmean(window, axis=0), np.nan)
        prev = m["day_close"][d - 1]
        upper = max(O[d, 0], prev) + sigma
        lower = min(O[d, 0], prev) - sigma
        pos, entry = 0, 0.0

        def close_trade(price, reason):
            gross = (price - entry) * pos
            t.add(dict(date=m["days"][d], side=pos, entry=entry, exit=price, reason=reason, gross=gross),
                  [(d, gross)])

        for s in checks:
            p = C[d, s]
            if s > m["last_slot"][d] or np.isnan(p) or np.isnan(upper[s]):
                continue
            want = pos
            if pos == 0:
                want = 1 if p > upper[s] else -1 if p < lower[s] else 0
            elif pos == 1:
                want = -1 if p < lower[s] else 0 if p < max(upper[s], vwap[d, s]) else 1
            else:
                want = 1 if p > upper[s] else 0 if p > min(lower[s], vwap[d, s]) else -1
            if want != pos:
                if pos != 0:
                    close_trade(p, "flip" if want else "trail")
                pos, entry = want, p
        if pos != 0:
            close_trade(C[d, m["last_slot"][d]], "close")
    return t


def daily_series(trades: Trades, n_days: int, cost: float, signs=None) -> np.ndarray:
    """Daily net P&L; cost is charged on each trade's last day. signs: (runs, trades) of +-1."""
    if not trades.rows:
        return np.zeros(n_days) if signs is None else np.zeros((len(signs), n_days))
    c = np.array(trades.contrib)
    tid, day, gross = c[:, 0].astype(int), c[:, 1].astype(int), c[:, 2]
    last_day = np.zeros(len(trades.rows), dtype=int)
    np.maximum.at(last_day, tid, day)
    costs = np.bincount(last_day, weights=np.full(len(trades.rows), cost), minlength=n_days)
    if signs is None:
        return np.bincount(day, weights=gross, minlength=n_days) - costs
    out = np.empty((len(signs), n_days))
    for r, s in enumerate(signs):
        out[r] = np.bincount(day, weights=gross * s[tid], minlength=n_days) - costs
    return out


def sharpe(x: np.ndarray) -> float:
    sd = x.std(ddof=1)
    return float(x.mean() / sd * math.sqrt(252)) if sd > 0 else float("nan")
