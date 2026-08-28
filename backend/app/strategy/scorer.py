from app.core.config import StrategyConfig
from app.core.time import in_ny_window
from app.strategy.entities import Direction, IFVG, LiquiditySweep, MarketStructureShift, ScoreReason


def score_setup(
    direction: Direction,
    ifvg: IFVG,
    sweep: LiquiditySweep | None,
    mss: MarketStructureShift | None,
    has_displacement: bool,
    htf_bias: str,
    rr: float,
    config: StrategyConfig,
) -> tuple[int, list[ScoreReason]]:
    reasons: list[ScoreReason] = []

    def add(kind: str, points: int, detail: str) -> None:
        if points > 0:
            reasons.append(ScoreReason(kind, points, detail))

    if sweep:
        add("LIQUIDITY_SWEEP", config.scoring.liquidity_sweep, "Valid liquidity sweep before IFVG")
    if has_displacement:
        add("DISPLACEMENT", config.scoring.displacement, "Impulse meets ATR/body/close-location criteria")
    if mss:
        add("MSS", config.scoring.mss, f"{mss.direction.value} swing level broken on close")
    add("IFVG_QUALITY", config.scoring.ifvg_quality if ifvg.retest_count == 1 else config.scoring.ifvg_quality // 2, "Fresh IFVG first retest" if ifvg.retest_count == 1 else "IFVG retest")
    aligned = (direction == Direction.LONG and htf_bias == "BULLISH") or (direction == Direction.SHORT and htf_bias == "BEARISH")
    neutral = htf_bias == "NEUTRAL"
    if aligned:
        add("HTF_ALIGNMENT", config.scoring.htf_alignment, f"15m bias {htf_bias}")
    elif neutral:
        add("HTF_ALIGNMENT", config.scoring.htf_alignment // 2, "15m bias neutral")
    primary = config.sessions.primary_alert_window
    secondary = config.sessions.secondary_alert_window
    if in_ny_window(ifvg.first_retest_at or ifvg.invalidated_at, primary.start, primary.end):
        add("SESSION_QUALITY", config.scoring.session_quality, "Retest inside primary NY alert window")
    elif in_ny_window(ifvg.first_retest_at or ifvg.invalidated_at, secondary.start, secondary.end):
        add("SESSION_QUALITY", config.scoring.session_quality // 2, "Retest inside secondary NY alert window")
    if rr >= config.risk.minimum_rr:
        add("RISK_REWARD", config.scoring.risk_reward, f"RR {rr:.2f} >= minimum {config.risk.minimum_rr:.2f}")
    return min(sum(reason.score for reason in reasons), 100), reasons
