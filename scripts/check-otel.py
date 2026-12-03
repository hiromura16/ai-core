"""Smoke test usage-only telemetry and verify that private labels are dropped."""

import json
from time import sleep, time_ns
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener


opener = build_opener(ProxyHandler({}))
prefix = "http://127.0.0.1"


def push_fixture() -> None:
    now = time_ns()
    points = [{
        "startTimeUnixNano": str(now - 1_000_000_000),
        "timeUnixNano": str(now),
        "asInt": "12",
        "attributes": [
            {"key": "model", "value": {"stringValue": "synthetic-observability-fixture"}},
            {"key": "user.email", "value": {"stringValue": "private-marker@example.invalid"}},
            {"key": "workspace.path", "value": {"stringValue": "private-marker/path"}},
        ],
    }]
    fixture = {"resourceMetrics": [{
        "resource": {"attributes": [{"key": "host.name", "value": {"stringValue": "private-marker"}}]},
        "scopeMetrics": [{
            "scope": {"name": "synthetic-lab"},
            "metrics": [
                {"name": name, "sum": {"dataPoints": points, "aggregationTemporality": 2, "isMonotonic": True}}
                for name in ("codex.turn.token_usage", "claude_code.token.usage", "fixture.private.metric")
            ],
        }],
    }]}
    request = Request(
        f"{prefix}:18888/v1/metrics",
        data=json.dumps(fixture).encode(),
        headers={"Content-Type": "application/json"},
    )
    with opener.open(request, timeout=3) as response:
        if json.load(response).get("partialSuccess", {}).get("rejectedDataPoints", 0):
            raise RuntimeError("The collector rejected the synthetic telemetry.")


for attempt in range(25):
    try:
        push_fixture()
        with opener.open(f"{prefix}:18889/metrics", timeout=3) as response:
            metrics = response.read().decode()
        if "codex_turn_token_usage" in metrics and "claude_code_token_usage" in metrics:
            break
    except (URLError, TimeoutError):
        pass
    sleep(1)
else:
    raise SystemExit("The collector did not publish both usage metrics.")

if any(item in metrics for item in ("private-marker", "fixture_private_metric", "user_email", "workspace_path")):
    raise SystemExit("Unexpected metric or private label reached Prometheus.")
print("Codex and Claude Code fixture metrics arrived with private labels removed.")
