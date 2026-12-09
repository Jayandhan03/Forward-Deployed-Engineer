"""Debugging with a real debugger: pdb (scripted so it runs unattended), post-mortem, conditional breakpoints, and the
scientific method for bugs.

Interactive use: put `breakpoint()` in code (or run `python -m pdb script.py`), or use VS Code's debugger (F5, click the gutter).
pdb commands: n(ext over) s(tep into) c(ontinue) r(eturn out) l(ist) ll p expr pp expr w(here) u/d (stack up/down) b line [, cond]
              cl(ear) q(uit) !stmt (run Python) interact (open a REPL here).
Here we DRIVE pdb with canned commands so you can see what a session looks like.
Run:  python debugging_toolkit.py   (stdlib only)
"""

import io
import pdb
import re
import sys
import traceback


def average(nums):
    total = 0
    for n in nums:
        total += n
    return total / len(nums)            # BUG: ZeroDivisionError on empty input


def apply_discount(price, pct):
    discounted = price * (1 - pct)      # BUG: caller passed 20 instead of 0.20
    return round(discounted, 2)


class EchoPdb(pdb.Pdb):
    """Pdb that echoes each scripted command after the prompt, so the transcript reads like a real session."""
    def precmd(self, line):
        if not line.startswith("_pdbcmd"):        # newer Pythons feed pdb internal pseudo-commands through precmd; hide them
            self.stdout.write(line + "\n")
        return line


def session(commands, func, *args):
    """Run func under pdb with scripted input; return the transcript (what you would have seen and typed)."""
    out = io.StringIO()
    dbg = EchoPdb(stdin=io.StringIO("\n".join(commands) + "\n"), stdout=out)
    dbg.use_rawinput = False
    dbg.prompt = "(Pdb) "
    try:
        dbg.runcall(func, *args)
    except Exception as e:                  # noqa: BLE001
        out.write(f"[exception escaped: {type(e).__name__}: {e}]\n")
    return out.getvalue()


def show(title, text, keep=14):
    print(title)
    text = re.sub(r"[A-Za-z]:[^\s'\"]*?debugging_toolkit\.py", "debugging_toolkit.py", text, flags=re.I)
    lines = [l for l in text.splitlines() if l.strip()]
    for l in lines[:keep]:
        print("   | " + l[:110])
    if len(lines) > keep:
        print(f"   | ... ({len(lines) - keep} more lines)")


if __name__ == "__main__":
    print("1. step through a function: n (next line), p (print), pp, l (list), c (continue)")
    show("   session: stopped on the first line of average([4, 6]); inspect and step", session(["p nums", "n", "n", "n", "p total", "n", "n", "p total", "c"], average, [4, 6]), 22)

    print("\n2. conditional breakpoint: stop ONLY when something odd happens (the loop runs 1,000,000 times, you want the 3rd bad row)")
    rows = [{"id": i, "price": 10 if i != 3 else -1} for i in range(6)]
    def process(rows):
        out = []
        for r in rows:
            out.append(r["price"] * 2)
        return out
    show("   `b <line of out.append>, r['price'] < 0`, then c, p r (stops only for the bad row):",session(["b %d, r['price'] < 0" % (process.__code__.co_firstlineno + 3), "c", "p r", "p out", "c"], process, rows))
    print("   (in VS Code: right-click the gutter dot -> Add Conditional Breakpoint / Logpoint, which prints without stopping)")

    print("\n3. post-mortem: the program already crashed; open the debugger AT the failing frame and look at the locals")
    try:
        average([])
    except ZeroDivisionError:
        tb = sys.exc_info()[2]
        out = io.StringIO()
        d = EchoPdb(stdin=io.StringIO("p nums\np total\nw\nq\n"), stdout=out)
        d.use_rawinput = False
        d.reset(); d.interaction(None, tb)
        show("   pdb.post_mortem on average([]):", out.getvalue(), 10)
    print("   In a terminal: `python -m pdb -c continue script.py` drops into post-mortem automatically on an uncaught exception.")
    print("   In pytest: `pytest --pdb` opens the debugger at the first failure; `-x` stops on it; `--lf` re-runs only the last failures.")

    print("\n4. read the traceback FIRST: bottom line = what, frames above = where (most recent call last)")
    try:
        apply_discount("19.99", 0.2)
    except TypeError:
        for l in traceback.format_exc().splitlines()[-4:]:
            print("   " + l)

    print("\n5. a logic bug (no exception!): discount of 20 instead of 0.20 gives a negative price. Print-debugging vs debugger:")
    print("   apply_discount(100, 20) =", apply_discount(100, 20), "<- the debugger shows `pct = 20` and `1 - pct = -19` in one look at the locals")
    show("   session:", session(["p price, pct", "p 1 - pct", "n", "p discounted", "c"], apply_discount, 100, 20), 10)

    print("\n6. the scientific method (use it BEFORE you open any tool)")
    print("""   1) Reproduce: smallest input that fails every time. If it's flaky, find what varies (time, order, concurrency, data).
   2) Read the error and traceback carefully: the message usually names the cause.
   3) Hypothesise ONE specific cause and decide what you'd observe if it's true.
   4) Test it: a breakpoint, a log line, an assert, a unit test. Change ONE thing at a time.
   5) Bisect the problem space: which commit (git bisect)? which half of the pipeline? which input row? comment out half the code.
   6) Fix the cause, write a test that fails before and passes after, and remove debugging code.""")

    print("\n7. other debugging tools you will use")
    print("""   logging at DEBUG with request ids (see 01-backend/09)  | `python -X faulthandler` / faulthandler.dump_traceback_later for hangs
   `python -m trace`, `sys.settrace`: rarely            | py-spy dump --pid N: where is a running/stuck process right now (no restart)
   asyncio: PYTHONASYNCIODEBUG=1 or asyncio.run(debug=True) flags slow callbacks and never-awaited coroutines
   remote/containers: debugpy listens on a port and VS Code attaches (`python -m debugpy --listen 5678 --wait-for-client app.py`)
   rubber duck: explain the bug out loud; half of bugs die at "and then it should..." """)
    print("Never debug in production by adding prints and redeploying blindly: reproduce locally or use logs/traces/py-spy. Never leave breakpoint() in committed code")
    print("(set PYTHONBREAKPOINT=0 in CI/prod to turn every breakpoint() into a no-op as a safety net).")
