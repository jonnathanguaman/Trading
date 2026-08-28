import httpx

from app.alerts.templates import render_setup_alert
from app.strategy.entities import Setup


class TelegramNotifier:
    def __init__(self, token: str, chat_id: str, enabled: bool = False) -> None:
        self.token = token
        self.chat_id = chat_id
        self.enabled = enabled

    async def send_setup(self, setup: Setup) -> None:
        if not self.enabled:
            return
        if not self.token or not self.chat_id:
            raise ValueError("Telegram token and chat id are required when enabled")
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(url, json={"chat_id": self.chat_id, "text": render_setup_alert(setup)})
