"""Distributed tracing with OpenTelemetry: follow ONE request across services and see where the time went.

Concepts: a TRACE = one request's whole journey; it is a tree of SPANS (one unit of work: an HTTP handler, a DB
query, a call to another service). Each span has start/end, attributes, status. Context propagation: the caller
puts a `traceparent` header on the outgoing call; the callee extracts it so its spans join the SAME trace.

Here two "services" (api -> payments) talk through plain dicts as fake HTTP headers, and spans are collected by an
in-memory exporter, so no collector/Jaeger is needed. Real: OTLP exporter -> OpenTelemetry Collector -> Tempo/Jaeger.

Needs: pip install opentelemetry-sdk      Run:  python distributed-tracing.py
"""

import time

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import Status, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

exporter = InMemorySpanExporter()
provider = TracerProvider(resource=Resource.create({"service.name": "demo"}))
provider.add_span_processor(SimpleSpanProcessor(exporter))        # real: BatchSpanProcessor + OTLPSpanExporter
trace.set_tracer_provider(provider)
propagator = TraceContextTextMapPropagator()

api_tracer = trace.get_tracer("api")
pay_tracer = trace.get_tracer("payments")


def payments_service(headers: dict, fail: bool) -> int:
    ctx = propagator.extract(headers)                            # JOIN the caller's trace
    with pay_tracer.start_as_current_span("POST /charge", context=ctx, kind=trace.SpanKind.SERVER) as span:
        span.set_attribute("payment.amount", 42.5)
        with pay_tracer.start_as_current_span("SELECT customer") as db:
            db.set_attribute("db.system", "postgresql")
            time.sleep(0.01)
        with pay_tracer.start_as_current_span("call card-network") as ext:
            time.sleep(0.04)                                     # the slow part: tracing shows it immediately
            if fail:
                err = ConnectionError("network timeout")
                ext.record_exception(err)
                ext.set_status(Status(StatusCode.ERROR, str(err)))
                span.set_status(Status(StatusCode.ERROR))
                return 502
        return 200


def api_service(fail: bool = False) -> str:
    with api_tracer.start_as_current_span("POST /checkout", kind=trace.SpanKind.SERVER) as span:
        span.set_attribute("user.id", "user-42")                 # ids are fine; no PII
        with api_tracer.start_as_current_span("validate cart"):
            time.sleep(0.005)
        with api_tracer.start_as_current_span("HTTP POST payments", kind=trace.SpanKind.CLIENT):
            headers: dict = {}
            propagator.inject(headers)                           # adds the `traceparent` header
            span.set_attribute("traceparent", headers["traceparent"])
            status = payments_service(headers, fail)
        return f"{status}"


def print_trace(spans):
    by_id = {s.context.span_id: s for s in spans}
    root = next(s for s in spans if s.parent is None)

    def depth(s):
        d = 0
        while s.parent is not None and s.parent.span_id in by_id:
            s, d = by_id[s.parent.span_id], d + 1
        return d

    print(f"   trace_id={format(root.context.trace_id, '032x')[:12]}...  ({len(spans)} spans)")
    for s in sorted(spans, key=lambda s: (s.start_time, depth(s))):          # depth breaks ties on coarse clocks
        ms = (s.end_time - s.start_time) / 1e6
        flag = "  <-- ERROR" if s.status.status_code == StatusCode.ERROR else ""
        print(f"   {'  ' * depth(s)}{s.name:22} {ms:6.1f} ms  [{s.instrumentation_scope.name}]{flag}")


if __name__ == "__main__":
    print("1. a healthy checkout across two services (ONE trace id):")
    api_service()
    spans = exporter.get_finished_spans()
    print_trace(spans)
    print("   same trace across services:", len({s.context.trace_id for s in spans}) == 1)

    exporter.clear()
    print("\n2. a failing one: the error span shows exactly WHERE:")
    api_service(fail=True)
    print_trace(exporter.get_finished_spans())

    print("""
In a real FastAPI app you rarely write spans by hand: install auto-instrumentation and set env vars:
  pip install opentelemetry-distro opentelemetry-exporter-otlp
  opentelemetry-bootstrap -a install      (adds FastAPI, requests/httpx, SQLAlchemy, Redis, Celery instrumentors)
  OTEL_SERVICE_NAME=api OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4317 opentelemetry-instrument uvicorn app:app
Add manual spans only around business steps. Put the trace id in your JSON logs to jump from a log line to a trace.
Rules: propagate context across EVERY hop (HTTP, queues: put traceparent in the message) | sample in production
(e.g. 5-10%, or tail-based: keep all errors/slow) | low-cardinality span names ("GET /users/{id}") | no secrets or PII in
attributes | metrics tell you THAT it's slow, traces tell you WHERE.""")
