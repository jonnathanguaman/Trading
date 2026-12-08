"""Follow an alerted setup bar by bar as a hypothetical trade (spec §40, §43, §55, §56).

The setup becomes a trade only when price trades at the entry after the alert. The
whole position exits at the configured target, at the stop, or at market when the
holding period runs out. Realized R is measured from the actual exit price, so a win
at TP1 counts as the reward of TP1 (not the setup's headline RR).
"""

from app.core.config import BacktestConfig
from app.strategy.entities import Candle, Direction, Outcome, Setup

_WIN_BY_TARGET = {1: Outcome.WIN_TP1, 2: Outcome.WIN_TP2, 3: Outcome.WIN_TP3}


def update_outcome(
    setup: Setup,
    candle: Candle,
    config: BacktestConfig | None = None,
    point_value: float = 20.0,
    tick_size: float = 0.25,
) -> Outcome:
    """Advance the trade with one 1m candle that closed after the setup was alerted."""
    if setup.outcome != Outcome.OPEN:
        return setup.outcome
    if setup.track_after is not None and candle.timestamp <= setup.track_after:
        return setup.outcome
    config = config or BacktestConfig()
    short = setup.direction == Direction.SHORT
    target_index = min(config.exit_target, len(setup.targets)) - 1
    target = setup.targets[target_index]

    if setup.filled_at is None:
        setup.bars_waiting += 1
        touched_entry = candle.high >= setup.entry if short else candle.low <= setup.entry
        if touched_entry:
            setup.filled_at = candle.timestamp
            setup.mae = max(setup.mae, (candle.high - setup.entry) if short else (setup.entry - candle.low))
            # Within the fill bar only the stop can be trusted: reaching the stop means
            # price went through the entry first, while a target touch may have come
            # before the fill.
            stop_hit = candle.high >= setup.stop if short else candle.low <= setup.stop
            if stop_hit:
                _close(setup, candle, Outcome.LOSS, _market_exit(setup.stop, short, config, tick_size), config, point_value, tick_size)
            return setup.outcome
        ran_away = candle.low <= setup.targets[0] if short else candle.high >= setup.targets[0]
        if ran_away or setup.bars_waiting >= config.entry_expiry_bars:
            setup.outcome = Outcome.NO_TRIGGER
            setup.exit_at = candle.timestamp
        return setup.outcome

    setup.bars_held += 1
    setup.mfe = max(setup.mfe, (setup.entry - candle.low) if short else (candle.high - setup.entry))
    setup.mae = max(setup.mae, (candle.high - setup.entry) if short else (setup.entry - candle.low))
    stop_hit = candle.high >= setup.stop if short else candle.low <= setup.stop
    target_hit = candle.low <= target if short else candle.high >= target
    if stop_hit and target_hit:
        setup.ambiguous = True
        if config.ambiguous_bar_policy == "target_first":
            stop_hit = False
        else:
            target_hit = False
    if target_hit:
        _close(setup, candle, _WIN_BY_TARGET[target_index + 1], target, config, point_value, tick_size)
    elif stop_hit:
        _close(setup, candle, Outcome.LOSS, _market_exit(setup.stop, short, config, tick_size), config, point_value, tick_size)
    elif setup.bars_held >= config.max_hold_bars:
        _close(setup, candle, Outcome.EXPIRED, _market_exit(candle.close, short, config, tick_size), config, point_value, tick_size)
    return setup.outcome


def risk_points(setup: Setup) -> float:
    return abs(setup.entry - setup.stop)


def _market_exit(price: float, short: bool, config: BacktestConfig, tick_size: float) -> float:
    slippage = config.slippage_ticks * tick_size
    return price + slippage if short else price - slippage


def _close(setup: Setup, candle: Candle, outcome: Outcome, exit_price: float, config: BacktestConfig, point_value: float, tick_size: float) -> None:
    risk = risk_points(setup)
    move = (setup.entry - exit_price) if setup.direction == Direction.SHORT else (exit_price - setup.entry)
    setup.outcome = outcome
    setup.exit_at = candle.timestamp
    setup.exit_price = exit_price
    setup.realized_r = move / risk if risk > 0 else 0.0
    commission_r = config.commission_per_contract_usd / (risk * point_value) if risk > 0 and point_value > 0 else 0.0
    # A market entry at the confirmation close pays slippage on the way in too.
    entry_slippage_r = config.slippage_ticks * tick_size / risk if setup.entry_type == "market" and risk > 0 else 0.0
    setup.net_r = setup.realized_r - commission_r - entry_slippage_r
