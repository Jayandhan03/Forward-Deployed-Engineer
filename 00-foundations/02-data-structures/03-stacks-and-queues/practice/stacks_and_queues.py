"""Stacks (LIFO) and queues (FIFO): list as stack, deque as queue, circular buffer, monotonic stack, priority/work queues.

Stack = undo, call stack, DFS, parsers. Queue = BFS, job queues, buffering between producer and consumer.
Run:  python stacks_and_queues.py   (stdlib only)
"""

import queue
import threading
import time
from collections import deque


def balanced(s: str) -> bool:
    """Classic stack use: matching brackets (parsers, JSON/HTML validation)."""
    pairs, stack = {")": "(", "]": "[", "}": "{"}, []
    for ch in s:
        if ch in "([{":
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack.pop() != pairs[ch]:
                return False
    return not stack


def eval_rpn(tokens):
    """Reverse Polish notation: operands pushed, operators pop two."""
    st = []
    for t in tokens:
        if t in "+-*/":
            b, a = st.pop(), st.pop()
            st.append({"+": a + b, "-": a - b, "*": a * b, "/": a / b}[t])
        else:
            st.append(float(t))
    return st[0]


def next_greater(nums):
    """Monotonic stack: for each element, the next larger one to its right, in O(n) (not O(n^2))."""
    res, st = [-1] * len(nums), []               # st holds indexes whose answer is still unknown
    for i, x in enumerate(nums):
        while st and nums[st[-1]] < x:
            res[st.pop()] = x
        st.append(i)
    return res


class RingBuffer:
    """Fixed-size circular buffer: O(1) push, overwrites the oldest. Used for 'last N log lines' and audio/network buffers."""
    def __init__(self, cap):
        self.buf, self.cap, self.start, self.n = [None] * cap, cap, 0, 0
    def push(self, x):
        self.buf[(self.start + self.n) % self.cap] = x
        if self.n < self.cap:
            self.n += 1
        else:
            self.start = (self.start + 1) % self.cap
    def items(self):
        return [self.buf[(self.start + i) % self.cap] for i in range(self.n)]


class QueueViaStacks:
    """Queue from two stacks (amortized O(1)): a classic interview question."""
    def __init__(self):
        self.inbox, self.outbox = [], []
    def put(self, x):
        self.inbox.append(x)
    def get(self):
        if not self.outbox:
            while self.inbox:
                self.outbox.append(self.inbox.pop())
        return self.outbox.pop()


if __name__ == "__main__":
    st = []
    st.append(1); st.append(2); st.append(3)
    print("1. list as stack (push=append, pop from the end, both O(1)):", st.pop(), st.pop(), "| peek:", st[-1])
    print("2. brackets:", balanced("{[()]}"), balanced("{[(])}"), balanced("(("), "| RPN 3 4 + 2 *:", eval_rpn("3 4 + 2 *".split()))
    print("3. next greater (monotonic stack):", next_greater([2, 1, 5, 3, 4]))

    q = deque()
    q.append("a"); q.append("b"); q.append("c")
    print("4. deque as queue (popleft is O(1); list.pop(0) is O(n)):", q.popleft(), q.popleft(), "| left over:", list(q))
    big = list(range(50_000)); bigq = deque(big)
    t = time.perf_counter()
    for _ in range(10_000):
        big.pop(0)
    t_list = time.perf_counter() - t
    t = time.perf_counter()
    for _ in range(10_000):
        bigq.popleft()
    print(f"   10k front-pops from a 50k container: list {t_list * 1000:.1f} ms vs deque {(time.perf_counter() - t) * 1000:.1f} ms")

    rb = RingBuffer(3)
    for x in range(1, 6):
        rb.push(x)
    print("5. ring buffer cap 3 after pushing 1..5:", rb.items(), "| also deque(maxlen=3):", list(deque(range(1, 6), maxlen=3)))
    qs = QueueViaStacks()
    for x in (1, 2, 3):
        qs.put(x)
    print("6. queue built from two stacks:", qs.get(), qs.get(), end=" "); qs.put(4); print(qs.get(), qs.get())

    print("\n7. thread-safe queues = the basis of task systems (producer/consumer with backpressure)")
    work: "queue.Queue[int | None]" = queue.Queue(maxsize=2)        # bounded: put() BLOCKS when full => backpressure
    done = []
    def consumer():
        while (item := work.get()) is not None:
            time.sleep(0.01); done.append(item * item); work.task_done()
        work.task_done()
    th = threading.Thread(target=consumer); th.start()
    for i in range(5):
        work.put(i)
    work.put(None); th.join()
    print("   consumed:", done, "| maxsize=2 stopped the producer from racing ahead of the consumer")
    pq = queue.PriorityQueue()
    for pri, job in [(3, "low"), (1, "urgent"), (2, "normal")]:
        pq.put((pri, job))
    print("   PriorityQueue order:", [pq.get()[1] for _ in range(3)], "(heap inside, see topic 06)")
    lifo = queue.LifoQueue(); lifo.put(1); lifo.put(2)
    print("   LifoQueue:", lifo.get())

    print("\nWhen: DFS/undo/parsing = stack | BFS/jobs/buffering = queue | last-N = ring buffer | next-greater / span problems = monotonic stack.")
    print("Production: queues are Redis lists/streams, SQS, RabbitMQ, Celery (section 01-backend). Always bound them and decide what happens when full.")
