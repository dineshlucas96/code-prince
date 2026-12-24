"""Small JSON key/value store with expiry: Redis in production, in-process memory for local development."""
import json
import threading
import time

from . import config


class MemoryCache:
    def __init__(self):
        self._data: dict[str, tuple[float, str]] = {}
        self._lock = threading.Lock()

    def get(self, key: str):
        with self._lock:
            item = self._data.get(key)
            if not item or item[0] < time.time():
                self._data.pop(key, None)
                return None
            return json.loads(item[1])

    def put(self, key: str, value, ttl: int) -> None:
        with self._lock:
            self._data[key] = (time.time() + ttl, json.dumps(value))

    def forget(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)

    def hit(self, key: str, ttl: int) -> int:
        """Increment a counter that expires `ttl` seconds after its first hit."""
        with self._lock:
            expires, raw = self._data.get(key, (0, "0"))
            if expires < time.time():
                expires, raw = time.time() + ttl, "0"
            count = int(raw) + 1
            self._data[key] = (expires, str(count))
            return count

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


class RedisCache:
    def __init__(self):
        import redis
        self._redis = redis.Redis.from_url(config.redis_url(1), decode_responses=True)

    def get(self, key: str):
        raw = self._redis.get("cp:" + key)
        return None if raw is None else json.loads(raw)

    def put(self, key: str, value, ttl: int) -> None:
        self._redis.setex("cp:" + key, ttl, json.dumps(value))

    def forget(self, key: str) -> None:
        self._redis.delete("cp:" + key)

    def hit(self, key: str, ttl: int) -> int:
        pipe = self._redis.pipeline()
        pipe.set("cp:" + key, 0, ex=ttl, nx=True)
        pipe.incr("cp:" + key)
        return pipe.execute()[1]


cache = RedisCache() if config.CACHE_DRIVER == "redis" else MemoryCache()
