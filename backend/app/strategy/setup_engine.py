from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from app import __version__
from app.candles.aggregator import CandleAggregator
from app.candles.validator import validate_candle
from app.core.config import StrategyConfig
from app.strategy.atr import IncrementalATR
from app.strategy.displacement import detect_displacement
from app.strategy.entities import (
    Candle,
    Direction,
    Displacement,
    FVG,
    IFVG,
    IFVGStatus,
    LiquidityLevel,
    LiquiditySweep,
    LiquidityType,
    MarketStructureShift,
    Setup,
    SetupState,
    StrategyEvent,
    SwingPoint,
    ZoneStatus,
)
from app.strategy.fvg import detect_fvg, update_fvg, update_ifvg
from app.strategy.htf_bias import calculate_htf_bias
from app.strategy.liquidity import SessionLevelTracker, equal_levels
from app.strategy.scorer import score_setup
from app.strategy.structure import detect_mss
from app.strategy.swings import last_swings, newly_confirmed_swing
from app.strategy.sequence import SequenceTracker
from app.strategy.sweeps import ActiveLiquidityIndex
from app.strategy.targets import build_risk_plan, protective_stop, targets_for


# Swings and displacements are only read from the end (last few of a kind), so a long
# tail of history is enough; trimming keeps memory flat over multi-year backtests.
HISTORY_KEEP = 1000


def _trim(items: list) -> None:
    if len(items) > 2 * HISTORY_KEEP:
        del items[:-HISTORY_KEEP]


@dataclass
class PendingEntry:
    """A retested setup waiting for lower-timeframe confirmation (spec §31)."""

    setup: Setup
    micro_swing_from: datetime
    bars: int = 0
    last_checked: datetime | None = None
    # For stop_mode=retest: the IFVG and the extreme reached since the retest (high for
    # SHORT, low for LONG), which sets the stop at confirmation.
    ifvg: IFVG | None = None
    retest_extreme: float | None = None


@dataclass
class SymbolState:
    # Only the most recent candles per timeframe are kept; candle_offset[tf] is the
    # global bar index of candles[tf][0], so bar indexes stay stable after trimming.
    candles: dict[str, list[Candle]] = field(default_factory=lambda: defaultdict(list))
    candle_offset: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    aggregators: dict[str, CandleAggregator] = field(default_factory=dict)
    swings: dict[str, list[SwingPoint]] = field(default_factory=lambda: defaultdict(list))
    sweeps: list[LiquiditySweep] = field(default_factory=list)
    displacements: dict[str, list[Displacement]] = field(default_factory=lambda: defaultdict(list))
    mss: dict[str, list[MarketStructureShift]] = field(default_factory=lambda: defaultdict(list))
    fvgs: list[FVG] = field(default_factory=list)
    ifvgs: list[IFVG] = field(default_factory=list)
    setups: list[Setup] = field(default_factory=list)
    # Incremental indexes so each candle costs the same regardless of history length.
    atr: dict[str, IncrementalATR] = field(default_factory=dict)
    session_levels: SessionLevelTracker | None = None
    active_liquidity: ActiveLiquidityIndex = field(default_factory=ActiveLiquidityIndex)
    # (type, price) of every level ever created: a level is never created twice.
    liquidity_keys: set[tuple[str, float]] = field(default_factory=set)
    # Swept levels by id, for describing the sweep behind a setup.
    swept_liquidity: dict[str, LiquidityLevel] = field(default_factory=dict)
    active_fvgs: list[FVG] = field(default_factory=list)
    fvg_keys: set[tuple] = field(default_factory=set)
    active_ifvgs: list[IFVG] = field(default_factory=list)
    ifvg_sources: set[str] = field(default_factory=set)
    sequence: SequenceTracker | None = None
    pending_entries: list[PendingEntry] = field(default_factory=list)

    def add_liquidity(self, level: LiquidityLevel) -> None:
        self.active_liquidity.add(level)
        self.liquidity_keys.add((level.type, round(level.price, 8)))


class SetupEngine:
    # Duplicate 1m candles are detected within this window (replays and reconnects).
    CANDLE_DEDUP_WINDOW = timedelta(days=3)

    def __init__(self, config: StrategyConfig, keep_events: bool = True) -> None:
        self.config = config
        self.keep_events = keep_events
        self.states: dict[str, SymbolState] = defaultdict(SymbolState)
        self.events: list[StrategyEvent] = []
        self.event_count = 0
        self._event_keys: set[str] = set()
        self._candle_keys: set[tuple[str, str, object]] = set()
        self._candle_keys_pruned_at: datetime | None = None
        self.alert_keys: set[str] = set()
        structure = config.structure
        self.max_history = max(
            500,
            config.liquidity.equal_level_max_age_bars + 10,
            structure.pivot_left + structure.pivot_right + 10,
        )

    def process_1m(self, candle: Candle) -> list[StrategyEvent]:
        symbol_spec = self.config.symbol(candle.symbol)
        candle = validate_candle(candle, symbol_spec.tick_size)
        key = (candle.symbol, candle.timeframe, candle.timestamp)
        if key in self._candle_keys:
            return []
        self._candle_keys.add(key)
        self._prune_candle_keys(candle.timestamp)
        state = self.states[candle.symbol]
        emitted: list[StrategyEvent] = []
        emitted.extend(self._process_timeframe(candle, self.config.timeframes.entry))
        for timeframe in (self.config.timeframes.setup, self.config.timeframes.context):
            aggregator = state.aggregators.setdefault(timeframe, CandleAggregator(timeframe))
            completed = aggregator.update(candle)
            if completed:
                emitted.extend(self._process_timeframe(completed, timeframe))
        if state.pending_entries:
            # After the 5m/15m closes, so a retest confirmed by this very candle counts.
            confirmations = self._check_pending_entries(state, candle)
            self.event_count += len(confirmations)
            if self.keep_events:
                self.events.extend(confirmations)
            emitted.extend(confirmations)
        return emitted

    def _check_pending_entries(self, state: SymbolState, candle: Candle) -> list[StrategyEvent]:
        entry_cfg = self.config.entry
        emitted: list[StrategyEvent] = []
        still_waiting: list[PendingEntry] = []
        micro_swings = state.swings[self.config.timeframes.entry]
        for pending in state.pending_entries:
            if pending.last_checked == candle.timestamp:
                still_waiting.append(pending)
                continue
            pending.last_checked = candle.timestamp
            pending.bars += 1
            setup = pending.setup
            short = setup.direction == Direction.SHORT
            if (candle.high >= setup.stop) if short else (candle.low <= setup.stop):
                emitted.append(self._emit("retest_invalidated", candle, f"retest_invalidated:{setup.id}", {"setup_id": str(setup.id)}))
                continue
            kind = "LOW" if short else "HIGH"
            micro = next(
                (
                    s
                    for s in reversed(micro_swings)
                    if s.kind == kind and pending.micro_swing_from <= s.timestamp < candle.timestamp
                ),
                None,
            )
            if pending.retest_extreme is not None:
                pending.retest_extreme = max(pending.retest_extreme, candle.high) if short else min(pending.retest_extreme, candle.low)
            if micro is not None and ((candle.close < micro.price) if short else (candle.close > micro.price)):
                if self._confirm(setup, candle, pending):
                    state.setups.append(setup)
                    emitted.append(self._emit("setup_triggered", candle, f"setup:{setup.ifvg_id}:{setup.score}", setup.__dict__))
                continue
            if pending.bars >= entry_cfg.confirmation_timeout_bars:
                emitted.append(self._emit("retest_without_confirmation", candle, f"no_confirmation:{setup.id}", {"setup_id": str(setup.id)}))
                continue
            still_waiting.append(pending)
        state.pending_entries = still_waiting
        return emitted

    def _confirm(self, setup: Setup, candle: Candle, pending: PendingEntry | None = None) -> bool:
        """Turn a pending setup into an alert at the confirmation candle's close."""
        setup.created_at = candle.timestamp
        setup.track_after = candle.timestamp
        market = self.config.entry.mode == "confirmation"
        entry = candle.close if market else setup.entry
        stop = setup.stop
        if self.config.risk.stop_mode == "retest" and pending is not None and pending.ifvg is not None:
            stop = protective_stop(
                setup.direction, pending.ifvg, entry, [], self.config.symbol(setup.symbol).tick_size,
                self.config.risk, rejection_extreme=pending.retest_extreme,
            )
        short = setup.direction == Direction.SHORT
        if (stop - entry if short else entry - stop) <= 0:
            return False
        if market:
            setup.zone_entry = setup.entry
            setup.entry = entry
            setup.entry_type = "market"
            setup.filled_at = candle.timestamp
        if market or stop != setup.stop:
            setup.stop = stop
            setup.targets, setup.rr = targets_for(setup.direction, entry, stop)
        return True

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
        if len(candles) > 2 * self.max_history:
            drop = len(candles) - self.max_history
            del candles[:drop]
            state.candle_offset[timeframe] += drop
        local_index = len(candles) - 1
        index = state.candle_offset[timeframe] + local_index
        symbol_spec = self.config.symbol(candle.symbol)
        tick_size = symbol_spec.tick_size
        atr = state.atr.setdefault(timeframe, IncrementalATR(self.config.atr_period)).update(candle)
        displacement = detect_displacement(candle, atr, self.config.displacement)
        setup_tf = timeframe == self.config.timeframes.setup
        sequence = self._sequence(state) if setup_tf else None
        if displacement:
            if sequence:
                sequence.add_displacement(index, displacement)
            state.displacements[timeframe].append(displacement)
            _trim(state.displacements[timeframe])
            emitted.append(self._emit("displacement", candle, f"disp:{candle.symbol}:{timeframe}:{candle.timestamp.isoformat()}", displacement.__dict__))
        for swing in newly_confirmed_swing(candles, self.config.structure.pivot_left, self.config.structure.pivot_right, state.candle_offset[timeframe]):
            state.swings[timeframe].append(swing)
            _trim(state.swings[timeframe])
            level_type = "SWING_HIGH" if swing.kind == "HIGH" else "SWING_LOW"
            if timeframe not in self.config.liquidity.swing_timeframes or not self._sweepable(level_type):
                continue
            level = LiquidityLevel(candle.symbol, timeframe, level_type, swing.price, candle.timestamp, 0.7)
            state.add_liquidity(level)
            emitted.append(self._emit("liquidity_created", candle, f"liq:{swing.kind}:{timeframe}:{swing.timestamp.isoformat()}:{swing.price}", {"type": level.type, "price": level.price}))
        emitted.extend(self._refresh_session_liquidity(candle, candles, timeframe))
        if timeframe == self.config.timeframes.setup:
            for sweep, swept_level in state.active_liquidity.sweep(candle, tick_size, self.config.sweep):
                state.sweeps.append(sweep)
                state.swept_liquidity[swept_level.id] = swept_level
                sequence.add_sweep(index, sweep, swept_level.type)
                if len(state.sweeps) > 2 * HISTORY_KEEP:
                    del state.sweeps[:-HISTORY_KEEP]
                    kept = {s.liquidity_level_id for s in state.sweeps}
                    state.swept_liquidity = {k: v for k, v in state.swept_liquidity.items() if k in kept}
                emitted.append(self._emit("liquidity_swept", candle, f"sweep:{sweep.liquidity_level_id}:{sweep.rejection_time.isoformat()}", sweep.__dict__))
            mss = detect_mss(candle, state.swings[timeframe], displacement, self.config.mss)
            if mss:
                state.mss[timeframe].append(mss)
                sequence.add_mss(index, mss)
                emitted.append(self._emit("mss", candle, f"mss:{candle.symbol}:{timeframe}:{mss.direction}:{mss.broken_time.isoformat()}", mss.__dict__))
            fvg = detect_fvg(candles, local_index, atr, tick_size, self.config.fvg, displacement is not None)
            if fvg:
                fvg.origin_bar_index = index
                if not self._existing_fvg(state, fvg):
                    state.fvgs.append(fvg)
                    state.active_fvgs.append(fvg)
                    state.fvg_keys.add(self._fvg_key(fvg))
                    emitted.append(self._emit("fvg_created", candle, f"fvg:{candle.symbol}:{timeframe}:{fvg.direction}:{fvg.origin_bar_index}:{fvg.lower_price}:{fvg.upper_price}", fvg.__dict__))
            for existing in list(state.active_fvgs):
                ifvg = update_fvg(existing, candle, index, self.config.ifvg)
                if ifvg and not self._existing_ifvg(state, ifvg):
                    state.ifvgs.append(ifvg)
                    state.active_ifvgs.append(ifvg)
                    state.ifvg_sources.add(ifvg.source_fvg_id)
                    sequence.link_ifvg(ifvg.id, ifvg.direction, index)
                    emitted.append(self._emit("ifvg_created", candle, f"ifvg:{ifvg.source_fvg_id}", ifvg.__dict__))
            # Closed zones never change again (update_fvg/update_ifvg return early for them).
            state.active_fvgs = [f for f in state.active_fvgs if f.status not in {ZoneStatus.INVALIDATED, ZoneStatus.EXPIRED}]
            for ifvg in state.active_ifvgs:
                if update_ifvg(ifvg, candle, index, self.config.ifvg):
                    emitted.append(self._emit("ifvg_retested", candle, f"retest:{ifvg.id}:{ifvg.retest_count}", ifvg.__dict__))
                    setup = self._build_setup(candle.symbol, ifvg, tick_size, index, candle, atr)
                    if setup and self.config.entry.require_ltf_confirmation:
                        lookback = timedelta(minutes=self.config.entry.micro_swing_lookback_bars)
                        extreme = candle.high if setup.direction == Direction.SHORT else candle.low
                        state.pending_entries.append(
                            PendingEntry(setup, micro_swing_from=candle.timestamp - lookback, ifvg=ifvg, retest_extreme=extreme)
                        )
                        emitted.append(self._emit("setup_ready", candle, f"ready:{setup.ifvg_id}:{setup.score}", {"setup_id": str(setup.id)}))
                    elif setup:
                        state.setups.append(setup)
                        emitted.append(self._emit("setup_triggered", candle, f"setup:{setup.ifvg_id}:{setup.score}", setup.__dict__))
            still_active = [
                i
                for i in state.active_ifvgs
                if i.status not in {IFVGStatus.FAILED, IFVGStatus.EXPIRED} and i.retest_count < self.config.ifvg.max_retests
            ]
            if len(still_active) != len(state.active_ifvgs):
                kept = {i.id for i in still_active}
                sequence.forget({i.id for i in state.active_ifvgs if i.id not in kept})
            state.active_ifvgs = still_active
            sequence.prune(index)
        self.event_count += len(emitted)
        if self.keep_events:
            self.events.extend(emitted)
        return emitted

    def _prune_candle_keys(self, now: datetime) -> None:
        if self._candle_keys_pruned_at is None:
            self._candle_keys_pruned_at = now
        if now - self._candle_keys_pruned_at < self.CANDLE_DEDUP_WINDOW:
            return
        cutoff = now - self.CANDLE_DEDUP_WINDOW
        self._candle_keys = {k for k in self._candle_keys if k[2] >= cutoff}
        self._candle_keys_pruned_at = now

    def _refresh_session_liquidity(self, candle: Candle, candles: list[Candle], timeframe: str) -> list[StrategyEvent]:
        if timeframe != self.config.timeframes.setup:
            return []
        state = self.states[candle.symbol]
        emitted: list[StrategyEvent] = []
        existing = state.liquidity_keys
        sessions = self.config.sessions
        if state.session_levels is None:
            state.session_levels = SessionLevelTracker(
                sessions.premarket.start,
                sessions.premarket.end,
                trading_day_start=sessions.trading_day_start,
                premarket_mode=self.config.liquidity.premarket_mode,
                sessions=[(w.start, w.end) for w in sessions.liquidity_sessions],
            )
        session_levels = [level for level in state.session_levels.update(candle) if self._sweepable(level.type)]
        if self._sweepable(LiquidityType.EQUAL_HIGHS) or self._sweepable(LiquidityType.EQUAL_LOWS):
            session_levels.extend(
                level
                for level in equal_levels(
                    candles,
                    float(self.config.symbol(candle.symbol).tick_size),
                    self.config.liquidity.equal_level_tolerance_ticks,
                    self.config.liquidity.equal_level_min_touches,
                    self.config.liquidity.equal_level_max_age_bars,
                )
                if self._sweepable(level.type)
            )
        for level in session_levels:
            key = (level.type, round(level.price, 8))
            if key not in existing:
                state.add_liquidity(level)
                emitted.append(self._emit("liquidity_created", candle, f"liq:{level.type}:{level.price}:{level.created_at.isoformat()}", {"type": level.type, "price": level.price}))
        return emitted

    def _sweepable(self, level_type: str) -> bool:
        allowed = self.config.liquidity.sweep_types
        return allowed is None or level_type in allowed

    def _sequence(self, state: SymbolState) -> SequenceTracker:
        if state.sequence is None:
            cfg = self.config
            state.sequence = SequenceTracker(
                max_bars_after_sweep=cfg.mss.max_bars_after_sweep,
                max_bars_sweep_to_ifvg=cfg.sequence.max_bars_sweep_to_ifvg,
                horizon_bars=cfg.sequence.max_bars_sweep_to_ifvg + cfg.mss.max_bars_after_sweep + cfg.ifvg.max_bars_to_retest + 10,
            )
        return state.sequence

    def _build_setup(
        self,
        symbol: str,
        ifvg: IFVG,
        tick_size: Decimal,
        retest_index: int,
        retest_candle: Candle | None = None,
        atr: float | None = None,
    ) -> Setup | None:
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
        liquidity_type = None
        if self.config.sequence.enabled:
            match = self._sequence(state).match(ifvg.id, ifvg.direction, ifvg.origin_bar_index, retest_index)
            if self.config.sequence.require_sweep and match.sweep is None:
                return None
            if self.config.sequence.require_mss and match.mss is None:
                return None
            recent_sweep = match.sweep.sweep if match.sweep else None
            recent_mss = match.mss
            has_displacement = match.has_displacement
            liquidity_type = match.sweep.liquidity_type if match.sweep else None
        else:
            recent_sweep = next((s for s in reversed(state.sweeps) if s.direction == ifvg.direction), None)
            recent_mss = next((m for m in reversed(state.mss[setup_tf]) if m.direction == ifvg.direction), None)
            has_displacement = any(d.direction == ifvg.direction for d in state.displacements[setup_tf][-5:])
            if recent_sweep:
                level = state.swept_liquidity.get(recent_sweep.liquidity_level_id)
                liquidity_type = level.type if level else None
        if self.config.risk.stop_mode == "retest" and retest_candle is not None:
            rejection_extreme = retest_candle.high if direction == Direction.SHORT else retest_candle.low
        else:
            rejection_extreme = recent_sweep.sweep_price if recent_sweep else None
        entry, stop, targets, rr = build_risk_plan(
            direction, ifvg, state.swings[setup_tf], tick_size, self.config.risk, rejection_extreme, atr
        )
        score, reasons = score_setup(direction, ifvg, recent_sweep, recent_mss, has_displacement, htf_bias, rr, self.config)
        if score < self.config.scoring.alert_threshold:
            return None
        alert_key = f"{symbol}:{ifvg.id}:{direction}:{round(entry, 2)}"
        if alert_key in self.alert_keys:
            return None
        self.alert_keys.add(alert_key)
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

    @staticmethod
    def _fvg_key(fvg: FVG) -> tuple:
        return (fvg.symbol, fvg.timeframe, fvg.direction, fvg.origin_bar_index, fvg.lower_price, fvg.upper_price)

    def _existing_fvg(self, state: SymbolState, candidate: FVG) -> bool:
        return self._fvg_key(candidate) in state.fvg_keys

    def _existing_ifvg(self, state: SymbolState, candidate: IFVG) -> bool:
        return candidate.source_fvg_id in state.ifvg_sources

    def _emit(self, event_type: str, candle: Candle, key: str, payload: dict) -> StrategyEvent:
        if key in self._event_keys:
            return StrategyEvent("duplicate_ignored", candle.timestamp, candle.symbol, key, {})
        self._event_keys.add(key)
        return StrategyEvent(event_type, candle.timestamp, candle.symbol, key, payload)
