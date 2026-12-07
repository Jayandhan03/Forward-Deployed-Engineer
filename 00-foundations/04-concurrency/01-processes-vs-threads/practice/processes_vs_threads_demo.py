"""Processes vs threads: isolation vs sharing, creation cost, crash blast radius, and what the GIL changes.

Process = own memory + own interpreter (and own GIL), talks via IPC (pipes, queues, files, sockets). Heavy to start, strong isolation.
Thread  = shares memory inside one process; cheap to start; one bad thread can corrupt shared state or kill the process.
Run:  python processes_vs_threads_demo.py   (stdlib only; uses `spawn` start method semantics on Windows)
"""

import multiprocessing as mp
import os
import threading
import time

counter = {"n": 0}          # module-level state, to see who shares what


def bump_in_child(q):
    counter["n"] += 100                      # modifies the CHILD's copy only
    q.put((os.getpid(), counter["n"]))


def child_crash():
    os._exit(3)                              # hard crash of the child process (like a segfault/OOM-kill); parent survives


def noop():
    pass


def square_via_pipe(conn, x):
    conn.send(x * x)
    conn.close()


if __name__ == "__main__":
    print("1. shared memory (threads) vs separate memory (processes)")
    t = threading.Thread(target=lambda: counter.update(n=counter["n"] + 1))
    t.start(); t.join()
    print("   after a THREAD bumped it: counter =", counter["n"], "(shared, same object)")
    q = mp.Queue()
    p = mp.Process(target=bump_in_child, args=(q,))
    p.start(); child_pid, child_val = q.get(); p.join()
    print(f"   child PROCESS pid {child_pid} (parent {os.getpid()}) saw {child_val}, parent's counter still: {counter['n']} (separate copy)")

    print("\n2. communicating between processes needs IPC: queue, pipe, or shared memory")
    parent_conn, child_conn = mp.Pipe()
    p = mp.Process(target=square_via_pipe, args=(child_conn, 12)); p.start()
    print("   pipe result:", parent_conn.recv()); p.join()
    print("   (arguments and results are PICKLED and copied: big objects are expensive to ship; see 04-multiprocessing)")

    print("\n3. cost of creating one")
    N = 20
    t0 = time.perf_counter()
    ts = [threading.Thread(target=noop) for _ in range(N)]
    [x.start() for x in ts]; [x.join() for x in ts]
    t_thread = (time.perf_counter() - t0) / N
    t0 = time.perf_counter()
    ps = [mp.Process(target=noop) for _ in range(N)]
    [x.start() for x in ps]; [x.join() for x in ps]
    t_proc = (time.perf_counter() - t0) / N
    print(f"   thread start+join: {t_thread * 1000:7.3f} ms | process start+join: {t_proc * 1000:7.1f} ms | ratio ~{t_proc / t_thread:,.0f}x")
    print("   (Windows/macOS 'spawn' boots a new interpreter and re-imports your module; Linux 'fork' is cheaper. Reuse a pool, don't spawn per task.)")

    print("\n4. crash isolation")
    p = mp.Process(target=child_crash); p.start(); p.join()
    print(f"   child died with exitcode {p.exitcode}; parent is still running. In threads, os._exit or a segfault in an extension kills EVERYTHING.")
    def thread_raises():
        raise RuntimeError("worker thread failed")
    th = threading.Thread(target=thread_raises); th.start(); th.join()
    print("   an uncaught exception in a thread only kills that thread (and prints a traceback); the process carries on. Catch and log inside workers!")

    print("\n5. what the GIL changes")
    print(f"   cpu cores: {os.cpu_count()} | threads share one GIL => pure-Python CPU work does not run in parallel (see 01-python-deep/12)")
    print("   threads DO overlap waiting (sleep, sockets, disk, DB) because the GIL is released while blocked")
    print("   processes each have their own GIL => true parallelism for CPU-bound work, at the price of memory and IPC")

    print("\n6. memory: each process has its own copy of the interpreter and imported modules (tens of MB). 8 workers x 200 MB model = 1.6 GB.")
    print("   Fork-based sharing (copy-on-write) can save memory on Linux, but refcount updates gradually copy pages. Use shared memory / mmap for big arrays.")

    print("\nChoose: waiting on network/DB/disk -> threads or asyncio | heavy Python CPU -> processes | need isolation (untrusted/crashy code, memory leaks) ->")
    print("processes | many tiny tasks -> a POOL either way. Web servers: N worker processes (gunicorn/uvicorn) x threads or an event loop in each.")
    print("Containers: one process per container is normal; scale by adding containers, not threads inside one.")
