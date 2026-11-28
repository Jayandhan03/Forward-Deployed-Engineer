"""Job functions for rq-redis-queue.py. RQ workers import jobs by module path, so they cannot live in the
script you run directly (__main__). In a real project this is your `app/jobs.py`."""

EMAILS_SENT: list[str] = []
ATTEMPTS = {"n": 0}


def send_welcome(email: str) -> str:
    EMAILS_SENT.append(email)
    return f"sent to {email}"


def flaky() -> str:
    ATTEMPTS["n"] += 1
    if ATTEMPTS["n"] < 3:
        raise ConnectionError("provider down")
    return f"worked on attempt {ATTEMPTS['n']}"


def always_fails() -> None:
    raise ValueError("bad payload")
