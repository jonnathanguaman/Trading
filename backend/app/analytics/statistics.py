"""Backtest statistics (spec §60, §61), all in R measured from actual exits.

A setup is "triggered" once price traded at its entry. Win rate, expectancy and
profit factor are computed over closed triggered trades. Expectancy and profit
factor use net R (after commission and slippage); gross figures are reported too.
"""

from collections import defaultdict
from statistics import mean, median

from app.core.time import to_ny
from app.strategy.entities import Outcome, Setup

_WINS = {Outcome.WIN_TP1, Outcome.WIN_TP2, Outcome.WIN_TP3}
_CLOSED_TRADE = _WINS | {Outcome.LOSS, Outcome.EXPIRED}


def summary(setups: list[Setup]) -> dict:
    triggered = [s for s in setups if s.filled_at is not None]
    trades = sorted((s for s in triggered if s.outcome in _CLOSED_TRADE), key=lambda s: (s.exit_at, s.filled_at))
    wins = [s for s in trades if s.outcome in _WINS]
    losses = [s for s in trades if s.outcome == Outcome.LOSS]
    expired = [s for s in trades if s.outcome == Outcome.EXPIRED]
    net = [s.net_r for s in trades]
    gross = [s.realized_r for s in trades]
    planned_rr = [abs(s.exit_price - s.entry) / abs(s.entry - s.stop) for s in wins if s.entry != s.stop]
    positive = sum(r for r in net if r > 0)
    negative = -sum(r for r in net if r < 0)
    hold_minutes = [(s.exit_at - s.filled_at).total_seconds() / 60 for s in trades]
    return {
        "total_setups": len(setups),
        "triggered_setups": len(triggered),
        "no_trigger": sum(1 for s in setups if s.outcome == Outcome.NO_TRIGGER),
        "open_setups": sum(1 for s in setups if s.outcome == Outcome.OPEN),
        "closed_setups": len(trades),
        "wins": len(wins),
        "losses": len(losses),
        "expired": len(expired),
        "ambiguous_bars": sum(1 for s in trades if s.ambiguous),
        "win_rate": len(wins) / len(trades) if trades else 0.0,
        "avg_rr": mean(planned_rr) if planned_rr else 0.0,
        "median_rr": median(planned_rr) if planned_rr else 0.0,
        "expectancy_r": mean(net) if net else 0.0,
        "expectancy_r_gross": mean(gross) if gross else 0.0,
        "total_r": sum(net),
        "profit_factor_r": positive / negative if negative else None,
        "avg_mfe": mean(s.mfe for s in trades) if trades else 0.0,
        "avg_mae": mean(s.mae for s in trades) if trades else 0.0,
        "avg_risk_points": mean(abs(s.entry - s.stop) for s in trades) if trades else 0.0,
        "max_consecutive_wins": _longest_run(trades, lambda s: s.outcome in _WINS),
        "max_consecutive_losses": _longest_run(trades, lambda s: s.outcome == Outcome.LOSS),
        "max_drawdown_r": _max_drawdown(net),
        "average_hold_minutes": mean(hold_minutes) if hold_minutes else 0.0,
        "setup_frequency_per_day": _per_weekday(setups),
    }


def by_dimension(setups: list[Setup], attr: str) -> dict[str, dict]:
    buckets = defaultdict(list)
    for setup in setups:
        value = getattr(setup, attr)
        buckets[str(value.value if hasattr(value, "value") else value)].append(setup)
    return {bucket: summary(values) for bucket, values in buckets.items()}


def by_score_bucket(setups: list[Setup]) -> dict[str, dict]:
    buckets = defaultdict(list)
    for setup in setups:
        if setup.score >= 90:
            key = "90+"
        else:
            low = (setup.score // 5) * 5
            key = f"{low}-{low + 4}"
        buckets[key].append(setup)
    return {bucket: summary(values) for bucket, values in buckets.items()}


def _longest_run(trades: list[Setup], predicate) -> int:
    best = current = 0
    for trade in trades:
        current = current + 1 if predicate(trade) else 0
        best = max(best, current)
    return best


def _max_drawdown(r_values: list[float]) -> float:
    """Largest peak-to-trough drop of cumulative R, in trade exit order."""
    equity = peak = drawdown = 0.0
    for r in r_values:
        equity += r
        peak = max(peak, equity)
        drawdown = max(drawdown, peak - equity)
    return drawdown


def _per_weekday(setups: list[Setup]) -> float:
    if not setups:
        return 0.0
    days = sorted(to_ny(s.created_at).date() for s in setups)
    first, last = days[0], days[-1]
    weekdays = sum(1 for offset in range((last - first).days + 1) if (first.toordinal() + offset) % 7 not in (6, 0))
    return len(setups) / max(weekdays, 1)

