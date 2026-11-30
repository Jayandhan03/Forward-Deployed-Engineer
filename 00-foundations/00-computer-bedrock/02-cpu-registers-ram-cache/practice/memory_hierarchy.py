"""The memory hierarchy: registers < L1 < L2 < L3 < RAM < SSD, each ~3-100x slower and much bigger.

The CPU only computes on values in registers. Data is pulled up through caches in 64-byte CACHE LINES, so
touching one byte loads its 63 neighbours for free. That is why:
  * walking an array in order is fast (the next element is already in cache: spatial locality)
  * jumping around memory is slow (every access misses)
  * contiguous arrays beat pointer-chasing structures (linked lists, boxed Python objects)

Numbers are machine-dependent; look at the RATIOS. We use numpy because it runs the loop in C, so interpreter
overhead doesn't hide the memory effect (pure Python loops are ~50x slower than the memory latency differences).

Needs: pip install numpy      Run:  python memory_hierarchy.py
"""

import time

import numpy as np

LATENCY_NS = {"register": 0.3, "L1 cache": 1, "L2 cache": 4, "L3 cache": 15, "RAM": 80, "SSD": 100_000, "network (same DC)": 500_000}


def timeit(fn, repeat=5) -> float:
    best = float("inf")
    for _ in range(repeat):
        t = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t)
    return best * 1000


if __name__ == "__main__":
    print("1. typical latencies (order of magnitude), scaled so an L1 hit = 1 second:")
    for name, ns in LATENCY_NS.items():
        scaled = ns / LATENCY_NS["L1 cache"]
        human = f"{scaled:,.0f} s" if scaled < 3600 else f"{scaled / 86400:,.1f} days"
        print(f"   {name:18} {ns:>10,.1f} ns   = {human}")

    n = 4096
    a = np.arange(n * n, dtype=np.int64).reshape(n, n)        # 128 MB, row-major (C order): rows are contiguous
    print(f"\n2. spatial locality: sum a {n}x{n} int64 matrix ({a.nbytes / 1e6:.0f} MB)")
    row_ms = timeit(lambda: sum(a[i, :].sum() for i in range(n)))      # walk each row: contiguous memory
    col_ms = timeit(lambda: sum(a[:, j].sum() for j in range(n)))      # walk each column: 32 KB jumps between elements
    print(f"   row by row   (sequential): {row_ms:7.1f} ms")
    print(f"   column by col (strided)  : {col_ms:7.1f} ms   -> {col_ms / row_ms:.1f}x slower for the SAME work")

    print("\n3. stride experiment: read every k-th element of a 256 MB array (same number of reads = 4M)")
    big = np.ones(32 * 1024 * 1024, dtype=np.int64)
    reads = 4 * 1024 * 1024
    for stride in (1, 2, 8, 16):                                       # 8 int64 = 64 bytes = one cache line
        view = big[: reads * stride : stride]
        ms = timeit(lambda: view.sum())
        print(f"   stride {stride:>2} ({stride * 8:>3} bytes apart): {ms:6.1f} ms")
    print("   (cost per read rises until each read needs its own cache line, stride >= 8, then it flattens)")

    print("\n4. random vs sequential access to the SAME 128 MB array:")
    idx_seq = np.arange(reads)
    idx_rand = np.random.default_rng(0).permutation(32 * 1024 * 1024)[:reads]
    print(f"   sequential indices: {timeit(lambda: big[idx_seq].sum()):6.1f} ms")
    print(f"   random indices    : {timeit(lambda: big[idx_rand].sum()):6.1f} ms   (every read is a likely cache miss)")

    print("\n5. Python list vs contiguous array: a list holds POINTERS to boxed int objects (extra memory hops + interpreter work).")
    lst = list(range(5_000_000))
    arr = np.arange(5_000_000)
    print(f"   sum(list of 5M ints)   : {timeit(lambda: sum(lst), 3):6.1f} ms")
    print(f"   numpy array of 5M ints : {timeit(lambda: arr.sum(), 3):6.1f} ms   (contiguous, vectorised; most of the gap is interpreter + boxing, locality is part of it)")

    print("\nTakeaways: access memory sequentially | prefer contiguous arrays over linked/pointer structures |")
    print("keep hot data small so it fits in cache | batch work (DB: fetch rows in one query, not N) |")
    print("the same idea scales up: RAM vs SSD vs network is the same 'keep it close' game (caching, CDNs).")
    print("Also: branch prediction (unpredictable if-statements stall the pipeline), cores vs hyperthreads (2 threads")
    print("sharing one core's execution units), and why the GIL is about interpreter safety, not the CPU cache.")
