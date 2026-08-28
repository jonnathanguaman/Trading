from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from app import __version__
from app.candles.aggregator import CandleAggregator
from app.candles.validator import validate_candle
from app.core.config import StrategyConfig
from app.strategy.atr import atr_series
from app.strategy.displacement import detect_displacement
from app.strategy.entities import (
    Candle,
    Direction,
    Displacement,
    FVG,
    IFVG,
    LiquidityLevel,
    LiquiditySweep,
    MarketStructureShift,
    Setup,
    SetupState,
    StrategyEvent,
    SwingPoint,
)
from app.strategy.fvg import detect_fvg, update_fvg, update_ifvg
from app.strategy.htf_bias import calculate_htf_bias
from app.strategy.liquidity import equal_levels, premarket_levels, previous_day_levels
from app.strategy.scorer import score_setup
from app.strategy.structure import detect_mss
from app.strategy.swings import newly_confirmed_swing
from app.strategy.sweeps import detect_sweeps
from app.strategy.targets import build_risk_plan


@dataclass
class SymbolState:
    candles: dict[str, list[Candle]] = field(default_factory=lambda: defaultdict(list))
    aggregators: dict[str, CandleAggregator] = field(default_factory=dict)
    swings: dict[str, list[SwingPoint]] = field(default_factory=lambda: defaultdict(list))
    liquidity: list[LiquidityLevel] = field(default_factory=list)
    sweeps: list[LiquiditySweep] = field(default_factory=list)
    displacements: dict[str, list[Displacement]] = field(default_factory=lambda: defaultdict(list))
    mss: dict[str, list[MarketStructureShift]] = field(default_factory=lambda: defaultdict(list))
    fvgs: list[FVG] = field(default_factory=list)
    ifvgs: list[IFVG] = field(default_factory=list)
    setups: list[Setup] = field(default_factory=list)


class SetupEngine:
    def __init__(self, config: StrategyConfig) -> None:
        self.config = config
        self.states: dict[str, SymbolState] = defaultdict(SymbolState)
        self.events: list[StrategyEvent] = []
        self._event_keys: set[str] = set()
        self._candle_keys: set[tuple[str, str, object]] = set()
        self.alert_keys: set[str] = set()

    def process_1m(self, candle: Candle) -> list[StrategyEvent]:
        symbol_spec = self.config.symbol(candle.symbol)
        candle = validate_candle(candle, symbol_spec.tick_size)
        key = (candle.symbol, candle.timeframe, candle.timestamp)
        if key in self._candle_keys:
            return []
        self._candle_keys.add(key)
        state = self.states[candle.symbol]
        emitted: list[StrategyEvent] = []
        emitted.extend(self._process_timeframe(candle, self.config.timeframes.entry))
        for timeframe in (self.config.timeframes.setup, self.config.timeframes.context):
            aggregator = state.aggregators.setdefault(timeframe, CandleAggregator(timeframe))
            completed = aggregator.update(candle)
            if completed:
                emitted.extend(self._process_timeframe(completed, timeframe))
        return emitted

    def flush(self) -> list[StrategyEvent]:
        emitted: list[StrategyEvent] = []
        for symbol, state in self.states.items():
            for timeframe, aggregator in state.aggregators.items():
                completed = aggregator.flush()
                if completed:
                    emitted.extend(self._process_timeframe(completed, timeframe))
            _ = symbol
        return emitted

    def _process_timeframe(self, candle: Candle, timeframe: str) -> list[StrategyEvent]:
        state = self.states[candle.symbol]
        emitted: list[StrategyEvent] = []
        candles = state.candles[timeframe]
        candles.append(candle)
        index = len(candles) - 1
        symbol_spec = self.config.symbol(candle.symbol)
        tick_size = symbol_spec.tick_size
        atr_values = atr_series(candles, self.config.atr_period)
        atr = atr_values[-1]
        displacement = detect_displacement(candle, atr, self.config.displacement)
        if displacement:
            state.displacements[timeframe].append(displacement)
            emitted.append(self._emit("displacement", candle, f"disp:{candle.symbol}:{timeframe}:{candle.timestamp.isoformat()}", displacement.__dict__))
        for swing in newly_confirmed_swing(candles, self.config.structure.pivot_left, self.config.structure.pivot_right):
            state.swings[timeframe].append(swing)
            level_type = "SWING_HIGH" if swing.kind == "HIGH" else "SWING_LOW"
            level = LiquidityLevel(candle.symbol, timeframe, level_type, swing.price, candle.timestamp, 0.7)
            state.liquidity.append(level)
            emitted.append(self._emit("liquidity_created", candle, f"liq:{swing.kind}:{timeframe}:{swing.timestamp.isoformat()}:{swing.price}", {"type": level.type, "price": level.price}))
        emitted.extend(self._refresh_session_liquidity(candle, candles, timeframe))
        if timeframe == self.config.timeframes.setup:
            sweeps = detect_sweeps(candle, state.liquidity, tick_size, self.config.sweep)
            for sweep in sweeps:
                state.sweeps.append(sweep)
                emitted.append(self._emit("liquidity_swept", candle, f"sweep:{sweep.liquidity_level_id}:{sweep.rejection_time.isoformat()}", sweep.__dict__))
            mss = detect_mss(candle, state.swings[timeframe], displacement, self.config.mss)
            if mss:
                state.mss[timeframe].append(mss)
                emitted.append(self._emit("mss", candle, f"mss:{candle.symbol}:{timeframe}:{mss.direction}:{mss.broken_time.isoformat()}", mss.__dict__))
            fvg = detect_fvg(candles, index, atr, tick_size, self.config.fvg, displacement is not None)
            if fvg:
                if not self._existing_fvg(state, fvg):
                    state.fvgs.append(fvg)
                    emitted.append(self._emit("fvg_created", candle, f"fvg:{candle.symbol}:{timeframe}:{fvg.direction}:{fvg.origin_bar_index}:{fvg.lower_price}:{fvg.upper_price}", fvg.__dict__))
            for existing in list(state.fvgs):
                ifvg = update_fvg(existing, candle, index, self.config.ifvg)
                if ifvg and not self._existing_ifvg(state, ifvg):
                    state.ifvgs.append(ifvg)
                    emitted.append(self._emit("ifvg_created", candle, f"ifvg:{ifvg.source_fvg_id}", ifvg.__dict__))
            for ifvg in state.ifvgs:
                if update_ifvg(ifvg, candle, index, self.config.ifvg):
                    emitted.append(self._emit("ifvg_retested", candle, f"retest:{ifvg.id}:{ifvg.retest_count}", ifvg.__dict__))
                    setup = self._build_setup(candle.symbol, ifvg, tick_size)
                    if setup:
                        state.setups.append(setup)
                        emitted.append(self._emit("setup_triggered", candle, f"setup:{setup.ifvg_id}:{setup.score}", setup.__dict__))
        self.events.extend(emitted)
        return emitted

    def _refresh_session_liquidity(self, candle: Candle, candles: list[Candle], timeframe: str) -> list[StrategyEvent]:
        if timeframe != self.config.timeframes.setup:
            return []
        state = self.states[candle.symbol]
        emitted: list[StrategyEvent] = []
        existing = {(l.type, round(l.price, 8)) for l in state.liquidity}
        session_levels = []
        session_levels.extend(previous_day_levels(candles))
        session_levels.extend(premarket_levels(candles, self.config.sessions.premarket.start, self.config.sessions.premarket.end))
        session_levels.extend(
            equal_levels(
                candles,
                float(self.config.symbol(candle.symbol).tick_size),
                self.config.liquidity.equal_level_tolerance_ticks,
                self.config.liquidity.equal_level_min_touches,
                self.config.liquidity.equal_level_max_age_bars,
            )
        )
        for level in session_levels:
            key = (level.type, round(level.price, 8))
            if key not in existing:
                state.liquidity.append(level)
                existing.add(key)
                emitted.append(self._emit("liquidity_created", candle, f"liq:{level.type}:{level.price}:{level.created_at.isoformat()}", {"type": level.type, "price": level.price}))
        return emitted

    def _build_setup(self, symbol: str, ifvg: IFVG, tick_size: Decimal) -> Setup | None:
        state = self.states[symbol]
        direction = Direction.SHORT if ifvg.direction == Direction.BEARISH else Direction.LONG
        setup_tf = self.config.timeframes.setup
        context_tf = self.config.timeframes.context
        htf_bias, _ = calculate_htf_bias(state.swings[context_tf], state.mss[context_tf], state.displacements[context_tf])
        if self.config.htf.hard_veto_on_opposite_bias:
            if direction == Direction.SHORT and htf_bias == "BULLISH":
                return None
            if direction == Direction.LONG and htf_bias == "BEARISH":
                return None
        entry, stop, targets, rr = build_risk_plan(direction, ifvg, state.swings[setup_tf], tick_size, self.config.risk)
        recent_sweep = next((s for s in reversed(state.sweeps) if s.direction == ifvg.direction), None)
        recent_mss = next((m for m in reversed(state.mss[setup_tf]) if m.direction == ifvg.direction), None)
        has_displacement = any(d.direction == ifvg.direction for d in state.displacements[setup_tf][-5:])
        score, reasons = score_setup(direction, ifvg, recent_sweep, recent_mss, has_displacement, htf_bias, rr, self.config)
        if score < self.config.scoring.alert_threshold:
            return None
        alert_key = f"{symbol}:{ifvg.id}:{direction}:{round(entry, 2)}"
        if alert_key in self.alert_keys:
            return None
        self.alert_keys.add(alert_key)
        liquidity_type = None
        if recent_sweep:
            level = next((level for level in state.liquidity if level.id == recent_sweep.liquidity_level_id), None)
            liquidity_type = level.type if level else None
        return Setup(
            symbol=symbol,
            direction=direction,
            state=SetupState.TRIGGERED,
            created_at=ifvg.first_retest_at or ifvg.invalidated_at,
            ifvg_id=ifvg.id,
            score=score,
            reasons=reasons,
            entry=entry,
            stop=stop,
            targets=targets,
            rr=rr,
            liquidity_type=liquidity_type,
            htf_bias=htf_bias,
            config_hash=self.config.config_hash(),
            strategy_version=__version__,
        )

    def _existing_fvg(self, state: SymbolState, candidate: FVG) -> bool:
        return any(
            f.symbol == candidate.symbol
            and f.timeframe == candidate.timeframe
            and f.direction == candidate.direction
            and f.origin_bar_index == candidate.origin_bar_index
            and f.lower_price == candidate.lower_price
            and f.upper_price == candidate.upper_price
            for f in state.fvgs
        )

    def _existing_ifvg(self, state: SymbolState, candidate: IFVG) -> bool:
        return any(i.source_fvg_id == candidate.source_fvg_id for i in state.ifvgs)

    def _emit(self, event_type: str, candle: Candle, key: str, payload: dict) -> StrategyEvent:
        if key in self._event_keys:
            return StrategyEvent("duplicate_ignored", candle.timestamp, candle.symbol, key, {})
        self._event_keys.add(key)
        return StrategyEvent(event_type, candle.timestamp, candle.symbol, key, payload)
