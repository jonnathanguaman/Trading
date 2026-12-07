from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4


class Direction(StrEnum):
    BULLISH = "BULLISH"
    BEARISH = "BEARISH"
    LONG = "LONG"
    SHORT = "SHORT"


class LiquidityType(StrEnum):
    PREVIOUS_DAY_HIGH = "PREVIOUS_DAY_HIGH"
    PREVIOUS_DAY_LOW = "PREVIOUS_DAY_LOW"
    PREMARKET_HIGH = "PREMARKET_HIGH"
    PREMARKET_LOW = "PREMARKET_LOW"
    SESSION_HIGH = "SESSION_HIGH"
    SESSION_LOW = "SESSION_LOW"
    SWING_HIGH = "SWING_HIGH"
    SWING_LOW = "SWING_LOW"
    EQUAL_HIGHS = "EQUAL_HIGHS"
    EQUAL_LOWS = "EQUAL_LOWS"


class ZoneStatus(StrEnum):
    OPEN = "OPEN"
    PARTIALLY_MITIGATED = "PARTIALLY_MITIGATED"
    MITIGATED = "MITIGATED"
    INVALIDATED = "INVALIDATED"
    EXPIRED = "EXPIRED"


class IFVGStatus(StrEnum):
    ACTIVE = "ACTIVE"
    RETESTED = "RETESTED"
    CONFIRMED = "CONFIRMED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"


class SetupState(StrEnum):
    WATCH = "WATCH"
    READY = "READY"
    TRIGGERED = "TRIGGERED"
    INVALIDATED = "INVALIDATED"
    COMPLETED = "COMPLETED"


class Outcome(StrEnum):
    OPEN = "OPEN"
    WIN_TP1 = "WIN_TP1"
    WIN_TP2 = "WIN_TP2"
    WIN_TP3 = "WIN_TP3"
    LOSS = "LOSS"
    EXPIRED = "EXPIRED"
    NO_TRIGGER = "NO_TRIGGER"


@dataclass(frozen=True)
class Candle:
    symbol: str
    timeframe: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None

    @property
    def body(self) -> float:
        return abs(self.close - self.open)

    @property
    def range(self) -> float:
        return self.high - self.low


@dataclass(frozen=True)
class SwingPoint:
    symbol: str
    timeframe: str
    timestamp: datetime
    price: float
    index: int
    kind: str


@dataclass
class LiquidityLevel:
    symbol: str
    timeframe: str
    type: LiquidityType
    price: float
    created_at: datetime
    strength: float
    id: UUID = field(default_factory=uuid4)
    active: bool = True
    swept_at: datetime | None = None


@dataclass
class LiquiditySweep:
    liquidity_level_id: UUID
    direction: Direction
    sweep_price: float
    sweep_time: datetime
    rejection_time: datetime
    penetration_ticks: float
    id: UUID = field(default_factory=uuid4)


@dataclass
class Displacement:
    symbol: str
    timeframe: str
    timestamp: datetime
    direction: Direction
    body_atr: float
    range_atr: float
    body_ratio: float
    close_location: float


@dataclass
class FVG:
    symbol: str
    timeframe: str
    direction: Direction
    lower_price: float
    upper_price: float
    midpoint: float
    created_at: datetime
    origin_bar_index: int
    size_ticks: float
    size_atr: float
    id: UUID = field(default_factory=uuid4)
    status: ZoneStatus = ZoneStatus.OPEN
    mitigation_pct: float = 0.0
    invalidated_at: datetime | None = None


@dataclass
class IFVG:
    source_fvg_id: UUID
    symbol: str
    timeframe: str
    direction: Direction
    lower_price: float
    upper_price: float
    midpoint: float
    created_at: datetime
    invalidated_at: datetime
    origin_bar_index: int
    id: UUID = field(default_factory=uuid4)
    first_retest_at: datetime | None = None
    retest_count: int = 0
    status: IFVGStatus = IFVGStatus.ACTIVE


@dataclass(frozen=True)
class MarketStructureShift:
    symbol: str
    timeframe: str
    direction: Direction
    broken_level: float
    broken_time: datetime
    swing_time: datetime


@dataclass(frozen=True)
class ScoreReason:
    type: str
    score: int
    detail: str


@dataclass
class Setup:
    symbol: str
    direction: Direction
    state: SetupState
    created_at: datetime
    ifvg_id: UUID
    score: int
    reasons: list[ScoreReason]
    entry: float
    stop: float
    targets: list[float]
    rr: float
    liquidity_type: LiquidityType | None
    htf_bias: str
    config_hash: str
    strategy_version: str
    id: UUID = field(default_factory=uuid4)
    outcome: Outcome = Outcome.OPEN
    mfe: float = 0.0
    mae: float = 0.0
    # Trade simulation (outcome tracking): the setup only becomes a trade once price
    # trades at the entry after the alert.
    filled_at: datetime | None = None
    exit_at: datetime | None = None
    exit_price: float | None = None
    realized_r: float | None = None
    net_r: float | None = None
    ambiguous: bool = False
    bars_waiting: int = 0
    bars_held: int = 0
    # "limit": wait for price to trade at entry; "market": filled at the confirmation close.
    entry_type: str = "limit"
    # Outcome tracking starts with the first candle after this time (the confirmation
    # candle itself closed at the entry, so its range happened before the trade).
    track_after: datetime | None = None
    # IFVG midpoint, kept when the entry is the confirmation close (spec §40).
    zone_entry: float | None = None


@dataclass(frozen=True)
class StrategyEvent:
    type: str
    timestamp: datetime
    symbol: str
    key: str
    payload: dict
