from decimal import Decimal

from app.core.config import FVGConfig, IFVGConfig
from app.strategy.entities import Candle, Direction, FVG, IFVG, IFVGStatus, ZoneStatus


def detect_fvg(
    candles: list[Candle],
    index: int,
    atr: float | None,
    tick_size: Decimal,
    config: FVGConfig,
    has_displacement: bool,
) -> FVG | None:
    if index < 2:
        return None
    if config.require_displacement and not has_displacement:
        return None
    a = candles[index - 2]
    c = candles[index]
    direction = None
    lower = upper = 0.0
    if c.low > a.high:
        direction = Direction.BULLISH
        lower, upper = a.high, c.low
    elif c.high < a.low:
        direction = Direction.BEARISH
        lower, upper = c.high, a.low
    if direction is None:
        return None
    size = upper - lower
    size_ticks = size / float(tick_size)
    size_atr = size / atr if atr else 0
    if size_ticks < config.min_gap_ticks:
        return None
    if atr and not (config.min_gap_atr_fraction <= size_atr <= config.max_gap_atr_fraction):
        return None
    return FVG(
        symbol=c.symbol,
        timeframe=c.timeframe,
        direction=direction,
        lower_price=lower,
        upper_price=upper,
        midpoint=(lower + upper) / 2,
        created_at=c.timestamp,
        origin_bar_index=index,
        size_ticks=size_ticks,
        size_atr=size_atr,
    )


def update_fvg(fvg: FVG, candle: Candle, index: int, config: IFVGConfig) -> IFVG | None:
    if index <= fvg.origin_bar_index or fvg.status in {ZoneStatus.INVALIDATED, ZoneStatus.EXPIRED}:
        return None
    overlap = min(candle.high, fvg.upper_price) - max(candle.low, fvg.lower_price)
    if overlap > 0:
        fvg.mitigation_pct = min(max(overlap / (fvg.upper_price - fvg.lower_price), fvg.mitigation_pct), 1.0)
        fvg.status = ZoneStatus.MITIGATED if fvg.mitigation_pct >= 1 else ZoneStatus.PARTIALLY_MITIGATED
    invalidated = False
    if fvg.direction == Direction.BULLISH:
        invalidated = candle.low < fvg.lower_price if config.invalidation_mode == "wick" else candle.close < fvg.lower_price
    if fvg.direction == Direction.BEARISH:
        invalidated = candle.high > fvg.upper_price if config.invalidation_mode == "wick" else candle.close > fvg.upper_price
    if not invalidated:
        return None
    fvg.status = ZoneStatus.INVALIDATED
    fvg.invalidated_at = candle.timestamp
    return IFVG(
        source_fvg_id=fvg.id,
        symbol=fvg.symbol,
        timeframe=fvg.timeframe,
        direction=Direction.BEARISH if fvg.direction == Direction.BULLISH else Direction.BULLISH,
        lower_price=fvg.lower_price,
        upper_price=fvg.upper_price,
        midpoint=fvg.midpoint,
        created_at=fvg.created_at,
        invalidated_at=candle.timestamp,
        origin_bar_index=index,
    )


def update_ifvg(ifvg: IFVG, candle: Candle, index: int, config: IFVGConfig) -> bool:
    if ifvg.status in {IFVGStatus.FAILED, IFVGStatus.EXPIRED}:
        return False
    bars_since = index - ifvg.origin_bar_index
    if bars_since < config.min_bars_before_retest:
        return False
    if bars_since > config.max_bars_to_retest:
        ifvg.status = IFVGStatus.EXPIRED
        return False
    if ifvg.retest_count >= config.max_retests:
        return False
    retested = candle.high >= ifvg.lower_price if ifvg.direction == Direction.BEARISH else candle.low <= ifvg.upper_price
    if retested:
        ifvg.retest_count += 1
        ifvg.first_retest_at = ifvg.first_retest_at or candle.timestamp
        ifvg.status = IFVGStatus.RETESTED
        return True
    return False
