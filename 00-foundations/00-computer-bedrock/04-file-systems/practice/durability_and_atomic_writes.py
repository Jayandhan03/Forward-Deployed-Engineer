"""What "saving a file" really does: buffers, the page cache, fsync, atomic rename, links, disk space.

write() does NOT put bytes on disk. Path: your buffer -> (flush) -> OS page cache in RAM -> (fsync) -> disk.
Pull the plug after write() and the data can vanish. Databases call fsync before saying "committed".
Atomic update = write a temp file, fsync it, then rename over the target (rename is atomic on one filesystem).

Run:  python durability_and_atomic_writes.py      (stdlib only; symlink part needs permission on Windows)
"""

import json
import os
import shutil
import tempfile
import time
from pathlib import Path

work = Path(tempfile.mkdtemp(prefix="fsdemo_"))


def atomic_write(path: Path, data: str) -> None:
    """Readers see the OLD complete file or the NEW complete file, never a half-written one."""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(data)
        f.flush()                                         # Python buffer -> OS
        os.fsync(f.fileno())                              # OS page cache -> disk
    os.replace(tmp, path)                                 # atomic swap (os.rename fails on Windows if target exists)
    if os.name == "posix":                                # also fsync the directory so the rename itself is durable
        dfd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)


def naive_write(path: Path, data: str, crash_halfway: bool) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(data[: len(data) // 2])
        if crash_halfway:
            raise RuntimeError("power cut / process killed mid-write")
        f.write(data[len(data) // 2:])


if __name__ == "__main__":
    print("1. buffered vs flushed vs fsynced writes (1000 small writes):")
    p = work / "log.txt"
    for label, mode in [("buffered (default)", "none"), ("flush() each write", "flush"), ("fsync() each write", "fsync")]:
        t = time.perf_counter()
        with open(p, "w") as f:
            for i in range(1000):
                f.write("x" * 100 + "\n")
                if mode in ("flush", "fsync"):
                    f.flush()
                if mode == "fsync":
                    os.fsync(f.fileno())
        print(f"   {label:20} {(time.perf_counter() - t) * 1000:8.1f} ms")
    print("   fsync is slow because it waits for the physical device. Durability costs time: group commits, WAL.")

    print("\n2. crash in the middle of a naive overwrite corrupts the file:")
    cfg = work / "config.json"
    cfg.write_text(json.dumps({"version": 1, "features": ["a", "b", "c"]}))
    try:
        naive_write(cfg, json.dumps({"version": 2, "features": ["a", "b", "c", "d"]}), crash_halfway=True)
    except RuntimeError as e:
        print("   crash:", e)
    try:
        json.loads(cfg.read_text())
    except json.JSONDecodeError:
        print("   config.json is now CORRUPT (old data truncated, new data incomplete):", repr(cfg.read_text()))

    print("\n3. atomic write-then-rename survives the same crash:")
    cfg.write_text(json.dumps({"version": 1}))
    tmp = cfg.with_name("config.json.tmp")
    try:
        tmp.write_text('{"version": 2, "feat')               # crash while writing the TEMP file
        raise RuntimeError("crash before rename")
    except RuntimeError as e:
        print("   crash:", e, "| original intact:", json.loads(cfg.read_text()))
    atomic_write(cfg, json.dumps({"version": 2}))
    print("   after a successful atomic_write:", json.loads(cfg.read_text()), "| leftover tmp:", tmp.exists())

    print("\n4. inodes, hard links, symlinks: a name is just a directory entry pointing at an inode")
    a = work / "a.txt"
    a.write_text("hello")
    b = work / "b.txt"
    os.link(a, b)                                         # hard link: second name, SAME inode/data
    print(f"   a.txt inode {a.stat().st_ino} == b.txt inode {b.stat().st_ino}, link count {a.stat().st_nlink}")
    a.unlink()
    print("   deleted a.txt; b.txt still has data:", b.read_text(), "(data is freed only when the LAST name + open handle go)")
    try:
        s = work / "s.txt"
        os.symlink(b, s)                                  # symlink: a tiny file containing a PATH; breaks if target moves
        b.unlink()
        print("   symlink after target deleted -> exists():", s.exists(), "(dangling), is_symlink():", s.is_symlink())
    except OSError as e:
        print("   symlink skipped (needs Developer Mode/admin on Windows):", type(e).__name__)

    print("\n5. paths: Windows vs POSIX, and always use pathlib")
    from pathlib import PurePosixPath, PureWindowsPath
    print("   ", PureWindowsPath("C:/data/logs/app.log").parts, "|", PurePosixPath("/data/logs/app.log").parts)
    print("    join the safe way:", Path("data") / "logs" / "app.log", "| never string-concat with '/' or '\\\\'")

    print("\n6. disk space is a resource you can run out of:")
    total, used, free = shutil.disk_usage(work)
    print(f"   this disk: {total / 1e9:.0f} GB total, {free / 1e9:.0f} GB free ({100 * free / total:.0f}%)")
    print("   'No space left on device' also happens when INODES run out (millions of tiny files). Monitor both.")

    shutil.rmtree(work)
    print("\nRules: never write config/state in place (temp + fsync + rename) | fsync only what must survive a crash |")
    print("expect partial files after crashes | use a database for anything transactional | SSDs: fast random access but")
    print("write amplification; HDDs: sequential is king | log rotation + disk alerts prevent 'disk full' outages.")
