from decimal import Decimal

from app.core.config import RiskConfig
from app.strategy.entities import Direction, IFVG, SwingPoint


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
        swing_highs = [s.price for s in swings if s.kind == "HIGH"]
        stop = max([ifvg.upper_price] + swing_highs[-3:]) + buffer
        risk = stop - entry
        targets = [entry - risk * multiple for multiple in (1, 2, 3)]
    else:
        swing_lows = [s.price for s in swings if s.kind == "LOW"]
        stop = min([ifvg.lower_price] + swing_lows[-3:]) - buffer
        risk = entry - stop
        targets = [entry + risk * multiple for multiple in (1, 2, 3)]
    rr = (abs(targets[1] - entry) / risk) if risk > 0 else 0
    return entry, stop, targets, rr
