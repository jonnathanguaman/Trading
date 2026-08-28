from fastapi import APIRouter, Depends

from app.api.deps import get_config
from app.core.config import StrategyConfig

router = APIRouter()


@router.get("/config")
async def read_config(config: StrategyConfig = Depends(get_config)):
    return config.model_dump(mode="json") | {"config_hash": config.config_hash()}


@router.put("/config")
async def validate_config(config: StrategyConfig):
    return config.model_dump(mode="json") | {"config_hash": config.config_hash()}
