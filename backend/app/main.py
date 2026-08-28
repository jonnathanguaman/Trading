from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_backtests import router as backtests_router
from app.api.routes_config import router as config_router
from app.api.routes_health import router as health_router
from app.api.routes_market import router as market_router
from app.api.routes_setups import router as setups_router
from app.api.routes_stats import router as stats_router
from app.core.config import RuntimeSettings
from app.core.logging import configure_logging
from app.db.base import Base
from app.db.models.market import CandleORM
from app.db.models.setup import SetupORM
from app.db.session import engine


def create_app() -> FastAPI:
    settings = RuntimeSettings()
    configure_logging(settings.log_level)
    app = FastAPI(title="NASDAQ IFVG Alerts V3", version="3.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(market_router, prefix="/api/v1")
    app.include_router(setups_router, prefix="/api/v1")
    app.include_router(backtests_router, prefix="/api/v1")
    app.include_router(stats_router, prefix="/api/v1")
    app.include_router(config_router, prefix="/api/v1")

    @app.get("/health")
    async def root_health():
        return {"status": "ok"}

    @app.websocket("/ws/market/{symbol}")
    async def market_ws(websocket: WebSocket, symbol: str):
        await websocket.accept()
        await websocket.send_json({"event": "connected", "symbol": symbol})
        await websocket.close()

    @app.on_event("startup")
    async def create_dev_schema() -> None:
        _ = (CandleORM, SetupORM)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    return app


app = create_app()
