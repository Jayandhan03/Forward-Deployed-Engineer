"""Production logging: levels, JSON to stdout, redaction, request context, and not logging in hot loops.

(Structured logging basics + request-id contextvars were built in 01-python-app-skills; this is the production
layer on top.) Principles: log to STDOUT (the platform ships it), one JSON object per line, never log secrets
or PII, include a request id, pick levels deliberately, and make volume controllable without a redeploy.

Run:  python logging-and-log-levels.py      (stdlib only)
"""

import contextvars
import io
import json
import logging
import re
import time

request_id = contextvars.ContextVar("request_id", default="-")
SENSITIVE_KEYS = {"password", "token", "authorization", "api_key", "secret", "card_number"}
PATTERNS = [(re.compile(r"\b\d{13,16}\b"), "[CARD]"), (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL]"),
            (re.compile(r"(?i)bearer\s+[\w.-]+"), "Bearer [REDACTED]")]


def redact(value):
    if isinstance(value, dict):
        return {k: "[REDACTED]" if k.lower() in SENSITIVE_KEYS else redact(v) for k, v in value.items()}
    if isinstance(value, str):
        for pat, repl in PATTERNS:
            value = pat.sub(repl, value)
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {"ts": round(record.created, 3), "level": record.levelname, "logger": record.name,
                 "msg": redact(record.getMessage()), "request_id": request_id.get()}
        entry.update(redact(getattr(record, "ctx", {})))                  # structured fields via extra={"ctx": {...}}
        if record.exc_info:
            entry["exc"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


stream = io.StringIO()                                                    # pretend stdout so we can inspect it
handler = logging.StreamHandler(stream)
handler.setFormatter(JsonFormatter())
log = logging.getLogger("app")
log.addHandler(handler)
log.propagate = False


class RateLimitedFilter(logging.Filter):
    """Same message at most once per `interval` seconds, so an outage doesn't produce 1M identical lines."""

    def __init__(self, interval=1.0):
        super().__init__()
        self.interval, self.last = interval, {}

    def filter(self, record):
        now, key = time.monotonic(), (record.name, record.getMessage())
        if now - self.last.get(key, -1e9) < self.interval:
            return False
        self.last[key] = now
        return True


def lines():
    out = [json.loads(x) for x in stream.getvalue().splitlines()]
    stream.seek(0), stream.truncate()
    return out


if __name__ == "__main__":
    log.setLevel(logging.INFO)                                            # prod default; DEBUG only temporarily
    request_id.set("req-7f3a")

    print("1. levels, and what each is FOR:")
    log.debug("cache lookup key=user:1")                                  # dropped at INFO
    log.info("order created", extra={"ctx": {"order_id": 91, "amount": 42.5}})
    log.warning("payment provider slow", extra={"ctx": {"ms": 2300}})     # recoverable, worth a look
    try:
        1 / 0
    except ZeroDivisionError:
        log.exception("charge failed")                                    # ERROR + traceback: someone should act
    for e in lines():
        print("  ", {k: (v if k != "exc" else "<traceback>") for k, v in e.items() if k not in ("ts", "logger")})

    print("\n2. redaction (secrets and PII never reach the logs):")
    log.info("login attempt for ana@example.com with Bearer abc.def.ghi",
             extra={"ctx": {"password": "hunter2", "headers": {"Authorization": "Bearer xyz"}, "card": "4111111111111111"}})
    print("  ", lines()[0])

    print("\n3. change verbosity at runtime without redeploying (env var / admin endpoint):")
    log.setLevel(logging.DEBUG)
    log.debug("now visible")
    print("   DEBUG enabled ->", len(lines()), "line; set back to INFO after debugging")
    log.setLevel(logging.INFO)

    print("\n4. repeated errors during an outage:")
    log.addFilter(RateLimitedFilter(interval=10))
    for _ in range(1000):
        log.error("db connection refused")
    print("   1000 identical errors ->", len(lines()), "line written")

    print("\nLevel guide: DEBUG dev detail | INFO business events (one per request/job) | WARNING odd but handled |")
    print("ERROR failed operation, needs attention | CRITICAL service unusable. Don't log-and-raise (double logs):")
    print("log once at the boundary. Include ids (request, user, order), not whole payloads. Don't log in tight loops.")
    print("Ship: stdout -> platform agent -> Loki/Datadog/CloudWatch. Set retention; logs are not a database.")
