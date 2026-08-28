from pathlib import Path


def download_ohlcv_1m_csv(
    symbol: str,
    start: str,
    end: str,
    output: str | Path,
    dataset: str = "GLBX.MDP3",
    stype_in: str = "continuous",
) -> Path:
    try:
        import databento as db
    except ImportError as exc:
        raise RuntimeError("Install databento first: python -m pip install databento") from exc

    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    client = db.Historical()
    data = client.timeseries.get_range(
        dataset=dataset,
        schema="ohlcv-1m",
        symbols=symbol,
        stype_in=stype_in,
        start=start,
        end=end,
    )
    frame = data.to_df().reset_index()
    timestamp_col = "ts_event" if "ts_event" in frame.columns else frame.columns[0]
    frame = frame.rename(columns={timestamp_col: "timestamp"})
    output_frame = frame[["timestamp", "open", "high", "low", "close", "volume"]].copy()
    output_frame["timestamp"] = output_frame["timestamp"].dt.tz_convert("UTC").dt.strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    output_frame.to_csv(path, index=False)
    return path
