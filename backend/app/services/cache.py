import json
from typing import Any

from redis import Redis
from redis.exceptions import RedisError

from app.config import settings


class SessionCache:
    def __init__(self) -> None:
        self.client: Redis | None = None

    def _client(self) -> Redis:
        if self.client is None:
            self.client = Redis.from_url(settings.redis_url, decode_responses=True)
        return self.client

    def get_json(self, key: str) -> dict[str, Any] | None:
        try:
            value = self._client().get(key)
        except RedisError:
            return None
        return json.loads(value) if value else None

    def set_json(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        try:
            self._client().setex(key, ttl_seconds, json.dumps(value))
        except RedisError:
            return


cache = SessionCache()
