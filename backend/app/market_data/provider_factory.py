from app.core.config import RuntimeSettings
from app.market_data.live_provider import LiveProvider


def build_provider(settings: RuntimeSettings):
    if settings.market_data_provider == "live":
        return LiveProvider(settings.market_data_api_key, settings.market_data_api_secret)
    raise ValueError("CSV/replay providers require an explicit dataset path or candle list")
