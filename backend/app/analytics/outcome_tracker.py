from app.strategy.entities import Candle, Direction, Outcome, Setup


def update_outcome(setup: Setup, candle: Candle, ambiguous_policy: str = "conservative") -> Outcome:
    if setup.outcome != Outcome.OPEN:
        return setup.outcome
    if setup.direction == Direction.SHORT:
        setup.mfe = max(setup.mfe, setup.entry - candle.low)
        setup.mae = max(setup.mae, candle.high - setup.entry)
        stop_hit = candle.high >= setup.stop
        tp_hits = [candle.low <= target for target in setup.targets]
    else:
        setup.mfe = max(setup.mfe, candle.high - setup.entry)
        setup.mae = max(setup.mae, setup.entry - candle.low)
        stop_hit = candle.low <= setup.stop
        tp_hits = [candle.high >= target for target in setup.targets]
    if stop_hit and any(tp_hits) and ambiguous_policy == "conservative":
        setup.outcome = Outcome.LOSS
    elif len(tp_hits) >= 3 and tp_hits[2]:
        setup.outcome = Outcome.WIN_TP3
    elif len(tp_hits) >= 2 and tp_hits[1]:
        setup.outcome = Outcome.WIN_TP2
    elif len(tp_hits) >= 1 and tp_hits[0]:
        setup.outcome = Outcome.WIN_TP1
    elif stop_hit:
        setup.outcome = Outcome.LOSS
    return setup.outcome
