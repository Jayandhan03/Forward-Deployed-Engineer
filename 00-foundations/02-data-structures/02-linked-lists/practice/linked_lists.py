"""Linked lists: nodes joined by pointers. O(1) insert/delete AT a known node, O(n) to find it, poor cache locality.

In practice you rarely write one in Python (deque / list win), but the pointer-juggling patterns (reverse, cycle detect,
fast/slow pointers, sentinels) show up in interviews and inside LRU caches, allocators and OS queues.
Run:  python linked_lists.py   (stdlib only)
"""


class Node:
    __slots__ = ("val", "next")
    def __init__(self, val, next=None):
        self.val, self.next = val, next


class LinkedList:
    def __init__(self, items=()):
        self.head = None
        self.size = 0
        for x in reversed(list(items)):
            self.push_front(x)
    def push_front(self, x):                    # O(1)
        self.head = Node(x, self.head); self.size += 1
    def append(self, x):                        # O(n) without a tail pointer
        node = Node(x)
        if not self.head:
            self.head = node
        else:
            cur = self.head
            while cur.next:
                cur = cur.next
            cur.next = node
        self.size += 1
    def remove(self, x):                        # O(n) to find, O(1) to unlink
        dummy = Node(None, self.head)           # sentinel: no special case for removing the head
        prev = dummy
        while prev.next:
            if prev.next.val == x:
                prev.next = prev.next.next; self.size -= 1
                break
            prev = prev.next
        self.head = dummy.next
    def reverse(self):                          # O(n) time, O(1) space: flip each pointer
        prev, cur = None, self.head
        while cur:
            cur.next, prev, cur = prev, cur, cur.next
        self.head = prev
    def __iter__(self):
        cur = self.head
        while cur:
            yield cur.val; cur = cur.next
    def __repr__(self):
        return " -> ".join(map(str, self)) + " -> None"


def has_cycle(head) -> bool:
    """Floyd's tortoise and hare: fast moves 2, slow moves 1; they meet iff there is a cycle. O(n) time, O(1) space."""
    slow = fast = head
    while fast and fast.next:
        slow, fast = slow.next, fast.next.next
        if slow is fast:
            return True
    return False


def middle(head):
    slow = fast = head
    while fast and fast.next:
        slow, fast = slow.next, fast.next.next
    return slow.val


def merge_sorted(a, b):
    """Merge two sorted lists using a sentinel."""
    dummy = tail = Node(None)
    while a and b:
        if a.val <= b.val:
            tail.next, a = a, a.next
        else:
            tail.next, b = b, b.next
        tail = tail.next
    tail.next = a or b
    return dummy.next


class DNode:
    __slots__ = ("val", "prev", "next")
    def __init__(self, val):
        self.val, self.prev, self.next = val, None, None


class DoublyLinkedList:
    """Doubly linked with sentinels: O(1) unlink of ANY node you hold a reference to (the trick behind an LRU cache)."""
    def __init__(self):
        self.head, self.tail = DNode(None), DNode(None)
        self.head.next, self.tail.prev = self.tail, self.head
    def add_front(self, node):
        node.next, node.prev = self.head.next, self.head
        self.head.next.prev = node; self.head.next = node
    def unlink(self, node):
        node.prev.next, node.next.prev = node.next, node.prev
    def __iter__(self):
        cur = self.head.next
        while cur is not self.tail:
            yield cur.val; cur = cur.next


if __name__ == "__main__":
    ll = LinkedList([1, 2, 3, 4])
    ll.append(5); ll.push_front(0)
    print("1. build:", ll, "| size", ll.size)
    ll.remove(0); ll.remove(3); ll.remove(99)
    print("2. remove 0 (head, thanks to sentinel), 3, and a missing 99:", ll)
    ll.reverse()
    print("3. reverse in place:", ll)
    print("4. middle via fast/slow:", middle(LinkedList(range(1, 6)).head), "(of 1..5)")
    m = merge_sorted(LinkedList([1, 4, 6]).head, LinkedList([2, 3, 7]).head)
    out = []
    while m:
        out.append(m.val); m = m.next
    print("5. merge two sorted lists:", out)

    cyc = LinkedList([1, 2, 3, 4])
    tail = cyc.head
    while tail.next:
        tail = tail.next
    print("6. cycle detect before:", has_cycle(cyc.head), end=" ")
    tail.next = cyc.head.next                    # 4 -> 2 creates a loop
    print("| after linking 4 -> 2:", has_cycle(cyc.head))

    d = DoublyLinkedList()
    nodes = [DNode(x) for x in "abc"]
    for n in nodes:
        d.add_front(n)
    d.unlink(nodes[1])                           # O(1): we hold the node, no search
    print("7. doubly linked, unlinked 'b' in O(1):", list(d))

    print("\nArray vs linked list: index O(1) vs O(n) | insert at known node O(n) vs O(1) | memory: pointers + object per node | cache: contiguous")
    print("vs scattered. Python reality: list/deque beat a hand-rolled linked list almost always; the pointer patterns are what to retain.")
    print("Bugs to watch: losing the rest of the list when rewiring (save .next first) | off-by-one at head/tail (use sentinels) | cycles.")
