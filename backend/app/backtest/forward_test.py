"""Forward test of the frozen noise-area strategy (stage 1: data downloaded after each session).

Each run downloads only the NQ 1m bars not stored yet (data/forward/raw), measures any new contract roll,
joins them to the tail of the 2021-2026 history for the 14-day noise lookback, adjusts rolls, and runs
app.strategy.noise_area unchanged on every complete regular session from FORWARD_START on.
Rules and the review / stop criteria: docs/PREREGISTRO_ESTRATEGIAS_PUBLICADAS.md (forward test section).
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from app.market_data import rolls as r
from app.market_data.databento_provider import DEFAULT_DATASET, _client, download_ohlcv_1m_csv, estimate_ohlcv_1m
from app.strategy.noise_area import daily_series, noise_area, sessions_from_frame, sharpe

FORWARD_START = date(2026, 12, 1)          # first session after the 2021-2026 download
SYMBOL = "NQ.v.0"
COST_BASE, COST_STRESS = 0.75, 2.0         # NQ points per round trip, as pre-registered
MNQ_USD_PER_POINT = 2.0
HISTORY_DAYS = 40                          # calendar days of history kept for the noise lookback
STOP_DRAWDOWN_POINTS = 2034.0              # largest 2015-2026 backtest drawdown (pre-registered stop)
BACKTEST_NET_PER_TRADE_2020_2026 = 8.20    # reference only

_REPO = Path(__file__).resolve().parents[3]
DATA = _REPO / "data"
HISTORY_CSV = DATA / "NQ_1m_2021-2026.csv"
HISTORY_DBN = DATA / "NQ_1m_2021-2026.dbn.zst"
GAPS = DATA / "NQ_roll_gaps.csv"
FORWARD = DATA / "forward"
RAW = FORWARD / "raw"
NY = "America/New_York"


@dataclass
class Plan:
    start: pd.Timestamp
    end: pd.Timestamp
    bars: int
    cost_usd: float


def _chunks() -> list[Path]:
    return sorted(RAW.glob("NQ_1m_*.csv"))


def stored_until() -> pd.Timestamp:
    """End (exclusive) of the data already on disk."""
    last = None
    for path in _chunks() or [HISTORY_CSV]:
        tail = pd.read_csv(path, usecols=["timestamp"]).timestamp
        if len(tail):
            ts = pd.Timestamp(tail.iloc[-1])
            last = ts if last is None or ts > last else last
    return last + pd.Timedelta(minutes=1)


def available_until(api_key: str | None = None) -> pd.Timestamp:
    rng = _client(api_key).metadata.get_dataset_range(dataset=DEFAULT_DATASET)
    end = rng["end"] if isinstance(rng, dict) else rng.end
    return pd.Timestamp(end).tz_convert("UTC") if pd.Timestamp(end).tzinfo else pd.Timestamp(end, tz="UTC")


def plan_download(api_key: str | None = None) -> Plan | None:
    start, end = stored_until(), available_until(api_key).floor("min")
    if end <= start:
        return None
    est = estimate_ohlcv_1m(SYMBOL, start.isoformat(), end.isoformat(), api_key=api_key)
    return Plan(start, end, est.record_count, est.cost_usd)


def download(plan: Plan, api_key: str | None = None) -> Path:
    RAW.mkdir(parents=True, exist_ok=True)
    name = f"NQ_1m_{plan.start:%Y%m%dT%H%M}_{plan.end:%Y%m%dT%H%M}.csv"
    path = download_ohlcv_1m_csv(SYMBOL, plan.start.isoformat(), plan.end.isoformat(), RAW / name, api_key=api_key)
    log_spend(f"NQ 1m {plan.start:%Y-%m-%d %H:%M} -> {plan.end:%Y-%m-%d %H:%M} UTC", plan.cost_usd)
    return path


def log_spend(item: str, usd: float) -> None:
    FORWARD.mkdir(parents=True, exist_ok=True)
    path = FORWARD / "spend.csv"
    new = not path.is_file()
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["run_at_utc", "item", "estimated_usd"])
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), item, f"{usd:.4f}"])


def new_rolls() -> tuple[list[r.Roll], list[r.Roll], pd.DataFrame]:
    """(known measured rolls, rolls in the forward data still unmeasured, front-contract ids)."""
    front = r.front_contract([HISTORY_DBN] + sorted(RAW.glob("NQ_1m_*.dbn.zst")))
    known = r.load_rolls(GAPS) if GAPS.is_file() else []
    return known, r.unmeasured(r.find_rolls(front), known), front


def measure_rolls(known, missing, front, api_key: str | None = None) -> list[r.Roll]:
    cost = r.estimate_cost(missing)
    nxt = r.fetch_next_contract(missing, api_key=api_key)
    merged = r.merge_rolls(known, r.measure_gaps(front, nxt, missing))
    r.save_rolls(merged, GAPS)
    log_spend(f"roll gaps x{len(missing)}", cost)
    return merged


def last_complete_session(data_end: pd.Timestamp) -> date:
    """Latest New York date whose 16:00 close is covered by data ending at data_end (exclusive)."""
    end_ny = data_end.tz_convert(NY)
    day = end_ny.date()
    close = pd.Timestamp(datetime.combine(day, time(16, 0))).tz_localize(NY)
    return day if end_ny >= close else (end_ny - pd.Timedelta(days=1)).date()


def combined_bars(rolls: list[r.Roll]) -> tuple[pd.DataFrame, pd.Timestamp]:
    cutoff = pd.Timestamp(FORWARD_START, tz="UTC") - pd.Timedelta(days=HISTORY_DAYS)
    hist = pd.read_csv(HISTORY_CSV)
    hist = hist[pd.to_datetime(hist.timestamp, utc=True) >= cutoff]
    frames = [hist] + [pd.read_csv(p) for p in _chunks()]
    df = pd.concat(frames, ignore_index=True).drop_duplicates("timestamp", keep="last").sort_values("timestamp")
    data_end = pd.Timestamp(df.timestamp.iloc[-1]) + pd.Timedelta(minutes=1)
    adjusted, _ = r.adjust_frame(df.reset_index(drop=True), rolls)
    return adjusted, data_end


def evaluate(rolls: list[r.Roll]) -> dict:
    bars, data_end = combined_bars(rolls)
    m = sessions_from_frame(bars)
    last_day = last_complete_session(data_end)
    keep = np.flatnonzero(m["days"].date <= last_day)
    m = {k: v[keep] for k, v in m.items()}
    trades = noise_area(m)
    rows = pd.DataFrame(trades.rows)
    fwd_days = m["days"].date >= FORWARD_START
    daily_base = daily_series(trades, len(m["days"]), COST_BASE)[fwd_days]
    daily_stress = daily_series(trades, len(m["days"]), COST_STRESS)[fwd_days]
    if len(rows):
        rows = rows[rows.date.dt.date >= FORWARD_START].reset_index(drop=True)
        rows["net_base"] = rows.gross - COST_BASE
        rows["net_stress"] = rows.gross - COST_STRESS
    days = m["days"][fwd_days]
    daily = pd.DataFrame({"date": days.date, "net_base": daily_base, "net_stress": daily_stress})
    daily["cum_base"] = daily.net_base.cumsum()
    FORWARD.mkdir(parents=True, exist_ok=True)
    rows.to_csv(FORWARD / "trades.csv", index=False)
    daily.to_csv(FORWARD / "daily.csv", index=False)
    return dict(trades=rows, daily=daily, data_end=data_end, last_day=last_day)


def summary(result: dict) -> str:
    rows, daily = result["trades"], result["daily"]
    lines = [f"Forward test noise area desde {FORWARD_START} | datos hasta {result['data_end']:%Y-%m-%d %H:%M} UTC "
             f"| última sesión completa {result['last_day']}"]
    if daily.empty:
        return "\n".join(lines + ["Todavía no hay sesiones completas en el periodo."])
    n = len(rows)
    equity = np.r_[0.0, daily.cum_base.values]
    dd = float((equity - np.maximum.accumulate(equity)).min())
    lines.append(f"Sesiones: {len(daily)}  Trades: {n}")
    if n:
        se = rows.net_base.std(ddof=1) / math.sqrt(n) if n > 1 else float("nan")
        lines.append(f"Neto por trade (0.75 pts): {rows.net_base.mean():+.2f} pts ± {se:.2f}   "
                     f"(backtest 2020-2026: {BACKTEST_NET_PER_TRADE_2020_2026:+.2f})")
        lines.append(f"Acumulado: {daily.net_base.sum():+.1f} pts = USD {daily.net_base.sum() * MNQ_USD_PER_POINT:+,.0f} "
                     f"por MNQ | con 2 pts de costo: {daily.net_stress.sum():+.1f} pts")
        lines.append(f"Aciertos: {(rows.net_base > 0).mean() * 100:.0f} %   Peor caída: {dd:.1f} pts")
        if len(daily) > 1:
            lines.append(f"Sharpe anualizado hasta ahora: {sharpe(daily.net_base.values):+.2f} "
                         f"(con pocos días no significa nada)")
    if dd <= -STOP_DRAWDOWN_POINTS:
        lines.append(f"ALTO: la caída supera {STOP_DRAWDOWN_POINTS:.0f} pts, el límite preregistrado. Detener el test.")
    last = rows[rows.date.dt.date == result["last_day"]] if n else rows
    if len(last):
        lines.append(f"Trades del {result['last_day']}:")
        for t in last.itertuples():
            side = "compra" if t.side == 1 else "venta"
            lines.append(f"  {side} {t.entry:.2f} -> {t.exit:.2f} ({t.reason}) bruto {t.gross:+.2f} neto {t.net_base:+.2f}")
    elif n:
        lines.append(f"Sin trades el {result['last_day']}.")
    return "\n".join(lines)
