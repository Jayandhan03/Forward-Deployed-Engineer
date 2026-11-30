"""OS fundamentals you can poke at: processes, PIDs, exit codes, env vars, signals, file descriptors, memory.

The kernel owns hardware. Your program runs in USER space and asks the kernel for things via SYSTEM CALLS
(open, read, write, fork/CreateProcess, mmap...). Python wraps them: os.*, subprocess, signal, resource...
Works on Windows and Linux/macOS; the few POSIX-only parts are noted (fork, resource, real signals).

Run:  python os_internals.py      (stdlib only)
"""

import os
import signal
import subprocess
import sys
import tempfile
import threading
import tracemalloc

PY = sys.executable

if __name__ == "__main__":
    print("1. a process = running program + its own address space + PID + open files + environment")
    print("   my pid:", os.getpid(), "| parent pid:", os.getppid(), "| cwd:", os.getcwd()[-30:])
    out = subprocess.run([PY, "-c", "import os; print(os.getpid(), os.getppid())"], capture_output=True, text=True)
    child, parent = out.stdout.split()
    print(f"   child pid {child} has parent {parent} (my pid {os.getpid()}; on Windows a venv/launcher shim can add an extra hop)")
    print("   POSIX: os.fork() clones the process, then exec() replaces it with a program. Windows: CreateProcess.")

    print("\n2. exit codes: 0 = success, anything else = failure (what shells, CI and Kubernetes look at)")
    for code in (0, 1, 3):
        r = subprocess.run([PY, "-c", f"raise SystemExit({code})"])
        print(f"   child exited with {r.returncode}")
    r = subprocess.run([PY, "-c", "1/0"], capture_output=True, text=True)
    print(f"   uncaught exception -> exit {r.returncode}, error went to STDERR: {r.stderr.strip().splitlines()[-1]}")

    print("\n3. environment variables are COPIED to children; a child can't change the parent's")
    os.environ["MY_SETTING"] = "from-parent"
    r = subprocess.run([PY, "-c", "import os; print(os.environ.get('MY_SETTING')); os.environ['MY_SETTING']='changed'"],
                       capture_output=True, text=True)
    print("   child saw:", r.stdout.strip(), "| parent still has:", os.environ["MY_SETTING"])
    r = subprocess.run([PY, "-c", "import os; print(os.environ.get('MY_SETTING'))"], env={}, capture_output=True, text=True)
    print("   with env={} child sees:", r.stdout.strip(), "(isolation; PATH is gone too, so be careful)")

    print("\n4. threads share memory; processes don't")
    counter = {"n": 0}
    t = threading.Thread(target=lambda: counter.update(n=counter["n"] + 1))
    t.start(); t.join()
    print("   thread modified my variable:", counter["n"] == 1)
    r = subprocess.run([PY, "-c", "x = 1"], capture_output=True)       # a child cannot touch my variables at all
    print("   a child process cannot see my variables; it needs pipes, files, sockets, or shared memory (IPC)")

    print("\n5. file descriptors: every open file/socket/pipe is a small integer the kernel hands out")
    with tempfile.TemporaryFile() as f:
        print(f"   open file has fd {f.fileno()}; 0=stdin 1=stdout 2=stderr are inherited. Leaking fds -> 'too many open files'")
    fds = []
    try:
        for _ in range(50):
            fds.append(open(os.devnull))
        print(f"   opened {len(fds)} files at once; each one counts against ulimit -n (often 1024 default on Linux)")
    finally:
        [f.close() for f in fds]

    print("\n6. signals: the kernel's way to interrupt a process (SIGINT = Ctrl+C, SIGTERM = polite stop, SIGKILL = no appeal)")
    got = []
    old = signal.signal(signal.SIGTERM, lambda signum, frame: got.append(signal.Signals(signum).name))
    signal.raise_signal(signal.SIGTERM)
    signal.signal(signal.SIGTERM, old)
    print("   handled:", got, "| SIGKILL and SIGSTOP cannot be caught (so cleanup MUST be done on SIGTERM)")
    p = subprocess.Popen([PY, "-c", "import time; time.sleep(30)"])
    p.terminate()
    print(f"   terminate() on a sleeping child -> returncode {p.wait()} (POSIX: negative = killed by that signal, e.g. -15; Windows: just 1)")

    print("\n7. virtual memory: each process sees its own address space; the OS maps it to RAM in 4 KB pages (or disk swap)")
    tracemalloc.start()
    data = [bytearray(1024 * 1024) for _ in range(20)]               # allocate 20 MB
    cur, peak = tracemalloc.get_traced_memory()
    print(f"   Python-tracked allocation: {cur / 1e6:.0f} MB")
    del data
    print(f"   after del: {tracemalloc.get_traced_memory()[0] / 1e6:.1f} MB freed back (the process RSS may not shrink immediately)")
    tracemalloc.stop()
    if hasattr(os, "sysconf"):
        print("   page size:", os.sysconf("SC_PAGE_SIZE"), "bytes")
    else:
        print("   (Windows) page size is typically 4096 bytes; the OOM-killer concept is 'commit limit' errors / MemoryError here")

    print("\n8. scheduling: the kernel time-slices many runnable threads over few cores (a context switch costs ~1-10 us)")
    print("   cpu count:", os.cpu_count(), "| more runnable threads than cores = they take turns, not run in parallel")

    print("\nKernel vs user mode: user code can't touch hardware or other processes' memory; it must trap into the kernel.")
    print("Why it matters for backend work: containers = processes with limits (cgroups) | OOM-killer kills the biggest")
    print("process when RAM runs out | 'too many open files' = fd leak | SIGTERM handling = graceful shutdown | zombie")
    print("processes = children nobody wait()ed for | thread vs process choice drives your concurrency model (section 04).")
