"""Prometheus-format health and performance measurements on loopback."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from lab.audit import performance
from lab.local_model import NoRedirect


HEALTH_URLS = {
    "litellm": "http://127.0.0.1:18882/health/liveliness",
    "open_webui": "http://127.0.0.1:18881/health",
    "n8n": "http://127.0.0.1:18878/healthz/readiness",
    "dify": "http://127.0.0.1:18880/console/api/setup",
}
METRICS = {
    "requests": ("foundation_ai_lab_requests_total", "counter"),
    "errors": ("foundation_ai_lab_errors_total", "counter"),
    "blocked": ("foundation_ai_lab_blocked_total", "counter"),
    "tokens": ("foundation_ai_lab_tokens_total", "counter"),
    "p50_ms": ("foundation_ai_lab_latency_p50_seconds", "gauge"),
    "p95_ms": ("foundation_ai_lab_latency_p95_seconds", "gauge"),
}


def render_metrics() -> str:
    report = performance()
    lines = []
    for field, (metric, kind) in METRICS.items():
        lines.append(f"# TYPE {metric} {kind}")
        for item in report:
            if field in item:
                value = item[field] / 1000 if field.endswith("_ms") else item[field]
                lines.append(f'{metric}{{operation="{item["operation"]}"}} {value}')
    lines.append("# TYPE foundation_ai_service_up gauge")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    for service, url in HEALTH_URLS.items():
        try:
            with opener.open(url, timeout=2) as response:
                healthy = int(response.status == 200)
        except (URLError, TimeoutError):
            healthy = 0
        lines.append(f'foundation_ai_service_up{{service="{service}"}} {healthy}')
    return "\n".join(lines) + "\n"


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404)
            return
        payload = render_metrics().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, _format, *_args):
        pass


def serve(port: int) -> None:
    with ThreadingHTTPServer(("127.0.0.1", port), MetricsHandler) as server:
        server.serve_forever()
