from bisect import bisect_left, bisect_right, insort
from decimal import Decimal
from itertools import count

from app.core.config import SweepConfig
from app.strategy.entities import Candle, Direction, LiquidityLevel, LiquiditySweep, LiquidityType

UPPER_TYPES = {
    LiquidityType.PREVIOUS_DAY_HIGH,
    LiquidityType.PREMARKET_HIGH,
    LiquidityType.SESSION_HIGH,
    LiquidityType.SWING_HIGH,
    LiquidityType.EQUAL_HIGHS,
}


def _check_sweep(level: LiquidityLevel, candle: Candle, tick_size: Decimal, min_penetration: float, config: SweepConfig) -> LiquiditySweep | None:
    """Sweep rule for one level; marks the level inactive when it is swept."""
    if level.type in UPPER_TYPES:
        penetrated = candle.high > level.price + min_penetration
        rejected = candle.close < level.price if config.require_close_back_inside else True
        if penetrated and rejected:
            level.active = False
            level.swept_at = candle.timestamp
            return LiquiditySweep(level.id, Direction.BEARISH, candle.high, candle.timestamp, candle.timestamp, (candle.high - level.price) / float(tick_size))
    else:
        penetrated = candle.low < level.price - min_penetration
        rejected = candle.close > level.price if config.require_close_back_inside else True
        if penetrated and rejected:
            level.active = False
            level.swept_at = candle.timestamp
            return LiquiditySweep(level.id, Direction.BULLISH, candle.low, candle.timestamp, candle.timestamp, (level.price - candle.low) / float(tick_size))
    return None


def detect_sweeps(
    candle: Candle,
    levels: list[LiquidityLevel],
    tick_size: Decimal,
    config: SweepConfig,
) -> list[LiquiditySweep]:
    output = []
    min_penetration = float(tick_size * config.min_penetration_ticks)
    for level in levels:
        if not level.active or level.symbol != candle.symbol:
            continue
        sweep = _check_sweep(level, candle, tick_size, min_penetration, config)
        if sweep:
            output.append(sweep)
    return output


class ActiveLiquidityIndex:
    """Active levels sorted by price, giving the same sweeps as detect_sweeps over the
    levels in insertion order.

    A level can only be swept by a candle whose range reaches past it (and, with
    require_close_back_inside, whose close is back on the other side), so each candle
    only checks the levels inside that price band instead of every unswept level ever
    created.
    """

    def __init__(self) -> None:
        self._seq = count()
        self._upper: list[tuple[float, int]] = []
        self._lower: list[tuple[float, int]] = []
        self._levels: dict[int, LiquidityLevel] = {}

    def __len__(self) -> int:
        return len(self._levels)

    def add(self, level: LiquidityLevel) -> None:
        seq = next(self._seq)
        self._levels[seq] = level
        insort(self._upper if level.type in UPPER_TYPES else self._lower, (level.price, seq))

    def sweep(self, candle: Candle, tick_size: Decimal, config: SweepConfig) -> list[tuple[LiquiditySweep, LiquidityLevel]]:
        """Sweeps caused by this candle, each with the level it took, in creation order."""
        min_penetration = float(tick_size * config.min_penetration_ticks)
        if min_penetration < 0:
            # The price bands below assume penetration >= 0; fall back to a full scan.
            levels = [self._levels[seq] for seq in sorted(self._levels)]
            by_id = {level.id: level for level in levels}
            output = [(s, by_id[s.liquidity_level_id]) for s in detect_sweeps(candle, levels, tick_size, config)]
            self._drop_inactive()
            return output
        inf = float("inf")
        # Upper levels need high > price (+ penetration) and, if required, close < price.
        upper_hi = bisect_left(self._upper, (candle.high, -1))
        upper_lo = bisect_right(self._upper, (candle.close, inf)) if config.require_close_back_inside else 0
        # Lower levels need low < price (- penetration) and, if required, close > price.
        lower_lo = bisect_right(self._lower, (candle.low, inf))
        lower_hi = bisect_left(self._lower, (candle.close, -1)) if config.require_close_back_inside else len(self._lower)
        candidates = self._upper[upper_lo:upper_hi] + self._lower[lower_lo:lower_hi]
        if not candidates:
            return []
        candidates.sort(key=lambda item: item[1])  # creation order, as in detect_sweeps
        output = []
        for price, seq in candidates:
            level = self._levels[seq]
            if not level.active or level.symbol != candle.symbol:
                continue
            sweep = _check_sweep(level, candle, tick_size, min_penetration, config)
            if sweep:
                output.append((sweep, level))
                del self._levels[seq]
                side = self._upper if level.type in UPPER_TYPES else self._lower
                del side[bisect_left(side, (price, seq))]
        return output

    def _drop_inactive(self) -> None:
        self._levels = {seq: level for seq, level in self._levels.items() if level.active}
        self._upper = [item for item in self._upper if item[1] in self._levels]
        self._lower = [item for item in self._lower if item[1] in self._levels]
