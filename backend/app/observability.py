"""Structured logging, Prometheus metrics and the request middleware.

Metric names are the contract for the Grafana dashboard and the SLO rules in
deploy/monitoring/: rename one there too.
"""

import json
import logging
import sys
import time
import uuid
from contextvars import ContextVar

from prometheus_client import Counter, Gauge, Histogram
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

HTTP_REQUESTS = Counter(
    "busplus_http_requests_total",
    "HTTP requests by route template, method and status code.",
    ["method", "route", "status"],
)
HTTP_LATENCY = Histogram(
    "busplus_http_request_duration_seconds",
    "HTTP request latency by route template.",
    ["method", "route"],
    # 0.3 s is the latency SLO threshold, so it must be a bucket boundary.
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.5, 5.0),
)
HTTP_IN_PROGRESS = Gauge("busplus_http_requests_in_progress", "Requests being served.")
DELAY_REPORTS = Counter("busplus_delay_reports_total", "Accepted delay reports.")
REPORTED_DELAY = Histogram(
    "busplus_reported_delay_seconds",
    "Delay values reported by users (negative = early).",
    buckets=(-600, -300, -120, -60, 0, 60, 120, 180, 300, 600, 900, 1800, 3600),
)
AUTH_FAILURES = Counter("busplus_auth_failures_total", "Rejected authentications.", ["reason"])
DB_UP = Gauge("busplus_db_up", "1 if the last readiness check reached the database.")
BUILD_INFO = Gauge("busplus_build_info", "Running version (always 1).", ["version", "environment"])

# Requests that are not user traffic: kept out of the SLIs by the queries.
NON_USER_ROUTES = {"/metrics", "/healthz", "/readyz"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        entry.update(getattr(record, "extra_fields", {}))
        if record.exc_info:
            entry["exc"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


def setup_logging(level: str, as_json: bool) -> None:
    handler = logging.StreamHandler(sys.stdout)
    if as_json:
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    # The middleware below writes one access line per request.
    logging.getLogger("uvicorn.access").disabled = True


access_log = logging.getLogger("busplus.access")


class RequestMetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        token = request_id_var.set(request_id)
        HTTP_IN_PROGRESS.inc()
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["x-request-id"] = request_id
            return response
        finally:
            elapsed = time.perf_counter() - start
            HTTP_IN_PROGRESS.dec()
            route = request.scope.get("route")
            # The template (/delays/stop/{stop_id}) keeps label cardinality bounded.
            template = getattr(route, "path", "unmatched")
            HTTP_REQUESTS.labels(request.method, template, str(status)).inc()
            HTTP_LATENCY.labels(request.method, template).observe(elapsed)
            if template not in NON_USER_ROUTES:
                access_log.info(
                    "request",
                    extra={
                        "extra_fields": {
                            "method": request.method,
                            "path": request.url.path,
                            "route": template,
                            "status": status,
                            "duration_ms": round(elapsed * 1000, 1),
                        }
                    },
                )
            request_id_var.reset(token)
