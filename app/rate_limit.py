import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class InMemoryRateLimiter(BaseHTTPMiddleware):
    def __init__(self, app, limit: int, window_seconds: int = 60):
        super().__init__(app)
        self.limit = limit
        self.window_seconds = window_seconds
        self.requests: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        if request.url.path in {"/health", "/openapi.json", "/docs", "/redoc"}:
            return await call_next(request)

        key = request.client.host if request.client else "unknown"
        now = time.monotonic()
        timestamps = self.requests[key]
        while timestamps and now - timestamps[0] >= self.window_seconds:
            timestamps.popleft()
        if len(timestamps) >= self.limit:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded; retry shortly."},
                headers={"Retry-After": str(self.window_seconds)},
            )
        timestamps.append(now)
        return await call_next(request)
