"""Multiprocessing for CPU-bound work: ProcessPoolExecutor, pickling cost, chunking, shared memory, start methods.

Each worker is a separate interpreter with its own GIL, so pure-Python CPU work runs in parallel. Arguments/results cross a
process boundary by PICKLING (copying), so ship small inputs, return small outputs, and give each task enough work.
Windows/macOS use `spawn`: the child re-imports your module, so ALWAYS guard with `if __name__ == "__main__":` and define
worker functions at module top level.
Run:  python process_pools.py   (stdlib only)
"""

import os
import sys

# This folder contains an old stub file named multiprocessing.py. Running a script from here puts the folder first on sys.path,
# so `import multiprocessing` would find the stub instead of the standard library. Drop this folder from the path first.
_here = os.path.dirname(os.path.abspath(__file__))
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != _here]

import hashlib
import multiprocessing as mp
import pickle
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import shared_memory


def burn(n):
    h = b"seed"
    for _ in range(n):
        h = hashlib.sha256(h).digest()
    return h.hex()[:8]


def tiny(x):
    return x * 2


def total(chunk):
    return sum(chunk)


def pid_of(_):
    time.sleep(0.02)                         # give the other workers time to pick up tasks
    return os.getpid()


def attach_and_sum(name, n):
    shm = shared_memory.SharedMemory(name=name)
    s = sum(shm.buf[:n])
    shm.close()
    return s


def timed(label, fn):
    t = time.perf_counter(); r = fn(); dt = time.perf_counter() - t
    print(f"   {label:44} {dt:6.2f} s")
    return r, dt


if __name__ == "__main__":
    cores = os.cpu_count()
    print(f"start method: {mp.get_start_method()} | cores: {cores}")

    print("\n1. CPU-bound: sequential vs process pool (8 tasks of ~0.25 s each)")
    work = [200_000] * 8
    _, seq = timed("sequential", lambda: [burn(n) for n in work])
    with ProcessPoolExecutor(max_workers=min(4, cores)) as ex:
        list(ex.map(burn, [1000] * 4))               # warm up workers so start-up cost is not counted twice
        _, par = timed(f"ProcessPoolExecutor({min(4, cores)})", lambda: list(ex.map(burn, work)))
    print(f"   speed-up {seq / par:.1f}x (bounded by cores and by what else the machine is doing)")

    print("\n2. overhead: tiny tasks are SLOWER in a pool (pickle + IPC per task); fix with chunksize or bigger tasks")
    data = list(range(20_000))
    _, t_seq = timed("sequential 20k tiny tasks", lambda: [tiny(x) for x in data])
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(tiny, range(8)))
        _, t_one = timed("pool.map, chunksize=1", lambda: list(ex.map(tiny, data, chunksize=1)))
        _, t_chunk = timed("pool.map, chunksize=1000", lambda: list(ex.map(tiny, data, chunksize=1000)))
    print("   lesson: batch work so each task takes milliseconds+, not microseconds")

    print("\n3. pickling cost: what you send is copied")
    big = list(range(2_000_000))
    t = time.perf_counter(); blob = pickle.dumps(big); dt = time.perf_counter() - t
    print(f"   pickling a 2M-int list: {len(blob) / 1e6:.1f} MB in {dt * 1000:.0f} ms, paid on EVERY send and again on receive")
    print("   unpicklable things (lambdas, open files, sockets, DB connections, locks) can't cross: create them INSIDE the worker")
    try:
        with ProcessPoolExecutor(1) as ex:
            ex.submit(lambda x: x, 1).result()
    except Exception as e:
        print("   submitting a lambda ->", type(e).__name__)

    print("\n4. chunk the data yourself and merge: map-reduce shape")
    chunks = [data[i::4] for i in range(4)]
    with ProcessPoolExecutor(4) as ex:
        parts = list(ex.map(total, chunks))
    print("   partial sums:", parts, "| total:", sum(parts), "| matches:", sum(parts) == sum(data))

    print("\n5. workers are reused: a pool has a fixed set of processes (initialising heavy state once per worker via initializer=)")
    with ProcessPoolExecutor(3) as ex:
        pids = set(ex.map(pid_of, range(30)))
    print(f"   30 tasks ran on {len(pids)} distinct processes (parent pid {os.getpid()})")

    print("\n6. shared memory: share a big buffer WITHOUT copying it through pickle (numpy arrays use the same trick)")
    payload = bytes(range(100)) * 1000
    shm = shared_memory.SharedMemory(create=True, size=len(payload))
    shm.buf[: len(payload)] = payload
    with ProcessPoolExecutor(1) as ex:
        s = ex.submit(attach_and_sum, shm.name, len(payload)).result()
    shm.close(); shm.unlink()                         # the creator must unlink or the block leaks
    print("   child summed the shared buffer:", s, "| expected:", sum(payload))

    print("\n7. start methods: fork (Linux default <=3.13: fast, inherits memory, unsafe with threads) | spawn (Windows/macOS: clean, slower) | forkserver")
    print("   Linux 3.14 defaults to forkserver. Don't depend on inherited globals; pass what workers need or use initializer=.")
    print("\nWhen: CPU-heavy Python (parsing, image/text processing, simulation, feature extraction). If the heavy part is NumPy/PyTorch it may already use")
    print("multiple cores in C. For long-running or retried jobs prefer a task queue (Celery/RQ). Don't fork-bomb: size pools to cores, not to task count.")
