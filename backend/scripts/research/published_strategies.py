"""Published NQ strategies, run once under the rules fixed in docs/PREREGISTRO_ESTRATEGIAS_PUBLICADAS.md.

    python scripts/research/published_strategies.py <out_dir> [--periods 2010-2014,2010,2011] <adjusted 1m csv> [...]

S1 ORB 5 min (Zarattini & Aziz), S2 last-half-hour momentum (Gao et al.), S3 "noise area" momentum
(Zarattini, Aziz & Barbon), S4 Connors RSI(2). One contract, results in NQ points, regular session only.
Writes one trades CSV per strategy to <out_dir> and prints the pre-registered metrics.
"""
import math
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

import _path  # noqa: F401
from app.strategy.noise_area import Trades, daily_series, load_sessions, noise_area, sharpe  # noqa: F401

COSTS = {"base": 0.75, "stress": 2.0}        # points per round trip
PERIODS = {"2015-2019": (2015, 2019), "2020-2026": (2020, 2026), "total": (2015, 2026)}
N_RANDOM = 1000
SEED = 20261208


# ---------------------------------------------------------------- strategies

def orb(m) -> Trades:
    t = Trades()
    O, H, L, C = m["open"], m["high"], m["low"], m["close"]
    for d in range(len(m["days"])):
        if np.isnan(O[d, 0]) or np.isnan(C[d, 4]) or np.isnan(O[d, 5]):
            continue
        o, c = O[d, 0], C[d, 4]
        if c == o:
            continue
        side = 1 if c > o else -1
        hi, lo = np.nanmax(H[d, :5]), np.nanmin(L[d, :5])
        entry = O[d, 5]
        stop = lo if side == 1 else hi
        risk = (entry - stop) * side
        if risk <= 0:
            continue
        target = entry + 10 * risk * side
        last = m["last_slot"][d]
        exit_price, reason = C[d, last], "close"
        for s in range(5, last + 1):
            if np.isnan(O[d, s]):
                continue
            if (O[d, s] - stop) * side <= 0:                      # opened through the stop
                exit_price, reason = O[d, s], "stop"
                break
            if (L[d, s] if side == 1 else H[d, s]) * side <= stop * side:
                exit_price, reason = stop, "stop"
                break
            if (H[d, s] if side == 1 else L[d, s]) * side >= target * side:
                exit_price, reason = target, "target"
                break
        gross = (exit_price - entry) * side
        t.add(dict(date=m["days"][d], side=side, entry=entry, exit=exit_price, reason=reason, risk=risk,
                   gross=gross), [(d, gross)])
    return t


def last_half_hour(m) -> Trades:
    t = Trades()
    O, C = m["open"], m["close"]
    for d in range(1, len(m["days"])):
        first = C[d, 29] - m["day_close"][d - 1]
        if np.isnan(first) or first == 0 or np.isnan(O[d, 360]) or np.isnan(C[d, 389]):
            continue
        side = 1 if first > 0 else -1
        gross = (C[d, 389] - O[d, 360]) * side
        t.add(dict(date=m["days"][d], side=side, entry=O[d, 360], exit=C[d, 389], signal=first, gross=gross),
              [(d, gross)])
    return t


def rsi2(m) -> Trades:
    t = Trades()
    close = pd.Series(m["day_close"])
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
    rsi = 100 - 100 / (1 + gain / loss)
    sma200, sma5 = close.rolling(200).mean(), close.rolling(5).mean()
    entry_day = None
    for d in range(len(close)):
        if entry_day is None:
            if not np.isnan(sma200[d]) and close[d] > sma200[d] and rsi[d] < 5:
                entry_day = d
        elif close[d] > sma5[d]:
            contributions = [(k, close[k] - close[k - 1]) for k in range(entry_day + 1, d + 1)]
            t.add(dict(date=m["days"][d], entry_date=m["days"][entry_day], side=1, entry=close[entry_day],
                       exit=close[d], days_held=d - entry_day, gross=close[d] - close[entry_day]), contributions)
            entry_day = None
    return t


STRATEGIES = {"S1_orb5": orb, "S2_last_half_hour": last_half_hour, "S3_noise_area": noise_area, "S4_rsi2": rsi2}


# ---------------------------------------------------------------- metrics

def deflated_sharpe(daily: np.ndarray, trial_srs: list[float]) -> float:
    """Bailey & Lopez de Prado. Sharpe ratios in per-day units."""
    n = len(trial_srs)
    sr = daily.mean() / daily.std(ddof=1)
    gamma = 0.5772156649
    nd = NormalDist()
    sr0 = math.sqrt(np.var(trial_srs, ddof=1)) * ((1 - gamma) * nd.inv_cdf(1 - 1 / n) +
                                                    gamma * nd.inv_cdf(1 - 1 / (n * math.e)))
    s = pd.Series(daily)
    skew, kurt = s.skew(), s.kurt() + 3
    denom = math.sqrt(max(1 - skew * sr + (kurt - 1) / 4 * sr ** 2, 1e-12))
    return nd.cdf((sr - sr0) * math.sqrt(len(daily) - 1) / denom)


def parse_periods(spec: str) -> dict:
    out = {}
    for item in spec.split(","):
        y0, _, y1 = item.partition("-")
        out[item] = (int(y0), int(y1 or y0))
    return out


def main(out_dir: str, *paths: str) -> None:
    global PERIODS
    if paths and paths[0] == "--periods":
        PERIODS, paths = parse_periods(paths[1]), paths[2:]
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    m = load_sessions(paths)
    years = m["days"].year
    n_days = len(m["days"])
    print(f"{n_days} RTH days {m['days'][0]:%Y-%m-%d} -> {m['days'][-1]:%Y-%m-%d}")
    rng = np.random.default_rng(SEED)
    results = {name: fn(m) for name, fn in STRATEGIES.items()}
    for name, tr in results.items():
        pd.DataFrame(tr.rows).to_csv(out / f"{name}_trades.csv", index=False)

    bh = np.r_[0.0, np.diff(m["day_close"])]
    trial_srs = {}
    for cost_name, cost in COSTS.items():
        print(f"\n===== costs: {cost_name} ({cost} pts per round trip)")
        print(f"{'strategy':18} {'period':9} {'trades':>6} {'net/trade':>10} {'se':>6} {'win%':>5} "
              f"{'pts/yr':>8} {'Sharpe':>7} {'p_rand':>6}")
        for name, tr in results.items():
            rows = pd.DataFrame(tr.rows)
            daily = daily_series(tr, n_days, cost)
            signs = rng.choice([-1.0, 1.0], size=(N_RANDOM, len(tr.rows)))
            rand = daily_series(tr, n_days, cost, signs)
            if cost_name == "base":
                trial_srs[name] = daily.mean() / daily.std(ddof=1)
            for pname, (y0, y1) in PERIODS.items():
                in_days = (years >= y0) & (years <= y1)
                tsel = (rows.date.dt.year >= y0) & (rows.date.dt.year <= y1)
                net = rows.gross[tsel] - cost
                if len(net) < 2:
                    print(f"{name:18} {pname:9} {len(net):6}  (too few trades)")
                    continue
                sr = sharpe(daily[in_days])
                rand_sr = np.array([sharpe(r[in_days]) for r in rand])
                p = float((rand_sr >= sr).mean())
                extra = ""
                if name == "S1_orb5":
                    extra = f"  R/trade {(net / rows.risk[tsel]).mean():+.3f}"
                print(f"{name:18} {pname:9} {len(net):6} {net.mean():+10.2f} {net.std(ddof=1) / math.sqrt(len(net)):6.2f} "
                      f"{(net > 0).mean() * 100:5.1f} {daily[in_days].sum() / (in_days.sum() / 252):+8.1f} "
                      f"{sr:+7.2f} {p:6.3f}{extra}")
        for pname, (y0, y1) in PERIODS.items():
            in_days = (years >= y0) & (years <= y1)
            print(f"{'buy_and_hold':18} {pname:9} {'':6} {'':10} {'':6} {'':5} "
                  f"{bh[in_days].sum() / (in_days.sum() / 252):+8.1f} {sharpe(bh[in_days]):+7.2f}")

    print(f"\nDeflated Sharpe (total, base costs, N={len(trial_srs)}):")
    for name, tr in results.items():
        daily = daily_series(tr, n_days, COSTS["base"])
        print(f"  {name:18} {deflated_sharpe(daily, list(trial_srs.values())):.3f}")


if __name__ == "__main__":
    main(*sys.argv[1:])
