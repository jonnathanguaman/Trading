from datetime import datetime, timedelta


class AlertDeduplicator:
    def __init__(self, cooldown_minutes: int = 5) -> None:
        self.cooldown = timedelta(minutes=cooldown_minutes)
        self.sent: dict[str, datetime] = {}

    def should_send(self, key: str, now: datetime) -> bool:
        previous = self.sent.get(key)
        if previous and now - previous < self.cooldown:
            return False
        self.sent[key] = now
        return True
