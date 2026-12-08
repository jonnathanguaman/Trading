"""Run one strategy variant over a 1m CSV and export every setup with its result for exits TP1, TP2 and TP3.

    python scripts/research/export_variants.py <csv> <variant> <out.csv>

Each setup is tracked three times, once per exit target, so one engine pass gives all three exits.
All variants use the spec liquidity (final PMH/PML, 18:00 Globex day, Asia and London sessions) and the
time-ordered sequence from config/strategy.default.yaml; they differ in the fields below.
"""
import copy
import csv
import sys

import _path  # noqa: F401

from app.analytics.outcome_tracker import update_outcome
from app.core.config import SessionWindowConfig, load_strategy_config
from app.core.time import to_ny
from app.market_data.csv_provider import CSVProvider
from app.strategy.setup_engine import SetupEngine

KEY = ["PREVIOUS_DAY_HIGH", "PREVIOUS_DAY_LOW", "PREMARKET_HIGH", "PREMARKET_LOW", "SESSION_HIGH", "SESSION_LOW"]
ALL = dict(sweep_types=None, swing_timeframes=["1m", "5m", "15m"])
NO_CONFIRM = dict(require_ltf_confirmation=False)
CONFIRM_MID = dict(require_ltf_confirmation=True, mode="midpoint")
CONFIRM_MARKET = dict(require_ltf_confirmation=True, mode="confirmation")

# name: (liquidity, entry, risk)
VARIANTS = {
    # Liquidity selection, no 1m confirmation, last_swings stop.
    "V0_all": (ALL, NO_CONFIRM, dict(stop_mode="last_swings")),
    "V1_key": (dict(sweep_types=KEY, swing_timeframes=[]), NO_CONFIRM, dict(stop_mode="last_swings")),
    "V2_key_s15": (dict(sweep_types=KEY + ["SWING_HIGH", "SWING_LOW"], swing_timeframes=["15m"]), NO_CONFIRM,
                   dict(stop_mode="last_swings")),
    "V3_key_s5_15": (dict(sweep_types=KEY + ["SWING_HIGH", "SWING_LOW"], swing_timeframes=["5m", "15m"]), NO_CONFIRM,
                     dict(stop_mode="last_swings")),
    "V4_key_equal": (dict(sweep_types=KEY + ["EQUAL_HIGHS", "EQUAL_LOWS"], swing_timeframes=[]), NO_CONFIRM,
                     dict(stop_mode="last_swings")),
    # 1m confirmation after the retest.
    "C1_confirm_close": (ALL, CONFIRM_MARKET, dict(stop_mode="last_swings")),
    "C2_confirm_mid": (ALL, CONFIRM_MID, dict(stop_mode="last_swings")),  # current YAML default
    # Stop modes (spec section 41) with confirmation + midpoint limit entry.
    "S1_swing": (ALL, CONFIRM_MID, dict(stop_mode="swing")),
    "S2_retest": (ALL, CONFIRM_MID, dict(stop_mode="retest")),
    "S3_zone": (ALL, CONFIRM_MID, dict(stop_mode="zone")),
    "S4_atr": (ALL, CONFIRM_MID, dict(stop_mode="atr", stop_atr_multiple=1.5)),
    "S5_retest_min15": (ALL, CONFIRM_MID, dict(stop_mode="retest", min_stop_ticks=60)),
    # Stop modes with confirmation + market entry at the confirmation close.
    "M1_swing": (ALL, CONFIRM_MARKET, dict(stop_mode="swing")),
    "M2_retest": (ALL, CONFIRM_MARKET, dict(stop_mode="retest")),
    "M4_atr": (ALL, CONFIRM_MARKET, dict(stop_mode="atr", stop_atr_multiple=1.5)),
    "M5_retest_min15": (ALL, CONFIRM_MARKET, dict(stop_mode="retest", min_stop_ticks=60)),
}


def build_config(variant: str):
    liquidity_update, entry_update, risk_update = VARIANTS[variant]
    cfg = load_strategy_config()
    liquidity = cfg.liquidity.model_copy(update=dict(premarket_mode="final", **liquidity_update))
    sessions = cfg.sessions.model_copy(update=dict(
        trading_day_start="18:00",
        liquidity_sessions=[SessionWindowConfig(start="18:00", end="23:59"),
                            SessionWindowConfig(start="02:00", end="04:59")],
    ))
    entry = cfg.entry.model_copy(update=entry_update)
    risk = cfg.risk.model_copy(update=risk_update)
    return cfg.model_copy(update=dict(liquidity=liquidity, sessions=sessions, entry=entry, risk=risk))


def main(path: str, variant: str, out: str, symbol: str = "NQ") -> None:
    cfg = build_config(variant)
    assert cfg.sequence.enabled
    execs = {k: cfg.backtest.model_copy(update={"exit_target": k}) for k in (1, 2, 3)}
    spec = cfg.symbol(symbol)
    point_value, tick_size = float(spec.point_value), float(spec.tick_size)
    engine = SetupEngine(cfg, keep_events=False)
    seen, tracked, open_ = 0, [], []
    for candle in CSVProvider(path).iter_candles():
        engine.process_1m(candle)
        setups = engine.states[symbol].setups
        for s in setups[seen:]:
            copies = {k: copy.copy(s) for k in (1, 2, 3)}
            tracked.append((s, copies))
            open_.extend(copies.items())
        seen = len(setups)
        if open_:
            for k, c in open_:
                update_outcome(c, candle, execs[k], point_value, tick_size)
            open_ = [(k, c) for k, c in open_ if c.outcome.value == "OPEN"]
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["created_at", "ny_time", "year", "direction", "score", "htf_bias", "liquidity_type",
                    "risk_points", "filled"] + [f"{m}_tp{k}" for k in (1, 2, 3) for m in ("outcome", "net_r")])
        for s, copies in tracked:
            ny = to_ny(s.created_at)
            row = [s.created_at.isoformat(), ny.strftime("%H:%M"), ny.year, s.direction.value, s.score, s.htf_bias,
                   getattr(s.liquidity_type, "value", s.liquidity_type) or "", abs(s.entry - s.stop),
                   copies[1].filled_at is not None]
            for k in (1, 2, 3):
                row += [copies[k].outcome.value, "" if copies[k].net_r is None else copies[k].net_r]
            w.writerow(row)
    print(variant, "exported", len(tracked))


if __name__ == "__main__":
    main(*sys.argv[1:4])
