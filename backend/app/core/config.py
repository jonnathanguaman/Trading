import hashlib
import json
from decimal import Decimal
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.constants import DEFAULT_SYMBOLS


class RuntimeSettings(BaseSettings):
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    database_url: str = "sqlite+aiosqlite:///./ifvg.db"
    market_data_provider: str = "replay"
    market_data_api_key: str = ""
    market_data_api_secret: str = ""
    telegram_enabled: bool = False
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    default_symbol: str = "NQ"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


class TimeframesConfig(BaseModel):
    context: str = "15m"
    setup: str = "5m"
    entry: str = "1m"


class StructureConfig(BaseModel):
    pivot_left: int = 2
    pivot_right: int = 2


class LiquidityConfig(BaseModel):
    equal_level_tolerance_ticks: int = 4
    equal_level_min_touches: int = 2
    equal_level_max_age_bars: int = 100
    # Level types that can be swept to start a setup; null = all (spec §10).
    sweep_types: list[str] | None = None
    # Timeframes whose confirmed swings become SWING_HIGH/SWING_LOW liquidity.
    swing_timeframes: list[str] = Field(default_factory=lambda: ["1m", "5m", "15m"])
    # "final": one PMH/PML after the premarket closes (spec §12); "running": every new
    # premarket high/low while the window is open.
    premarket_mode: Literal["running", "final"] = "running"


class SweepConfig(BaseModel):
    min_penetration_ticks: int = 1
    max_rejection_bars: int = 2
    require_close_back_inside: bool = True


class DisplacementConfig(BaseModel):
    body_atr_multiplier: float = 0.80
    range_atr_multiplier: float = 1.10
    min_body_ratio: float = 0.65
    min_close_location: float = 0.75


class FVGConfig(BaseModel):
    min_gap_ticks: int = 4
    min_gap_atr_fraction: float = 0.05
    max_gap_atr_fraction: float = 2.0
    require_displacement: bool = True
    max_age_bars: int = 150


class IFVGConfig(BaseModel):
    invalidation_mode: Literal["wick", "close", "two_closes"] = "close"
    required_closes: int = 1
    min_bars_before_retest: int = 1
    max_bars_to_retest: int = 50
    max_retests: int = 2


class MSSConfig(BaseModel):
    require_close: bool = True
    require_displacement: bool = True
    max_bars_after_sweep: int = 20


class SequenceConfig(BaseModel):
    """Time-ordered chain sweep -> displacement -> MSS -> IFVG -> retest (spec §23, §28-30).

    Windows are in setup-timeframe bars; the MSS window is mss.max_bars_after_sweep.
    With enabled=false, scoring falls back to the latest same-direction sweep/MSS anywhere
    in history (the pre-sequence behaviour).
    """

    enabled: bool = True
    require_sweep: bool = True
    require_mss: bool = True
    max_bars_sweep_to_ifvg: int = Field(default=20, ge=0)


class EntryConfig(BaseModel):
    """Lower-timeframe confirmation after the IFVG retest (spec §31, §40).

    With require_ltf_confirmation the setup waits after the retest until a 1m candle
    closes beyond the latest micro swing (below a swing low for SHORT), within
    confirmation_timeout_bars; otherwise it is dropped (RETEST_WITHOUT_CONFIRMATION).
    mode=confirmation enters at that candle's close; mode=midpoint then places a limit
    at the IFVG midpoint. Without confirmation the entry is the midpoint limit.
    """

    mode: Literal["touch", "midpoint", "confirmation"] = "confirmation"
    require_ltf_confirmation: bool = True
    ltf: str = "1m"
    confirmation_timeout_bars: int = Field(default=10, ge=1)
    # How far back (1m bars before the retest bar opened) a micro swing may have formed.
    micro_swing_lookback_bars: int = Field(default=10, ge=0)


class RiskConfig(BaseModel):
    # See app.strategy.targets.protective_stop (spec §41). last_swings is the pre-§41
    # behaviour (last three setup-timeframe swings).
    stop_mode: Literal["swing", "retest", "zone", "atr", "last_swings"] = "swing"
    stop_buffer_ticks: int = 4
    stop_atr_multiple: float = Field(default=1.5, gt=0)
    # Minimum entry-to-stop distance; closer stops are widened to it.
    min_stop_ticks: int = Field(default=0, ge=0)
    minimum_rr: float = 2.0


class HTFConfig(BaseModel):
    hard_veto_on_opposite_bias: bool = False


class ScoringConfig(BaseModel):
    liquidity_sweep: int = 20
    displacement: int = 15
    mss: int = 15
    ifvg_quality: int = 15
    htf_alignment: int = 15
    session_quality: int = 10
    risk_reward: int = 10
    alert_threshold: int = 75
    high_priority_threshold: int = 85


class SessionWindowConfig(BaseModel):
    start: str
    end: str


class SessionsConfig(BaseModel):
    timezone: str = "America/New_York"
    premarket: SessionWindowConfig = Field(default_factory=lambda: SessionWindowConfig(start="04:00", end="09:29"))
    rth: SessionWindowConfig = Field(default_factory=lambda: SessionWindowConfig(start="09:30", end="16:00"))
    primary_alert_window: SessionWindowConfig = Field(default_factory=lambda: SessionWindowConfig(start="09:30", end="11:30"))
    secondary_alert_window: SessionWindowConfig = Field(default_factory=lambda: SessionWindowConfig(start="13:30", end="15:30"))
    # Start of the trading day for previous-day levels: "18:00" = CME Globex session,
    # "00:00" = NY calendar day.
    trading_day_start: str = "00:00"
    # Windows whose final high/low become SESSION_HIGH / SESSION_LOW liquidity.
    liquidity_sessions: list[SessionWindowConfig] = Field(default_factory=list)


class AlertsConfig(BaseModel):
    telegram_enabled: bool = False
    send_watch: bool = False
    send_ready: bool = False
    send_triggered: bool = True
    send_invalidated: bool = False
    symbol_cooldown_minutes: int = 5


class BacktestConfig(BaseModel):
    # A 1m bar that touches both stop and target: conservative/stop_first count the stop.
    ambiguous_bar_policy: Literal["conservative", "target_first", "stop_first"] = "conservative"
    # 1m bars after the alert for price to trade at the entry; otherwise NO_TRIGGER.
    entry_expiry_bars: int = Field(default=60, ge=1)
    # Which target (1-3) closes the whole position.
    exit_target: int = Field(default=1, ge=1, le=3)
    # 1m bars a filled trade may stay open before it is closed at market (EXPIRED).
    max_hold_bars: int = Field(default=390, ge=1)
    # Round-trip commission + exchange fees per contract, in USD.
    commission_per_contract_usd: float = Field(default=5.0, ge=0)
    # Adverse ticks on market exits (stop and expiry). Limit entries/targets get none.
    slippage_ticks: int = Field(default=1, ge=0)


class SymbolConfig(BaseModel):
    tick_size: Decimal
    point_value: Decimal


class StrategyConfig(BaseModel):
    enabled: bool = True
    symbols: list[str] = Field(default_factory=lambda: ["NQ", "MNQ"])
    symbol_specs: dict[str, SymbolConfig] = Field(
        default_factory=lambda: {k: SymbolConfig(**v) for k, v in DEFAULT_SYMBOLS.items()}
    )
    timeframes: TimeframesConfig = Field(default_factory=TimeframesConfig)
    atr_period: int = 14
    structure: StructureConfig = Field(default_factory=StructureConfig)
    liquidity: LiquidityConfig = Field(default_factory=LiquidityConfig)
    sweep: SweepConfig = Field(default_factory=SweepConfig)
    displacement: DisplacementConfig = Field(default_factory=DisplacementConfig)
    fvg: FVGConfig = Field(default_factory=FVGConfig)
    ifvg: IFVGConfig = Field(default_factory=IFVGConfig)
    mss: MSSConfig = Field(default_factory=MSSConfig)
    sequence: SequenceConfig = Field(default_factory=SequenceConfig)
    entry: EntryConfig = Field(default_factory=EntryConfig)
    risk: RiskConfig = Field(default_factory=RiskConfig)
    htf: HTFConfig = Field(default_factory=HTFConfig)
    scoring: ScoringConfig = Field(default_factory=ScoringConfig)
    sessions: SessionsConfig = Field(default_factory=SessionsConfig)
    alerts: AlertsConfig = Field(default_factory=AlertsConfig)
    backtest: BacktestConfig = Field(default_factory=BacktestConfig)

    def config_hash(self) -> str:
        payload = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def symbol(self, name: str) -> SymbolConfig:
        return self.symbol_specs[name]


def load_strategy_config(path: str | Path = "config/strategy.default.yaml") -> StrategyConfig:
    config_path = Path(path)
    if not config_path.exists() and not config_path.is_absolute():
        # CLI and API run from backend/, while config/ lives at the repo root.
        config_path = Path(__file__).resolve().parents[3] / path
    if not config_path.exists():
        raise FileNotFoundError(f"strategy config not found: {path}")
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    if "atr" in raw and isinstance(raw["atr"], dict):
        raw["atr_period"] = raw["atr"].get("period", 14)
        raw.pop("atr", None)
    if "symbols" in raw and isinstance(raw["symbols"], dict):
        raw["symbol_specs"] = raw.pop("symbols")
        raw["symbols"] = list(raw["symbol_specs"].keys())
    elif "symbol_specs" not in raw:
        raw["symbol_specs"] = DEFAULT_SYMBOLS
    if "strategy" in raw:
        raw["enabled"] = raw.pop("strategy", {}).get("enabled", True)
    return StrategyConfig.model_validate(raw)
