"""Arrays and dynamic arrays: contiguous memory, O(1) index, amortized O(1) append, O(n) insert at the front.

Python's list = a dynamic array of POINTERS. When full it over-allocates (about 1.125x plus a little) so appends are
amortized O(1). The `array` module and numpy store raw values contiguously (no pointers, much smaller).
Run:  python dynamic_arrays.py   (stdlib only)
"""

import array
import sys
import time
from collections import deque


class DynamicArray:
    """Minimal dynamic array to SEE the doubling idea (capacity doubles when full)."""
    def __init__(self):
        self.cap, self.n, self.data = 1, 0, [None]
        self.resizes = 0
    def append(self, x):
        if self.n == self.cap:
            self.cap *= 2
            new = [None] * self.cap
            new[: self.n] = self.data           # O(n) copy, but rare
            self.data, self.resizes = new, self.resizes + 1
        self.data[self.n] = x
        self.n += 1
    def __getitem__(self, i):
        if not 0 <= i < self.n:
            raise IndexError(i)
        return self.data[i]                     # O(1): base address + i * element_size
    def insert(self, i, x):
        self.append(None)
        for j in range(self.n - 1, i, -1):      # shift right: O(n)
            self.data[j] = self.data[j - 1]
        self.data[i] = x


def bench(fn, repeat=3):
    best = 1e9
    for _ in range(repeat):
        t = time.perf_counter(); fn(); best = min(best, time.perf_counter() - t)
    return best * 1000


if __name__ == "__main__":
    print("1. my DynamicArray: 1000 appends cause only", end=" ")
    d = DynamicArray()
    for i in range(1000):
        d.append(i)
    print(d.resizes, "resizes (log2 n) -> total copy work ~2n, so append is amortized O(1) | capacity", d.cap, "for", d.n, "items")
    d.insert(0, "front")
    print("   insert at front shifts everything:", d[0], d[1], "| index out of range ->", end=" ")
    try:
        d[5000]
    except IndexError as e:
        print("IndexError", e)

    print("\n2. CPython list over-allocation (watch getsizeof jump only occasionally):")
    lst, sizes = [], []
    for i in range(40):
        lst.append(i)
        s = sys.getsizeof(lst)
        if not sizes or s != sizes[-1][1]:
            sizes.append((len(lst), s))
    print("   (len, bytes) at each resize:", sizes)

    print("\n3. cost of operations on a list (n = 100,000 items)")
    n = 100_000
    big = list(range(n))
    print(f"   index big[n//2]      : O(1)    | append: {bench(lambda: big.append(1)) * 1000:.2f} us (best of 3)")
    print(f"   insert(0, x)         : {bench(lambda: big.insert(0, 1)):.4f} ms  <- O(n), shifts 100k pointers")
    print(f"   pop()  (end)         : {bench(lambda: big.pop()) * 1000:.2f} us    | pop(0): {bench(lambda: big.pop(0)):.4f} ms")
    print(f"   `x in list` (scan)   : {bench(lambda: -1 in big):.3f} ms  O(n)  | `x in set`: O(1) average")
    dq = deque(range(n))
    print(f"   deque.appendleft     : {bench(lambda: dq.appendleft(1)) * 1000:.2f} us  <- use deque when you push/pop at BOTH ends")

    print("\n4. list of pointers vs packed values")
    ints = list(range(1_000_000))
    packed = array.array("q", range(1_000_000))
    list_bytes = sys.getsizeof(ints) + sum(sys.getsizeof(x) for x in ints[:1000]) * 1000   # estimate: pointer array + int objects
    print(f"   list of 1M ints ~ {list_bytes / 1e6:.0f} MB | array('q') = {sys.getsizeof(packed) / 1e6:.0f} MB (8 bytes each) | numpy is the same idea and vectorised")

    print("\n5. slicing copies (O(k)); the copy is shallow")
    a = [[1], [2]]
    b = a[:]
    b[0].append(99)
    print("   shallow copy shares inner lists:", a, "| a[::-1] reverses, a[::2] strides")
    print("   removing while iterating skips items:", end=" ")
    xs = [1, 2, 3, 4]
    for x in xs:
        if x % 2 == 0 or x == 1:
            xs.remove(x)
    print(xs, "(expected [3]); build a new list instead: [x for x in xs if keep(x)]")

    print("\nWhen: list = default ordered collection | deque = queue/both ends | array/numpy = big numeric data | set/dict = lookups by value.")
    print("Know: index O(1), append amortized O(1), insert/delete in the middle O(n), `in` O(n), sort O(n log n), pre-sizing avoids resizes.")
