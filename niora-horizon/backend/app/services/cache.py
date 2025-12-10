import os
import json
import redis.asyncio as redis
from typing import Optional, Any

class RedisService:
    def __init__(self):
        self.redis_url = os.getenv("REDIS_URL", "redis://redis:6379/0")
        self.redis = redis.from_url(self.redis_url, encoding="utf-8", decode_responses=True)
        self.default_ttl = 3600 # 1 Hour

    async def get(self, key: str) -> Optional[Any]:
        val = await self.redis.get(key)
        return json.loads(val) if val else None

    async def set(self, key: str, value: Any, ttl: int = None):
        if ttl is None:
            ttl = self.default_ttl
        await self.redis.set(key, json.dumps(value), ex=ttl)

    async def invalidate_prefix(self, prefix: str):
        """Clears all cache for a specific facility or SKU"""
        keys = await self.redis.keys(f"{prefix}*")
        if keys:
            await self.redis.delete(*keys)

cache_service = RedisService()