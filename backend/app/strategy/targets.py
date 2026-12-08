from decimal import Decimal

from app.core.config import RiskConfig
from app.strategy.entities import Direction, IFVG, SwingPoint
from app.strategy.swings import last_swings


def protective_stop(
    direction: Direction,
    ifvg: IFVG,
    entry: float,
    swings: list[SwingPoint],
    tick_size: Decimal,
    config: RiskConfig,
    rejection_extreme: float | None = None,
    atr: float | None = None,
) -> float:
    """Stop per spec §41 (SHORT shown; LONG mirrors it):

    - last_swings: max(last 3 setup-timeframe swing highs, IFVG top) + buffer
    - swing:  max(rejection extreme, IFVG top) + buffer; the rejection extreme is the
      sweep candle's high, or the retest high for `retest`
    - retest: same formula, with the high from the retest to the confirmation
    - zone:   IFVG top + buffer
    - atr:    entry + stop_atr_multiple * ATR (zone when ATR is not available yet)
    The distance to the entry is then widened to at least min_stop_ticks.
    """
    short = direction == Direction.SHORT
    tick = float(tick_size)
    buffer = tick * config.stop_buffer_ticks
    edge = ifvg.upper_price if short else ifvg.lower_price
    pick = max if short else min
    mode = config.stop_mode
    if mode == "last_swings":
        structure = [s.price for s in last_swings(swings, "HIGH" if short else "LOW", 3)]
        level = pick([edge] + structure)
    elif mode in ("swing", "retest"):
        level = pick(edge, rejection_extreme) if rejection_extreme is not None else edge
    elif mode == "atr" and atr:
        level = entry + (config.stop_atr_multiple * atr if short else -config.stop_atr_multiple * atr)
        buffer = 0.0
    else:
        level = edge
    stop = level + buffer if short else level - buffer
    minimum = tick * config.min_stop_ticks
    if abs(stop - entry) < minimum:
        stop = entry + minimum if short else entry - minimum
    return stop


def targets_for(direction: Direction, entry: float, stop: float) -> tuple[list[float], float]:
    risk = abs(entry - stop)
    sign = -1 if direction == Direction.SHORT else 1
    targets = [entry + sign * risk * multiple for multiple in (1, 2, 3)]
    rr = (abs(targets[1] - entry) / risk) if risk > 0 else 0
    return targets, rr


def build_risk_plan(
    direction: Direction,
    ifvg: IFVG,
    swings: list[SwingPoint],
    tick_size: Decimal,
    config: RiskConfig,
    rejection_extreme: float | None = None,
    atr: float | None = None,
) -> tuple[float, float, list[float], float]:
    entry = ifvg.midpoint
    stop = protective_stop(direction, ifvg, entry, swings, tick_size, config, rejection_extreme, atr)
    targets, rr = targets_for(direction, entry, stop)
    return entry, stop, targets, rr
