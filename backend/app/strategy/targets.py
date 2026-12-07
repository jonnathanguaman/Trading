from decimal import Decimal

from app.core.config import RiskConfig
from app.strategy.entities import Direction, IFVG, SwingPoint
from app.strategy.swings import last_swings


def build_risk_plan(
    direction: Direction,
    ifvg: IFVG,
    swings: list[SwingPoint],
    tick_size: Decimal,
    config: RiskConfig,
) -> tuple[float, float, list[float], float]:
    entry = ifvg.midpoint
    buffer = float(tick_size * config.stop_buffer_ticks)
    if direction == Direction.SHORT:
        swing_highs = [s.price for s in last_swings(swings, "HIGH", 3)]
        stop = max([ifvg.upper_price] + swing_highs) + buffer
        risk = stop - entry
        targets = [entry - risk * multiple for multiple in (1, 2, 3)]
    else:
        swing_lows = [s.price for s in last_swings(swings, "LOW", 3)]
        stop = min([ifvg.lower_price] + swing_lows) - buffer
        risk = entry - stop
        targets = [entry + risk * multiple for multiple in (1, 2, 3)]
    rr = (abs(targets[1] - entry) / risk) if risk > 0 else 0
    return entry, stop, targets, rr
