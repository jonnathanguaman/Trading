from collections import defaultdict
from statistics import mean, median

from app.strategy.entities import Outcome, Setup


def summary(setups: list[Setup]) -> dict:
    closed = [s for s in setups if s.outcome != Outcome.OPEN]
    wins = [s for s in closed if s.outcome.name.startswith("WIN")]
    losses = [s for s in closed if s.outcome == Outcome.LOSS]
    rr_values = [s.rr for s in setups]
    win_rate = len(wins) / len(closed) if closed else 0.0
    gross_win = sum(s.rr for s in wins)
    gross_loss = len(losses)
    return {
        "total_setups": len(setups),
        "closed_setups": len(closed),
        "win_rate": win_rate,
        "avg_rr": mean(rr_values) if rr_values else 0,
        "median_rr": median(rr_values) if rr_values else 0,
        "expectancy_r": (gross_win - gross_loss) / len(closed) if closed else 0,
        "profit_factor_r": gross_win / gross_loss if gross_loss else None,
        "avg_mfe": mean([s.mfe for s in setups]) if setups else 0,
        "avg_mae": mean([s.mae for s in setups]) if setups else 0,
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
