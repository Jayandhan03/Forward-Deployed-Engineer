"""Profiling and benchmarking: MEASURE before optimising. Find the hot spot with a profiler, then compare fixes with a benchmark.

Tools: time.perf_counter (wall), time.process_time (CPU), timeit (micro-benchmarks), cProfile + pstats (where time goes by function),
tracemalloc (memory by line). Outside stdlib: py-spy (attach to a running process), scalene, line_profiler, pytest-benchmark.
Run:  python profiling_and_benchmarking.py   (stdlib only)
"""

import cProfile
import io
import pstats
import statistics
import time
import timeit
import tracemalloc


def slow_report(rows):
    """Looks innocent; has two hidden problems: `in list` inside a loop and string += in a loop."""
    seen, out = [], ""
    for r in rows:
        if r not in seen:                     # O(n) scan each time -> O(n^2)
            seen.append(r)
            out += f"{r},"                    # repeated concatenation
    return out


def fast_report(rows):
    return ",".join(dict.fromkeys(map(str, rows))) + ","


def parse(line):
    return [int(x) for x in line.split(",")]


def load(lines):
    return [parse(l) for l in lines]


def summarise(table):
    return sum(sum(r) for r in table)


def pipeline():
    lines = [",".join(map(str, range(50))) for _ in range(3000)]
    table = load(lines)
    return summarise(table), slow_report(list(range(3000)) * 2)


if __name__ == "__main__":
    print("1. a single timing is noisy: repeat, take the min (least interference) or median, and ignore the first run (warm-up/caches)")
    runs = [timeit.timeit(lambda: slow_report(list(range(800))), number=1) for _ in range(7)]
    print(f"   7 runs ms: {[round(r * 1000, 1) for r in runs]} | min {min(runs) * 1000:.1f} | median {statistics.median(runs) * 1000:.1f} | stdev {statistics.stdev(runs) * 1000:.1f}")

    print("\n2. timeit for micro-benchmarks: compare two ways of doing the same thing")
    data = list(range(800))
    a = min(timeit.repeat(lambda: slow_report(data), number=5, repeat=3)) / 5
    b = min(timeit.repeat(lambda: fast_report(data), number=5, repeat=3)) / 5
    print(f"   slow_report {a * 1000:7.2f} ms | fast_report {b * 1000:7.3f} ms | {a / b:,.0f}x faster, same output: {slow_report(data) == fast_report(data)}")
    print("   always check the optimised version is still CORRECT, and compare at the sizes you really have")

    print("\n3. cProfile: which functions eat the time? (deterministic profiler; adds overhead, so use it to RANK, not for exact numbers)")
    pr = cProfile.Profile(); pr.enable(); pipeline(); pr.disable()
    s = io.StringIO()
    pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(6)
    lines = [l for l in s.getvalue().splitlines() if l.strip()]
    for l in lines[:2] + lines[-8:]:
        print("   " + l[:130])
    print("   columns: ncalls | tottime = time IN the function itself | cumtime = including callees. Sort by tottime to find the hot loop,")
    print("   by cumtime to find the expensive call chain. Run it for real: python -m cProfile -o out.prof app.py  then `snakeviz out.prof`.")

    print("\n4. memory: tracemalloc shows where allocations come from")
    tracemalloc.start()
    keep = [str(i) * 20 for i in range(50_000)]
    top = tracemalloc.take_snapshot().statistics("lineno")[0]
    print(f"   top allocation: line {top.traceback[0].lineno} of this file, {top.size / 1e6:.1f} MB")
    tracemalloc.stop(); del keep

    print("\n5. wall time vs CPU time: where is the time going?")
    w0, c0 = time.perf_counter(), time.process_time()
    time.sleep(0.2); sum(range(2_000_000))
    print(f"   wall {time.perf_counter() - w0:.2f}s vs cpu {time.process_time() - c0:.2f}s -> the gap is waiting (I/O, sleep, locks)")

    print("\n6. benchmarking rules")
    print("""   1) profile FIRST: the bottleneck is rarely where you guess (often a DB query, an N+1, or one slow dependency)
   2) change one thing at a time, re-measure, keep the numbers (a benchmark you can re-run beats a feeling)
   3) benchmark with realistic data size and shape; tiny inputs hide O(n^2)
   4) measure percentiles (p50/p95/p99), not just averages: tail latency is what users feel
   5) in production use sampling profilers (py-spy dump/top) and APM traces (see 01-backend/09 tracing): near-zero overhead
   6) a 10x win on code that is 1% of runtime gains nothing (Amdahl): optimise the biggest slice
   7) beware: caching can fake a benchmark (warm vs cold), the GC/CPU frequency/other processes add noise""")
    print("Order of fixes: better algorithm/data structure > fewer I/O round trips (batch, cache, index) > concurrency > native code (numpy/Rust) > micro-tweaks.")
