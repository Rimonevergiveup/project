"""
Redis cache connection helper adapter.
"""
from typing import Any
import redis
from app.config import get_settings

settings = get_settings()

class RedisClient:
    """
    Wrapper around redis connection pool.
    """
    def __init__(self) -> None:
        self.connection_pool = redis.ConnectionPool(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            password=settings.REDIS_PASSWORD,
            db=settings.REDIS_DB,
            decode_responses=True
        )

    def get_client(self) -> redis.Redis:
        """
        Returns a Redis client instance from the pool.
        """
        return redis.Redis(connection_pool=self.connection_pool)


redis_client = RedisClient()
