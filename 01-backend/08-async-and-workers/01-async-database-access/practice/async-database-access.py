"""Async database access: SQLAlchemy 2.x AsyncSession, concurrency with gather, and not blocking the loop.

Why async: while one request waits on the DB/network, the event loop serves others, so one process handles
thousands of slow-I/O requests. It does NOT make CPU work or a single query faster.
Rule: async ALL the way down (async route -> async session -> async driver). One blocking call (time.sleep,
requests.get, a sync DB driver) freezes every request on that loop.

Driver per DB: Postgres `postgresql+asyncpg://`, SQLite here `sqlite+aiosqlite://`.
Needs: pip install "sqlalchemy[asyncio]" aiosqlite      Run:  python async-database-access.py
"""

import asyncio
import time

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, selectinload, relationship
from sqlalchemy import ForeignKey


class Base(DeclarativeBase):
    pass


class Author(Base):
    __tablename__ = "authors"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    books: Mapped[list["Book"]] = relationship(back_populates="author")


class Book(Base):
    __tablename__ = "books"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id"))
    author: Mapped[Author] = relationship(back_populates="books")


# expire_on_commit=False: after commit, attributes stay loaded (async can't lazy-refresh them implicitly)
engine = create_async_engine("sqlite+aiosqlite:///:memory:")
Session = async_sessionmaker(engine, expire_on_commit=False)


async def get_session():
    """FastAPI dependency: one session per request, closed afterwards."""
    async with Session() as session:
        yield session


async def slow_io(label: str, delay: float) -> str:
    await asyncio.sleep(delay)                           # stands in for a DB / HTTP call
    return label


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)    # sync-only APIs go through run_sync

    async with Session() as s:
        async with s.begin():                            # transaction: commit on success, rollback on error
            s.add_all([Author(name=f"a{i}", books=[Book(title=f"b{i}{j}") for j in range(2)]) for i in range(3)])

    print("1. basic async query:")
    async with Session() as s:
        authors = (await s.scalars(select(Author))).all()          # note the await on execution
        print("  ", [a.name for a in authors])

    print("\n2. lazy loading does NOT work in async (raises MissingGreenlet, wrapped in StatementError): eager-load explicitly")
    async with Session() as s:
        a = (await s.scalars(select(Author).limit(1))).one()
        try:
            _ = a.books
        except Exception as e:
            print("   lazy access ->", type(e).__name__)
        a = (await s.scalars(select(Author).options(selectinload(Author.books)).limit(1))).one()
        print("   with selectinload ->", [b.title for b in a.books])

    print("\n3. concurrency: 5 independent waits of 0.2s")
    t = time.perf_counter()
    for i in range(5):
        await slow_io(str(i), 0.2)
    print(f"   sequential : {time.perf_counter() - t:.2f}s")
    t = time.perf_counter()
    await asyncio.gather(*(slow_io(str(i), 0.2) for i in range(5)))
    print(f"   gather     : {time.perf_counter() - t:.2f}s")
    print("   NOTE: one AsyncSession can't run queries concurrently; use one session per concurrent task.")

    print("\n4. a blocking call freezes the whole loop; to_thread offloads it:")
    ticks = 0

    async def ticker():
        nonlocal ticks
        while True:
            await asyncio.sleep(0.05)
            ticks += 1

    task = asyncio.create_task(ticker())
    await asyncio.sleep(0)
    time.sleep(0.5)                                      # BAD: blocks the loop
    await asyncio.sleep(0)
    blocked_ticks = ticks
    await asyncio.to_thread(time.sleep, 0.5)             # GOOD: runs in a thread, loop keeps going
    print(f"   ticks while blocked: {blocked_ticks} | ticks during to_thread: {ticks - blocked_ticks}")
    task.cancel()

    async with engine.connect() as conn:
        print("\n5. Postgres: set pool_size/max_overflow and pool_pre_ping=True on create_async_engine")
        print("   raw SQL still allowed:", (await conn.execute(text("select 1"))).scalar())

    print("\nWhen: I/O-bound APIs (DB, HTTP calls, LLM calls). Skip when CPU-bound (use workers/processes).")
    print("Rules: async driver + AsyncSession | eager-load relationships | session per request/task | expire_on_commit=False")
    print("| gather for independent I/O (bound it with a Semaphore) | to_thread for unavoidable blocking calls.")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
