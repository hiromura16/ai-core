"""Export only selected lab timing and result attributes to local Phoenix."""

from functools import cache
import os
from time import time_ns

from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from requests import Session


class LocalSession(Session):
    def post(self, *args, **kwargs):
        kwargs["allow_redirects"] = False
        return super().post(*args, **kwargs)


@cache
def _tracer():
    session = LocalSession()
    session.trust_env = False
    exporter = OTLPSpanExporter(
        endpoint="http://127.0.0.1:18890/v1/traces",
        session=session,
        timeout=3,
        headers={"x-ai-core-lab": "1"},
    )
    provider = TracerProvider(resource=Resource({"service.name": "ai_core_lab"}))
    provider.add_span_processor(BatchSpanProcessor(exporter))
    return provider.get_tracer("ai_core_lab")


def trace_event(operation: str, duration_ms: int, attributes: dict) -> None:
    enabled = os.environ.get("AI_CORE_PHOENIX", os.environ.get("FOUNDATION_AI_PHOENIX"))
    if enabled != "1":
        return
    end = time_ns()
    span = _tracer().start_span(
        operation,
        start_time=end - duration_ms * 1_000_000,
        attributes={"openinference.span.kind": "CHAIN", **attributes},
    )
    span.end(end_time=end)
