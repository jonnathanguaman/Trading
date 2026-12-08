"""Effect of dropping setups created in a New York time window (default 08:00-09:30, around 08:30 news).

    python scripts/research/time_filter.py <dir> <prefix> <years> [<start HH:MM> <end HH:MM>]

<years> is a comma list such as 2015,2016,2017. Reads <dir>/<prefix><variant>_<year>.csv for the
variants V0_all and C2_confirm_mid. Prints, per exit: all trades, trades inside the window, trades
outside it (t = mean / se), the outside-minus-inside difference with its t, and the result when the
Asia window (18:00-24:00) is dropped as well.
"""
import sys

import numpy as np
import pandas as pd

VARIANTS = ("V0_all", "C2_confirm_mid")


def _stats(r: pd.Series):
    se = r.std(ddof=1) / np.sqrt(len(r)) if len(r) > 1 else float("nan")
    return len(r), r.mean(), se


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def main(directory: str, prefix: str, years: str, start: str = "08:00", end: str = "09:30") -> None:
    ys = [int(y) for y in years.split(",")]
    lo, hi = _minutes(start), _minutes(end)
    for v in VARIANTS:
        s = pd.concat([pd.read_csv(f"{directory}/{prefix}{v}_{y}.csv") for y in ys], ignore_index=True)
        s = s[s.filled == True]  # noqa: E712
        mins = s.ny_time.map(_minutes)
        inside, asia = (mins >= lo) & (mins < hi), mins >= 18 * 60
        print(f"\n=== {v}  filled={len(s)}  window {start}-{end}")
        for k in (1, 2, 3):
            r = s[f"net_r_tp{k}"]
            na, ma, sa = _stats(r)
            nw, mw, sw = _stats(r[inside])
            nr, mr, sr = _stats(r[~inside])
            nb, mb, sb = _stats(r[~inside & ~asia])
            diff, sed = mr - mw, np.hypot(sw, sr)
            print(f"TP{k} all n={na} {ma:+.3f}±{sa:.3f} | window n={nw} {mw:+.3f}±{sw:.3f} | "
                  f"outside n={nr} {mr:+.3f}±{sr:.3f} (t={mr / sr:+.2f}) | diff {diff:+.3f} (t={diff / sed:+.2f}) | "
                  f"outside & no Asia n={nb} {mb:+.3f}±{sb:.3f}")
        r = s.net_r_tp1
        print("TP1 outside window per year:", " ".join(f"{y}:{r[(s.year == y) & ~inside].mean():+.3f}" for y in ys))


if __name__ == "__main__":
    main(*sys.argv[1:])
