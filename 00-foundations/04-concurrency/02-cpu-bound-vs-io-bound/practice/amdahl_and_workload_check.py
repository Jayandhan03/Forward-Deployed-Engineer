"""Classify a workload BEFORE choosing a concurrency tool, and know the ceiling on speed-ups (Amdahl's law).

Quick test: compare wall time to CPU time. If wall >> cpu, the code is WAITING (I/O-bound). If wall ~= cpu, it is CPU-bound.
Amdahl: speed-up <= 1 / ((1 - p) + p / n) where p = fraction that can run in parallel, n = workers. The serial part caps you.
Run:  python amdahl_and_workload_check.py   (stdlib only)
"""

import hashlib
import time
from concurrent.futures import ThreadPoolExecutor


def classify(fn, *args):
    w0, c0 = time.perf_counter(), time.process_time()
    fn(*args)
    wall, cpu = time.perf_counter() - w0, time.process_time() - c0
    ratio = cpu / wall if wall else 0
    kind = "CPU-bound" if ratio > 0.8 else "I/O-bound (mostly waiting)" if ratio < 0.3 else "mixed"
    return wall, cpu, ratio, kind


def crunch():
    h = b"x"
    for _ in range(300_000):
        h = hashlib.sha256(h).digest()


def wait():
    time.sleep(0.3)                          # stands in for an HTTP call / DB query / disk read


def mixed():
    time.sleep(0.15)
    crunch()


def amdahl(p, n):
    return 1 / ((1 - p) + p / n)


if __name__ == "__main__":
    print("1. wall time vs CPU time tells you what you have")
    for name, fn in [("hash loop", crunch), ("sleep (network stand-in)", wait), ("wait then compute", mixed)]:
        wall, cpu, ratio, kind = classify(fn)
        print(f"   {name:26} wall {wall:5.2f}s  cpu {cpu:5.2f}s  cpu/wall {ratio:4.2f} -> {kind}")

    print("\n2. the right tool for each")
    print("   I/O-bound: 10 waits of 0.3 s")
    t = time.perf_counter(); [wait() for _ in range(10)]; seq = time.perf_counter() - t
    t = time.perf_counter()
    with ThreadPoolExecutor(10) as ex:
        list(ex.map(lambda _: wait(), range(10)))
    par = time.perf_counter() - t
    print(f"     sequential {seq:.2f}s -> 10 threads {par:.2f}s ({seq / par:.1f}x). Waiting overlaps; no extra CPU needed.")
    print("   CPU-bound: threads would not help (GIL) and asyncio can't help either: async only overlaps WAITING. Use processes or native code.")

    print("\n3. Amdahl's law: speed-up is capped by the serial fraction")
    print("   parallel fraction p |  2 workers |  4 workers |  8 workers | 64 workers | ceiling (inf)")
    for p in (0.5, 0.9, 0.95, 0.99):
        print(f"   {p:18.2f} | " + " | ".join(f"{amdahl(p, n):10.2f}" for n in (2, 4, 8, 64)) + f" | {1 / (1 - p):10.1f}")
    print("   => if 10% of the job is serial (DB write, merge, one lock), 1000 workers still give < 10x. Find and shrink the serial part first.")

    print("\n4. other limits that look like 'concurrency doesn't scale'")
    print("   a shared lock / single DB connection / one hot row = serial section | a rate-limited API = the limit is theirs, not your CPU")
    print("   memory bandwidth (see 00-computer-bedrock) | network bandwidth | too many threads = context-switch overhead and memory per thread")
    print("   task too small: dispatch/pickling cost exceeds the work (batch tiny tasks into chunks)")

    print("\n5. LLM/AI backends are mostly I/O-bound: calls to model APIs, vector DBs, S3. Use asyncio + a semaphore for rate limits.")
    print("   Local embedding/inference, image processing, parsing big files are CPU-bound (or GPU-bound): processes, native libs, batching, or a worker queue.")
    print("Rule: measure first (cpu/wall, a profiler), classify, THEN pick: asyncio/threads for waiting, processes/native for computing.")
