"""Contract-roll detection and additive back-adjustment for continuous futures data.

A continuous symbol such as NQ.v.0 switches contract at each roll, so its raw prices jump by the
calendar spread. The gap is measured by asking for the new contract (by instrument_id) during the
minutes before the roll, while the continuous series still holds the old one, and comparing closes
minute by minute. Every bar before a roll is then shifted by the sum of the later gaps, so price
differences are true contract moves and the latest contract keeps its real prices.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Iterable

import pandas as pd

from app.market_data.databento_provider import DEFAULT_DATASET, SCHEMA, _client

TICK = 0.25


@dataclass(frozen=True)
class Roll:
    at: pd.Timestamp          # first bar of the new contract (UTC)
    old_id: int
    new_id: int
    gap: float | None = None  # new contract price minus old contract price, in points
    method: str = ""          # "spread" (overlapping minutes) or "jump" (close-to-open fallback)
    samples: int = 0          # overlapping minutes used for the spread


def front_contract(dbn_paths: Iterable[str | Path]) -> pd.DataFrame:
    """instrument_id, open and close of the continuous series, indexed by UTC bar time."""
    import databento as db

    frames = [
        db.DBNStore.from_file(str(p)).to_df(price_type="float")[["instrument_id", "open", "close"]]
        for p in dbn_paths
    ]
    df = pd.concat(frames).sort_index()
    return df[~df.index.duplicated(keep="last")]


def find_rolls(front: pd.DataFrame) -> list[Roll]:
    ids = front.instrument_id
    changed = ids.ne(ids.shift()) & ids.shift().notna()
    previous = ids.shift()
    return [Roll(at=t, old_id=int(previous[t]), new_id=int(ids[t])) for t in front.index[changed]]


def _window(roll: Roll, minutes: int) -> dict:
    return dict(
        dataset=DEFAULT_DATASET,
        schema=SCHEMA,
        symbols=[str(roll.new_id)],
        stype_in="instrument_id",
        start=(roll.at - pd.Timedelta(minutes=minutes)).isoformat(),
        end=roll.at.isoformat(),
    )


def estimate_cost(rolls: list[Roll], minutes: int = 60, api_key: str | None = None) -> float:
    """Total cost of the new-contract windows. Metadata calls are free."""
    client = _client(api_key)
    return sum(float(client.metadata.get_cost(**_window(r, minutes))) for r in rolls)


def fetch_next_contract(rolls: list[Roll], minutes: int = 60, api_key: str | None = None) -> pd.DataFrame:
    """Closes of each roll's new contract during the window before the roll (billed download)."""
    client = _client(api_key)
    frames = []
    for roll in rolls:
        data = client.timeseries.get_range(**_window(roll, minutes))
        df = data.to_df(price_type="float")
        if len(df):
            frames.append(df[["instrument_id", "close"]])
    if not frames:
        return pd.DataFrame(columns=["instrument_id", "close"])
    return pd.concat(frames).sort_index()


def measure_gaps(front: pd.DataFrame, nxt: pd.DataFrame, rolls: list[Roll], minutes: int = 60) -> list[Roll]:
    out = []
    for roll in rolls:
        start = roll.at - pd.Timedelta(minutes=minutes)
        old = front[(front.index >= start) & (front.index < roll.at) & (front.instrument_id == roll.old_id)]
        new = nxt[(nxt.index >= start) & (nxt.index < roll.at) & (nxt.instrument_id == roll.new_id)]
        common = old.index.intersection(new.index)
        if len(common):
            spread = (new.close.loc[common] - old.close.loc[common]).median()
            out.append(replace(roll, gap=round(spread / TICK) * TICK, method="spread", samples=len(common)))
        else:
            before = front[(front.index < roll.at) & (front.instrument_id == roll.old_id)].close
            after = front.loc[roll.at, "open"]
            gap = float(after - before.iloc[-1]) if len(before) else 0.0
            out.append(replace(roll, gap=gap, method="jump", samples=0))
    return out


def unmeasured(found: list[Roll], known: list[Roll]) -> list[Roll]:
    """Rolls in `found` that have no measured gap in `known`."""
    seen = {r.at for r in known}
    return [r for r in found if r.at not in seen]


def merge_rolls(known: list[Roll], new: list[Roll]) -> list[Roll]:
    by_time = {r.at: r for r in known}
    by_time.update({r.at: r for r in new})
    return [by_time[t] for t in sorted(by_time)]


def save_rolls(rolls: list[Roll], path: str | Path) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["at", "old_id", "new_id", "gap", "method", "samples"])
        for r in rolls:
            w.writerow([r.at.isoformat(), r.old_id, r.new_id, r.gap, r.method, r.samples])


def load_rolls(path: str | Path) -> list[Roll]:
    df = pd.read_csv(path)
    return [
        Roll(at=pd.Timestamp(r.at), old_id=int(r.old_id), new_id=int(r.new_id), gap=float(r.gap),
             method=str(r.method), samples=int(r.samples))
        for r in df.itertuples()
    ]


def adjust_frame(df: pd.DataFrame, rolls: list[Roll]) -> tuple[pd.DataFrame, int]:
    """Copy of a timestamp/OHLCV frame with every bar shifted by the sum of the gaps of all later rolls."""
    out = df.copy()
    ts = pd.to_datetime(out.timestamp, utc=True)
    offset = pd.Series(0.0, index=out.index)
    for roll in rolls:
        offset[ts < roll.at] += roll.gap
    for col in ("open", "high", "low", "close"):
        out[col] = out[col] + offset
    return out, int((offset != 0).sum())


def back_adjust(csv_in: str | Path, csv_out: str | Path, rolls: list[Roll]) -> int:
    """Write csv_in with every bar shifted by the sum of the gaps of all later rolls."""
    out, shifted = adjust_frame(pd.read_csv(csv_in), rolls)
    out.to_csv(csv_out, index=False)
    return shifted
