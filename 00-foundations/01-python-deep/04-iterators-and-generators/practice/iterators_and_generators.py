"""Iterators and generators: lazy, one-pass streams. The backbone of file reading, pagination, streaming LLM tokens.

Iterable = has __iter__ (list, dict, file). Iterator = has __next__, remembers position, ONE pass only.
A generator function (has `yield`) builds an iterator for you.
Run:  python iterators_and_generators.py   (stdlib only)
"""

import sys
from itertools import islice


class Countdown:
    """Hand-written iterator: what `for` does under the hood."""
    def __init__(self, n):
        self.n = n
    def __iter__(self):
        return self
    def __next__(self):
        if self.n <= 0:
            raise StopIteration
        self.n -= 1
        return self.n + 1


def fib():
    a, b = 0, 1
    while True:                               # infinite is fine: values are produced on demand
        yield a
        a, b = b, a + b


def read_in_chunks(items, size):
    """Batching generator, used constantly for DB inserts and API calls."""
    it = iter(items)
    while batch := list(islice(it, size)):
        yield batch


def running_total():
    """Generators can receive values via send(): a coroutine-style two-way channel."""
    total = 0
    while True:
        n = yield total
        total += n


def inner():
    yield 1; yield 2
    return "inner-done"                       # becomes the value of `yield from`


def outer():
    res = yield from inner()                  # delegates to a sub-generator
    yield f"got {res}"


def fake_pages():
    for p in range(1, 4):
        print(f"      (fetching page {p})")
        yield [f"item{p}a", f"item{p}b"]


if __name__ == "__main__":
    print("1. what `for` does:")
    it = iter([10, 20])
    print("  ", next(it), next(it), end=" ")
    try:
        next(it)
    except StopIteration:
        print("-> StopIteration ends the loop")
    print("   custom iterator:", list(Countdown(3)))

    print("\n2. one pass only:")
    g = (n * n for n in range(3))
    print("   first list(g):", list(g), "| second list(g):", list(g), "(exhausted!)")

    print("\n3. lazy + infinite:", list(islice(fib(), 10)))

    lst = [n for n in range(1_000_000)]
    gen = (n for n in range(1_000_000))
    print(f"\n4. memory: list of 1M = {sys.getsizeof(lst):,} bytes, generator = {sys.getsizeof(gen)} bytes (same values, produced one at a time)")

    print("\n5. laziness in action: work happens only when you pull")
    pages = fake_pages()
    print("   created generator, nothing fetched yet")
    first = next(pages)
    print("   got", first, "-- stopping here means pages 2 and 3 are never fetched (that's how you stop early cheaply)")

    print("\n6. batching:", list(read_in_chunks(range(7), 3)))

    rt = running_total()
    next(rt)                                  # prime to the first yield
    print("7. send():", rt.send(5), rt.send(10), rt.send(1))

    print("8. yield from:", list(outer()))

    def gen_with_cleanup():
        try:
            yield 1; yield 2
        finally:
            print("   generator cleanup ran (finally on close())")
    gc = gen_with_cleanup()
    next(gc); gc.close()

    print("\n9. files are iterators: `for line in open(...)` reads ONE line at a time, so a 50 GB log costs ~no memory.")
    print("   Streaming an LLM response or paginated API = a generator of chunks; the consumer decides when to stop.")
    print("Rules: generators for big/unknown-size/streamed data | list() only when you need len/indexing/re-iteration |")
    print("remember they're single-use | `yield from` to delegate | async generators (`async for`) are the same idea for I/O.")
