"""Net R per filled trade for exported variants, by period and exit target.

    python scripts/research/summarize.py <dir> <prefix> <variant[,variant...]> <period> [<period> ...]

Reads <dir>/<prefix><variant>_<year>.csv (from export_variants.py). A period is "2021-2024" or "2025".
Prints trades, mean net R and its standard error for TP1-TP3, plus the share of setups that filled.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def load(directory: Path, prefix: str, variant: str, years) -> pd.DataFrame:
    frames = [pd.read_csv(p) for y in years if (p := directory / f"{prefix}{variant}_{y}.csv").is_file()]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def period_years(period: str):
    start, _, end = period.partition("-")
    return range(int(start), int(end or start) + 1)


def summarize(directory: str, prefix: str, variants: list[str], periods: list[str]) -> pd.DataFrame:
    rows = []
    for variant in variants:
        for period in periods:
            d = load(Path(directory), prefix, variant, period_years(period))
            if d.empty:
                continue
            filled = d[d.filled == True]  # noqa: E712 - CSV booleans
            row = dict(variant=variant, period=period, setups=len(d), filled=len(filled),
                       fill_rate=len(filled) / len(d))
            for k in (1, 2, 3):
                r = filled[f"net_r_tp{k}"].astype(float)
                row[f"tp{k}"] = r.mean()
                row[f"tp{k}_se"] = r.std(ddof=1) / np.sqrt(len(r)) if len(r) > 1 else np.nan
            rows.append(row)
    return pd.DataFrame(rows)


def to_markdown(df: pd.DataFrame) -> str:
    lines = ["| Variante | Periodo | Setups | Trades | TP1 | TP2 | TP3 |", "|---|---|---|---|---|---|---|"]
    for r in df.itertuples():
        cells = [f"{getattr(r, f'tp{k}'):+.3f} ± {getattr(r, f'tp{k}_se'):.3f}" for k in (1, 2, 3)]
        lines.append(f"| {r.variant} | {r.period} | {r.setups:,} | {r.filled:,} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    directory, prefix, variants, *periods = sys.argv[1:]
    print(to_markdown(summarize(directory, prefix, variants.split(","), periods)))
