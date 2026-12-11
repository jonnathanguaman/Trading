from datetime import date

import pandas as pd

from app.backtest.forward_test import last_complete_session
from app.market_data.rolls import Roll, adjust_frame


def test_session_counts_only_after_its_1600_close():
    # 2026-12-09 16:00 New York = 21:00 UTC
    assert last_complete_session(pd.Timestamp("2026-12-09T21:00Z")) == date(2026, 12, 9)
    assert last_complete_session(pd.Timestamp("2026-12-09T20:59Z")) == date(2026, 12, 8)
    # evening session after the close still belongs to the finished day
    assert last_complete_session(pd.Timestamp("2026-12-10T03:00Z")) == date(2026, 12, 9)


def test_adjust_frame_shifts_bars_before_each_roll():
    df = pd.DataFrame({"timestamp": ["2026-12-15T23:59:00Z", "2026-12-16T00:00:00Z"],
                       "open": [100.0, 400.0], "high": [101.0, 401.0], "low": [99.0, 399.0],
                       "close": [100.5, 400.5], "volume": [1, 1]})
    out, shifted = adjust_frame(df, [Roll(pd.Timestamp("2026-12-16", tz="UTC"), 1, 2, gap=300.0)])
    assert shifted == 1
    assert out.close.tolist() == [400.5, 400.5]
    assert df.close.tolist() == [100.5, 400.5]  # input untouched
