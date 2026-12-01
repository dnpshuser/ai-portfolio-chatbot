from collections import defaultdict
import time
from backend.clients import ServiceContainer


class IPRateLimiter:
    """Enforces 10 req/min burst and 60 req/day cap via Upstash Redis or memory fallback."""

    BURST_LIMIT = 10
    BURST_WINDOW_SEC = 60
    DAILY_LIMIT = 60
    DAILY_WINDOW_SEC = 86400

    def __init__(self, services: ServiceContainer) -> None:
        self.services = services
        self._local_buckets: dict[str, list[float]] = defaultdict(list)

    async def check(self, client_ip: str) -> tuple[bool, int]:
        """Returns (allowed, retry_after_seconds)."""
        if self.services.redis:
            allowed, retry_after = await self._check_redis(client_ip)
            if allowed is not None:
                return allowed, retry_after
        return self._check_memory(client_ip)

    async def _check_redis(self, client_ip: str) -> tuple[bool | None, int]:
        now = int(time.time())
        min_key = f"rl:min:{client_ip}:{now // self.BURST_WINDOW_SEC}"
        day_key = f"rl:day:{client_ip}:{now // self.DAILY_WINDOW_SEC}"

        res = await self.services.redis.pipeline(
            [
                ["INCR", min_key],
                ["EXPIRE", min_key, self.BURST_WINDOW_SEC],
                ["INCR", day_key],
                ["EXPIRE", day_key, self.DAILY_WINDOW_SEC],
            ]
        )
        if not res:
            return None, 0

        min_count, _, day_count, _ = res
        if int(min_count) > self.BURST_LIMIT:
            return False, self.BURST_WINDOW_SEC - (now % self.BURST_WINDOW_SEC)
        if int(day_count) > self.DAILY_LIMIT:
            return False, self.DAILY_WINDOW_SEC - (now % self.DAILY_WINDOW_SEC)
        return True, 0

    def _check_memory(self, client_ip: str) -> tuple[bool, int]:
        now = time.time()
        history = [
            ts for ts in self._local_buckets[client_ip] if now - ts < self.DAILY_WINDOW_SEC
        ]
        recent_min = [ts for ts in history if now - ts < self.BURST_WINDOW_SEC]

        if len(recent_min) >= self.BURST_LIMIT:
            retry = int(self.BURST_WINDOW_SEC - (now - recent_min[0])) + 1
            return False, max(retry, 1)
        if len(history) >= self.DAILY_LIMIT:
            retry = int(self.DAILY_WINDOW_SEC - (now - history[0])) + 1
            return False, max(retry, 1)

        history.append(now)
        self._local_buckets[client_ip] = history
        return True, 0