from decimal import Decimal

STRATEGY_VERSION = "3.0.0"
NY_TIMEZONE = "America/New_York"
UTC_TIMEZONE = "UTC"

DEFAULT_SYMBOLS = {
    "NQ": {"tick_size": Decimal("0.25"), "point_value": Decimal("20.0")},
    "MNQ": {"tick_size": Decimal("0.25"), "point_value": Decimal("2.0")},
}
