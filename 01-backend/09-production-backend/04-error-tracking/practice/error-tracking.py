"""Error tracking with Sentry: know about errors before users tell you.

Logs are for reading one request; error tracking GROUPS the same error across thousands of requests, shows the
stack trace with context (user, release, breadcrumbs), and alerts on NEW or regressed issues.
This demo installs a fake transport so events are captured locally: no Sentry account or network needed.
Real:  sentry_sdk.init(dsn=os.environ["SENTRY_DSN"], ...)   (DSN is a secret-ish config value, keep it in env)

Needs: pip install sentry-sdk      Run:  python error-tracking.py
"""

import sentry_sdk
from sentry_sdk.transport import Transport

CAPTURED: list[dict] = []


class FakeTransport(Transport):
    def capture_envelope(self, envelope):
        event = envelope.get_event()
        if event:
            CAPTURED.append(event)


def before_send(event, hint):
    """Last chance to scrub data or drop noise BEFORE it leaves your servers."""
    req = event.get("request", {})
    if "headers" in req:
        req["headers"] = {k: v for k, v in req["headers"].items() if k.lower() not in ("authorization", "cookie")}
    exc = (hint.get("exc_info") or [None, None])[1]
    if isinstance(exc, (KeyboardInterrupt, ConnectionResetError)):          # expected noise: don't alert
        return None
    return event


sentry_sdk.init(
    dsn="https://publickey@o0.ingest.sentry.io/0",       # fake DSN; transport below swallows everything
    transport=FakeTransport,
    release="myapp@1.4.2",                                # tie errors to a deploy -> "introduced in 1.4.2"
    environment="production",                             # separate prod/staging
    traces_sample_rate=0.1,                               # sample performance traces (100% is expensive)
    before_send=before_send,
)


def charge(order_id: int):
    sentry_sdk.add_breadcrumb(category="payment", message=f"charging order {order_id}", level="info")
    raise ValueError("card declined")


if __name__ == "__main__":
    print("1. capture an exception with context:")
    with sentry_sdk.new_scope() as scope:
        scope.set_user({"id": "user-42"})                 # id only, never email/PII
        scope.set_tag("tenant", "acme")                   # searchable/filterable tags
        scope.set_context("order", {"id": 991, "amount": 42.5})
        try:
            charge(991)
        except ValueError as e:
            sentry_sdk.capture_exception(e)
    ev = CAPTURED[-1]
    print("   type      :", ev["exception"]["values"][0]["type"], "-", ev["exception"]["values"][0]["value"])
    print("   release   :", ev["release"], "| env:", ev["environment"], "| user:", ev["user"], "| tags:", ev["tags"])
    print("   breadcrumb:", ev["breadcrumbs"]["values"][-1]["message"])

    print("\n2. noise filtered by before_send:")
    before = len(CAPTURED)
    sentry_sdk.capture_exception(ConnectionResetError("client went away"))
    print("   ConnectionResetError captured:", len(CAPTURED) - before, "events (dropped)")

    print("\n3. non-exception messages for important-but-handled situations:")
    sentry_sdk.capture_message("Stripe webhook signature failed", level="warning")
    print("   ", CAPTURED[-1]["message"], "| level:", CAPTURED[-1]["level"])

    print("\nFastAPI/Starlette: sentry_sdk.init() once at import; the integration is automatic and captures unhandled")
    print("exceptions per request. HTTPException 4xx are NOT errors (not captured by default); 5xx are.")
    print("Workers (Celery/RQ): the Celery integration reports task failures; call init in the worker process too.")
    print("Rules: set release + environment | never attach PII (check your SDK version's PII option) and scrub in before_send | sample traces | ignore expected errors |")
    print("alert on new/regressed issues, not every event | assign owners | upload source maps (frontend) |")
    print("one report per error: don't capture an exception you also re-raise to the framework.")
