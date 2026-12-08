from app.strategy.entities import Direction, Displacement, MarketStructureShift, SwingPoint
from app.strategy.swings import last_swings


def calculate_htf_bias(
    swings: list[SwingPoint],
    structures: list[MarketStructureShift],
    displacements: list[Displacement],
) -> tuple[str, int]:
    score = 0
    if structures:
        score += 2 if structures[-1].direction == Direction.BULLISH else -2
    highs = last_swings(swings, "HIGH", 3)
    lows = last_swings(swings, "LOW", 3)
    if len(highs) >= 2 and len(lows) >= 2:
        if highs[-1].price > highs[-2].price and lows[-1].price > lows[-2].price:
            score += 1
        if highs[-1].price < highs[-2].price and lows[-1].price < lows[-2].price:
            score -= 1
    recent = displacements[-3:]
    if recent:
        score += 1 if recent[-1].direction == Direction.BULLISH else -1
    if score >= 2:
        return "BULLISH", score
    if score <= -2:
        return "BEARISH", score
    return "NEUTRAL", score
