"""In-memory Prometheus metrics collector and middleware."""

import time
from collections import defaultdict
from threading import Lock

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware


class MetricsRegistry:
    """Thread-safe lightweight metrics store formatted for Prometheus scraping."""

    def __init__(self) -> None:
        self._lock = Lock()
        self.http_requests_total: dict[tuple[str, str, int], int] = defaultdict(int)
        self.http_duration_sum: dict[tuple[str, str], float] = defaultdict(float)
        self.llm_calls_total: dict[str, int] = defaultdict(int)
        self.llm_tokens_total: dict[str, int] = defaultdict(int)

    def record_http(self, method: str, path: str, status_code: int, duration_s: float) -> None:
        with self._lock:
            self.http_requests_total[(method, path, status_code)] += 1
            self.http_duration_sum[(method, path)] += duration_s

    def record_llm(self, provider: str, tokens: int) -> None:
        with self._lock:
            self.llm_calls_total[provider] += 1
            self.llm_tokens_total[provider] += max(0, tokens)

    def render_prometheus(self) -> str:
        lines = [
            "# HELP http_requests_total Total HTTP requests handled by FastAPI",
            "# TYPE http_requests_total counter",
        ]
        with self._lock:
            for (method, path, code), count in sorted(self.http_requests_total.items()):
                lines.append(
                    f'http_requests_total{{method="{method}",path="{path}",status="{code}"}} {count}'
                )
            lines.extend(
                [
                    "# HELP http_request_duration_seconds_sum Cumulative HTTP request duration",
                    "# TYPE http_request_duration_seconds_sum counter",
                ]
            )
            for (method, path), dur in sorted(self.http_duration_sum.items()):
                lines.append(
                    f'http_request_duration_seconds_sum{{method="{method}",path="{path}"}} {dur:.6f}'
                )
            lines.extend(
                [
                    "# HELP llm_tokens_total Total LLM tokens processed by provider",
                    "# TYPE llm_tokens_total counter",
                ]
            )
            for provider, tokens in sorted(self.llm_tokens_total.items()):
                lines.append(f'llm_tokens_total{{provider="{provider}"}} {tokens}')
        return "\n".join(lines) + "\n"


metrics_registry = MetricsRegistry()


class MetricsMiddleware(BaseHTTPMiddleware):
    """Records HTTP request counts and latency per route template."""

    async def dispatch(self, request: Request, call_next) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        duration = time.perf_counter() - start
        route = request.scope.get("route")
        path_label = route.path if route and hasattr(route, "path") else request.url.path
        metrics_registry.record_http(request.method, path_label, response.status_code, duration)
        return response
