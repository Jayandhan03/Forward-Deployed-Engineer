"""Type hints: documentation + tooling (mypy/pyright/IDE) that Python IGNORES at runtime... unless a library reads them.

Pydantic, FastAPI, dataclasses and SQLAlchemy 2.0 DO read annotations at runtime, which is why this matters for backend.
Run:  python type_hints_in_practice.py   (stdlib only; to type-check: pip install mypy; mypy type_hints_in_practice.py)
"""

from dataclasses import dataclass
from typing import Any, Callable, Final, Literal, NotRequired, Optional, Protocol, TypedDict, TypeVar, get_type_hints, overload, runtime_checkable
from collections.abc import Iterable, Mapping, Sequence

print("1. hints are not enforced at runtime")
def double(n: int) -> int:
    return n * 2
print("   double('ab') ->", double("ab"), "(no error; a type checker would flag it BEFORE you run)")
print("   stored in:", double.__annotations__)

print("\n2. modern syntax (3.10+): list[int], dict[str, int], X | None, no need for typing.List / Optional")
def first(xs: Sequence[int], default: int | None = None) -> int | None:
    return xs[0] if xs else default
print("  ", first([5]), first([]))
print("   accept the most general type you need (Iterable/Mapping/Sequence), return the most specific")

print("\n3. TypedDict for JSON-shaped dicts, Literal for fixed choices")
class User(TypedDict):
    id: int
    name: str
    email: NotRequired[str]
u: User = {"id": 1, "name": "ann"}
Mode = Literal["r", "w"]
def open_it(mode: Mode) -> str:
    return mode
print("  ", u, open_it("r"), "(open_it('x') is a checker error)")

print("\n4. generics: TypeVar keeps the relationship between input and output types")
T = TypeVar("T")
def head(xs: list[T]) -> T:
    return xs[0]
print("   head([1,2]) -> int, head(['a']) -> str:", head([1, 2]), head(["a"]))
class Stack[T]:                                # 3.12 syntax; older: class Stack(Generic[T])
    def __init__(self) -> None:
        self.items: list[T] = []
    def push(self, x: T) -> None:
        self.items.append(x)
    def pop(self) -> T:
        return self.items.pop()
s = Stack[int](); s.push(1)
print("   Stack[int]:", s.pop())

print("\n5. Protocol = structural typing ('duck typing' the checker understands); no inheritance needed")
@runtime_checkable
class Closeable(Protocol):
    def close(self) -> None: ...
class Conn:
    def close(self) -> None: print("   closed")
def shutdown(x: Closeable) -> None:
    x.close()
shutdown(Conn())
print("   isinstance(Conn(), Closeable):", isinstance(Conn(), Closeable))

print("\n6. Callable, Final, overload, Any")
Handler = Callable[[str, int], bool]
def run(h: Handler) -> bool:
    return h("a", 1)
print("   Callable:", run(lambda s, n: len(s) == n))
MAX: Final = 10
@overload
def parse(x: str) -> int: ...
@overload
def parse(x: bytes) -> str: ...
def parse(x: Any) -> Any:
    return int(x) if isinstance(x, str) else x.decode()
print("   overload:", parse("7"), parse(b"hi"), "| Any turns the checker off for that value: use sparingly")

print("\n7. runtime use: libraries read annotations. This is the FastAPI/Pydantic trick in 6 lines")
@dataclass
class Item:
    name: str
    qty: int
def build(cls, raw: Mapping[str, str]):
    hints = get_type_hints(cls)
    return cls(**{k: hints[k](v) for k, v in raw.items()})     # coerce each field using its annotation
print("   ", build(Item, {"name": "pen", "qty": "3"}))

print("\n8. narrowing: checkers understand isinstance / `is None` / early return")
def length(x: str | list[int] | None) -> int:
    if x is None:
        return 0
    if isinstance(x, str):
        return len(x)
    return len(x)
print("  ", length(None), length("abc"), length([1, 2]))

print("\nIn practice: annotate function signatures and public APIs (not every local) | run mypy/pyright in CI | use Pydantic for")
print("validation at boundaries (hints alone don't validate) | avoid Any/cast | `from __future__ import annotations` defers evaluation.")
