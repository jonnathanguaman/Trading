"""Time-ordered setup sequence (spec §23, §28-30).

SHORT: buy-side liquidity swept -> bearish displacement -> bearish MSS -> a bullish FVG
is invalidated into a bearish IFVG -> the IFVG is retested. LONG is the mirror.

Each event is recorded with its setup-timeframe bar index. An IFVG is linked to the
latest same-direction sweep at most `max_bars_sweep_to_ifvg` bars before it, and the MSS
must follow that sweep within `max_bars_after_sweep` bars and before the retest. Only
the events of that chain count for the setup, not any sweep or MSS from hours or days
earlier.
"""

from collections import deque
from dataclasses import dataclass
from uuid import UUID

from app.strategy.entities import Direction, Displacement, LiquiditySweep, LiquidityType, MarketStructureShift


@dataclass(frozen=True)
class SweepLink:
    bar_index: int
    sweep: LiquiditySweep
    liquidity_type: LiquidityType | str | None


@dataclass(frozen=True)
class SequenceMatch:
    sweep: SweepLink | None
    mss: MarketStructureShift | None
    mss_bar_index: int | None
    has_displacement: bool


class SequenceTracker:
    def __init__(self, max_bars_after_sweep: int, max_bars_sweep_to_ifvg: int, horizon_bars: int) -> None:
        self.max_bars_after_sweep = max_bars_after_sweep
        self.max_bars_sweep_to_ifvg = max_bars_sweep_to_ifvg
        # Events older than this many bars can no longer belong to a live chain.
        self.horizon_bars = horizon_bars
        self._sweeps: deque[SweepLink] = deque()
        self._mss: deque[tuple[int, MarketStructureShift]] = deque()
        self._displacements: deque[tuple[int, Displacement]] = deque()
        self._links: dict[UUID, SweepLink | None] = {}

    def add_sweep(self, bar_index: int, sweep: LiquiditySweep, liquidity_type: LiquidityType | str | None) -> None:
        self._sweeps.append(SweepLink(bar_index, sweep, liquidity_type))

    def add_mss(self, bar_index: int, mss: MarketStructureShift) -> None:
        self._mss.append((bar_index, mss))

    def add_displacement(self, bar_index: int, displacement: Displacement) -> None:
        self._displacements.append((bar_index, displacement))

    def link_ifvg(self, ifvg_id: UUID, direction: Direction, bar_index: int) -> SweepLink | None:
        """Bind a new IFVG to the latest same-direction sweep inside the window."""
        link = None
        for candidate in reversed(self._sweeps):
            if candidate.bar_index > bar_index:
                continue
            if bar_index - candidate.bar_index > self.max_bars_sweep_to_ifvg:
                break
            if candidate.sweep.direction == direction:
                link = candidate
                break
        self._links[ifvg_id] = link
        return link

    def match(self, ifvg_id: UUID, direction: Direction, ifvg_bar_index: int, retest_bar_index: int) -> SequenceMatch:
        link = self._links.get(ifvg_id)
        if link is None:
            return SequenceMatch(None, None, None, False)
        last_mss_bar = min(link.bar_index + self.max_bars_after_sweep, retest_bar_index)
        mss_bar, mss = next(
            ((i, m) for i, m in self._mss if link.bar_index <= i <= last_mss_bar and m.direction == direction),
            (None, None),
        )
        has_displacement = any(
            link.bar_index <= i <= ifvg_bar_index and d.direction == direction for i, d in self._displacements
        )
        return SequenceMatch(link, mss, mss_bar, has_displacement)

    def forget(self, ifvg_ids: set[UUID]) -> None:
        for ifvg_id in ifvg_ids:
            self._links.pop(ifvg_id, None)

    def prune(self, current_bar_index: int) -> None:
        cutoff = current_bar_index - self.horizon_bars
        for events in (self._sweeps, self._mss, self._displacements):
            while events and _bar(events[0]) < cutoff:
                events.popleft()


def _bar(event) -> int:
    return event.bar_index if isinstance(event, SweepLink) else event[0]
