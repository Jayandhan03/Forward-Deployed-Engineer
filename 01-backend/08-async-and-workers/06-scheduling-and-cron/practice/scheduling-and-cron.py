"""Scheduling and cron: time-triggered work (nightly reports, cleanup, reminders, polling).

Cron syntax: "minute hour day-of-month month day-of-week". "*/15 * * * *" = every 15 min, "0 2 * * *" = 02:00 daily,
"30 9 * * 1-5" = 09:30 on weekdays. Always think in UTC and write schedules in UTC.

Three common homes for schedules:
  1. OS/Kubernetes CronJob / platform scheduler (Render, Railway, GitHub Actions): simplest, one-shot process per run.
  2. Celery beat / RQ-scheduler: a scheduler process ENQUEUES tasks; workers run them (retries, visibility).
  3. APScheduler inside the app: fine for one instance, dangerous when you scale to N instances (every instance fires it).

Needs: pip install apscheduler celery      Run:  python scheduling-and-cron.py
"""

import time
from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from celery import Celery
from celery.schedules import crontab

# ---------- 1. what a cron expression means: compute the next runs ----------
print("1. next runs (UTC) for common expressions:")
now = datetime(2026, 11, 29, 10, 7, tzinfo=timezone.utc)
for expr in ["*/15 * * * *", "0 2 * * *", "30 9 * * 1-5"]:
    trig = CronTrigger.from_crontab(expr, timezone="UTC")
    t, runs = now, []
    for _ in range(3):
        t = trig.get_next_fire_time(None, t)
        runs.append(t.strftime("%a %H:%M"))
        t = t.replace(microsecond=1)
    print(f"   {expr:14} -> {runs}")

# ---------- 2. APScheduler in-process ----------
print("\n2. APScheduler (interval job firing every 0.2s for ~0.7s):")
hits: list[str] = []


def heartbeat():
    hits.append(datetime.now().strftime("%S.%f")[:5])


sched = BackgroundScheduler(timezone="UTC")
sched.add_job(heartbeat, "interval", seconds=0.2, id="hb",
              max_instances=1,                           # don't overlap if a run is slow
              coalesce=True,                             # if several runs were missed, run once
              misfire_grace_time=30)                     # still run if we were late by <30s
sched.start()
time.sleep(0.75)
sched.shutdown()
print("   fired", len(hits), "times")

# ---------- 3. Celery beat: schedule definitions (the scheduler only enqueues) ----------
print("\n3. Celery beat schedule (config only; run `celery -A proj beat` + a worker):")
app = Celery("proj")
app.conf.timezone = "UTC"
app.conf.beat_schedule = {
    "nightly-report": {"task": "reports.build", "schedule": crontab(hour=2, minute=0)},
    "cleanup-tmp":    {"task": "files.cleanup", "schedule": crontab(minute="*/30")},
    "poll-provider":  {"task": "sync.pull", "schedule": 60.0, "options": {"expires": 55}},   # skip if backed up
}
for name, entry in app.conf.beat_schedule.items():
    print(f"   {name:15} {entry['task']:15} {entry['schedule']}")

print("""
The multi-instance trap: with 3 app replicas an in-app scheduler fires each job 3 times. Fix with ONE scheduler
process (beat / a CronJob), or a distributed lock (Redis SET NX EX, Postgres advisory lock) inside the job.
Rules: jobs must be idempotent (a run may repeat or be missed) | scheduler only enqueues, workers do the work |
UTC everywhere | record last_run/outcome and alert if a job did NOT run | overlap protection | jitter heavy jobs
off the top of the hour | expires on frequent jobs so a backlog doesn't pile up | test the function, not the clock.""")
