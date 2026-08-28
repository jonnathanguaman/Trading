from typing import Protocol

from app.strategy.entities import Setup


class Notifier(Protocol):
    async def send_setup(self, setup: Setup) -> None: ...
