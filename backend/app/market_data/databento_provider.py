import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DATASET = "GLBX.MDP3"
SCHEMA = "ohlcv-1m"

_REPO_ROOT = Path(__file__).resolve().parents[3]
_ENV_FILES = (Path.cwd() / ".env", _REPO_ROOT / "backend" / ".env", _REPO_ROOT / ".env")


@dataclass(frozen=True)
class DownloadEstimate:
    symbol: str
    start: str
    end: str
    record_count: int
    billable_bytes: int
    cost_usd: float


def resolve_api_key(explicit: str | None = None) -> str:
    """API key from argument, environment, or the first .env file that defines it."""
    if explicit:
        return explicit
    if os.environ.get("DATABENTO_API_KEY"):
        return os.environ["DATABENTO_API_KEY"]
    from dotenv import dotenv_values

    for env_file in _ENV_FILES:
        if env_file.is_file():
            value = dotenv_values(env_file).get("DATABENTO_API_KEY")
            if value:
                return value
    raise RuntimeError(
        "DATABENTO_API_KEY not found. Set it in the environment or in .env (repo root or backend/)."
    )


def _client(api_key: str | None):
    try:
        import databento as db
    except ImportError as exc:
        raise RuntimeError("Install databento first: python -m pip install databento") from exc
    return db.Historical(key=resolve_api_key(api_key))


def estimate_ohlcv_1m(
    symbol: str,
    start: str,
    end: str,
    dataset: str = DEFAULT_DATASET,
    stype_in: str = "continuous",
    api_key: str | None = None,
) -> DownloadEstimate:
    """Ask Databento what the download would cost. Metadata calls are free."""
    client = _client(api_key)
    params = dict(dataset=dataset, schema=SCHEMA, symbols=symbol, stype_in=stype_in, start=start, end=end)
    return DownloadEstimate(
        symbol=symbol,
        start=start,
        end=end,
        record_count=int(client.metadata.get_record_count(**params)),
        billable_bytes=int(client.metadata.get_billable_size(**params)),
        cost_usd=float(client.metadata.get_cost(**params)),
    )


def download_ohlcv_1m_csv(
    symbol: str,
    start: str,
    end: str,
    output: str | Path,
    dataset: str = DEFAULT_DATASET,
    stype_in: str = "continuous",
    api_key: str | None = None,
) -> Path:
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    client = _client(api_key)
    data = client.timeseries.get_range(
        dataset=dataset,
        schema=SCHEMA,
        symbols=symbol,
        stype_in=stype_in,
        start=start,
        end=end,
    )
    # Keep the raw DBN next to the CSV so the data can be re-exported without paying again.
    data.to_file(path.with_suffix(".dbn.zst"))
    frame = data.to_df(price_type="float").reset_index()
    timestamp_col = "ts_event" if "ts_event" in frame.columns else frame.columns[0]
    frame = frame.rename(columns={timestamp_col: "timestamp"})
    output_frame = frame[["timestamp", "open", "high", "low", "close", "volume"]].copy()
    output_frame = output_frame.sort_values("timestamp").drop_duplicates("timestamp", keep="last")
    output_frame["timestamp"] = output_frame["timestamp"].dt.tz_convert("UTC").dt.strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    output_frame.to_csv(path, index=False)
    return path
