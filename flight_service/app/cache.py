import logging
import os

import redis

logger = logging.getLogger(__name__)
TTL = 300

_redis = None


def _client():
    global _redis
    if _redis is None:
        _redis = redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"))
    return _redis


def get_flight(flight_id: str):
    data = _client().get(f"flight:{flight_id}")
    if data:
        logger.info("cache hit flight:%s", flight_id)
        return data
    logger.info("cache miss flight:%s", flight_id)
    return None


def set_flight(flight_id: str, data: bytes):
    _client().setex(f"flight:{flight_id}", TTL, data)


def get_search(origin: str, destination: str, date: str):
    key = f"search:{origin}:{destination}:{date}"
    data = _client().get(key)
    if data:
        logger.info("cache hit %s", key)
        return data
    logger.info("cache miss %s", key)
    return None


def set_search(origin: str, destination: str, date: str, data: bytes):
    key = f"search:{origin}:{destination}:{date}"
    _client().setex(key, TTL, data)


def invalidate_flight(flight_id: str):
    _client().delete(f"flight:{flight_id}")


def invalidate_search_keys():
    r = _client()
    for key in r.scan_iter("search:*"):
        r.delete(key)
