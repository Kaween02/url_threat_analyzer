"""Small in-process sliding-window rate limiter.

This protects a single API process. For multi-worker or multi-host deployments,
move the counters to Redis or the reverse proxy.
"""

from collections import defaultdict, deque
from threading import Lock
import time

from fastapi import HTTPException, Request, status

from .config import RATE_LIMIT_ENABLED


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] >= window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                return False
            hits.append(now)
            return True


_limiter = SlidingWindowLimiter()


def rate_limit(name: str, limit: int, window_seconds: int):
    """Return a FastAPI dependency that limits requests per client IP."""

    def dependency(request: Request) -> None:
        if not RATE_LIMIT_ENABLED:
            return
        client = request.client.host if request.client else "unknown"
        if not _limiter.allow(f"{name}:{client}", limit, window_seconds):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait a moment and try again.",
                headers={"Retry-After": str(window_seconds)},
            )

    return dependency
