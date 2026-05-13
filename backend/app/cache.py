from __future__ import annotations

import json
from typing import Any

import redis

from app.config import Settings


class CacheClient:
    def __init__(self, settings: Settings) -> None:
        self._client = redis.Redis.from_url(settings.redis_url, decode_responses=True)

    def get_json(self, key: str) -> Any | None:
        try:
            raw = self._client.get(key)
            return json.loads(raw) if raw else None
        except Exception:
            return None

    def set_json(self, key: str, value: Any, ttl_seconds: int = 5) -> None:
        try:
            self._client.setex(key, ttl_seconds, json.dumps(value, ensure_ascii=False))
        except Exception:
            return


def cached(settings: Settings, key: str, builder, ttl_seconds: int = 5):
    client = CacheClient(settings)
    payload = client.get_json(key)
    if payload is not None:
        return payload
    payload = builder()
    client.set_json(key, payload, ttl_seconds=ttl_seconds)
    return payload
