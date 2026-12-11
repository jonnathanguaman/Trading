import pandas as pd

from app.market_data.rolls import Roll, back_adjust, find_rolls, measure_gaps, merge_rolls, unmeasured


def _front(rows):
    idx = pd.to_datetime([r[0] for r in rows], utc=True)
    return pd.DataFrame({"instrument_id": [r[1] for r in rows], "open": [r[2] for r in rows],
                         "close": [r[2] for r in rows]}, index=idx)


def test_find_rolls_and_spread_gap():
    front = _front([("2021-03-16T23:58Z", 1, 100.0), ("2021-03-16T23:59Z", 1, 101.0),
                    ("2021-03-17T00:00Z", 2, 160.0)])
    rolls = find_rolls(front)
    assert [(r.old_id, r.new_id) for r in rolls] == [(1, 2)]
    nxt = pd.DataFrame({"instrument_id": [2, 2], "close": [150.0, 151.25]},
                       index=pd.to_datetime(["2021-03-16T23:58Z", "2021-03-16T23:59Z"], utc=True))
    (roll,) = measure_gaps(front, nxt, rolls)
    assert roll.method == "spread" and roll.samples == 2
    assert roll.gap == 50.0  # median(50, 50.25) = 50.125 -> nearest tick


def test_gap_falls_back_to_jump_without_overlap():
    front = _front([("2021-03-16T23:59Z", 1, 100.0), ("2021-03-17T00:00Z", 2, 160.0)])
    empty = pd.DataFrame(columns=["instrument_id", "close"], index=pd.DatetimeIndex([], tz="UTC"))
    (roll,) = measure_gaps(front, empty, find_rolls(front))
    assert roll.method == "jump" and roll.gap == 60.0


def test_back_adjust_adds_later_gaps(tmp_path):
    src, dst = tmp_path / "in.csv", tmp_path / "out.csv"
    pd.DataFrame({"timestamp": ["2021-01-01T00:00:00Z", "2021-06-01T00:00:00Z", "2021-12-01T00:00:00Z"],
                  "open": [10.0] * 3, "high": [11.0] * 3, "low": [9.0] * 3, "close": [10.5] * 3,
                  "volume": [1] * 3}).to_csv(src, index=False)
    rolls = [Roll(pd.Timestamp("2021-03-17", tz="UTC"), 1, 2, gap=5.0),
             Roll(pd.Timestamp("2021-09-15", tz="UTC"), 2, 3, gap=-2.0)]
    assert back_adjust(src, dst, rolls) == 2
    out = pd.read_csv(dst)
    assert out.close.tolist() == [13.5, 8.5, 10.5]
    assert out.high.tolist() == [14.0, 9.0, 11.0]
    assert out.volume.tolist() == [1, 1, 1]


def test_only_unmeasured_rolls_are_fetched_and_merge_keeps_order():
    a = Roll(pd.Timestamp("2015-03-16", tz="UTC"), 1, 2, gap=-6.5)
    b = Roll(pd.Timestamp("2012-03-12", tz="UTC"), 0, 1)
    found = [b, Roll(a.at, 1, 2)]
    assert unmeasured(found, [a]) == [b]
    merged = merge_rolls([a], [Roll(b.at, 0, 1, gap=3.0)])
    assert [r.at for r in merged] == [b.at, a.at] and merged[1].gap == -6.5
