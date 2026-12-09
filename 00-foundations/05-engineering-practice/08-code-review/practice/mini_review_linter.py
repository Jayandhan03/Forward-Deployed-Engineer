"""Code review: what to look for, how to say it, and a tiny AST linter that catches the mechanical things so humans can review the rest.

Let machines review style and simple bugs (ruff, mypy, tests, CI). Humans review DESIGN, correctness, security, naming, and whether
the change solves the right problem. This script runs a mini linter over a deliberately flawed snippet, then prints the review playbook.
Run:  python mini_review_linter.py   (stdlib only)
"""

import ast
import textwrap

SNIPPET = textwrap.dedent('''
    import os, sys
    import requests

    API_KEY = "sk-live-123456789"

    def get_user(id, cache={}):
        try:
            r = requests.get("http://api.example.com/users/" + str(id))
            data = r.json()
            cache[id] = data
            return data
        except:
            pass

    def process(items, flag, mode, verbose, retries, timeout):
        result = []
        for i in range(len(items)):
            if items[i] != None:
                if flag:
                    if mode == "a":
                        if verbose:
                            result.append(items[i] * 2)
        return result

    def run_query(db, name):
        return db.execute("SELECT * FROM users WHERE name = '%s'" % name)
''')

MAX_LINES, MAX_PARAMS, MAX_DEPTH = 30, 4, 3


def depth(node, d=0):
    kids = [depth(c, d + 1) if isinstance(c, (ast.If, ast.For, ast.While, ast.Try, ast.With)) else depth(c, d) for c in ast.iter_child_nodes(node)]
    return max([d] + kids)


def lint(src):
    tree, findings = ast.parse(src), []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append((line, "BUG", "bare `except:` swallows everything, even KeyboardInterrupt. Catch specific errors and log."))
            if all(isinstance(s, ast.Pass) for s in node.body):
                findings.append((line, "BUG", "`except: pass` silently hides failures: the caller can't tell the call failed."))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in node.args.defaults:
                if isinstance(d, (ast.List, ast.Dict, ast.Set)):
                    findings.append((line, "BUG", f"mutable default argument in `{node.name}`: shared across calls."))
            n_params = len(node.args.args)
            if n_params > MAX_PARAMS:
                findings.append((line, "DESIGN", f"`{node.name}` takes {n_params} parameters (> {MAX_PARAMS}): group them in a dataclass or split the function."))
            length = node.end_lineno - node.lineno + 1
            if length > MAX_LINES:
                findings.append((line, "DESIGN", f"`{node.name}` is {length} lines: extract helpers."))
            if depth(node) > MAX_DEPTH:
                findings.append((line, "READABILITY", f"`{node.name}` nests {depth(node)} levels deep: use guard clauses / early returns."))
            if node.args.args and any(a.arg in ("id", "type", "list", "dict", "str", "input") for a in node.args.args):
                findings.append((line, "NIT", f"parameter in `{node.name}` shadows a builtin (`id`, `type` ...): rename."))
        if isinstance(node, ast.Compare) and any(isinstance(op, (ast.Eq, ast.NotEq)) for op in node.ops):
            if any(isinstance(c, ast.Constant) and c.value is None for c in node.comparators):
                findings.append((line, "NIT", "compare with None using `is` / `is not`, not ==/!=."))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "range":
            if node.args and isinstance(node.args[0], ast.Call) and getattr(node.args[0].func, "id", "") == "len":
                findings.append((line, "NIT", "`range(len(x))` + indexing: iterate directly (`for item in x`) or use enumerate."))
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            name = getattr(node.targets[0], "id", "")
            if any(k in name.upper() for k in ("KEY", "SECRET", "TOKEN", "PASSWORD")) and len(node.value.value) > 8:
                findings.append((line, "SECURITY", f"hard-coded secret in `{name}`: load from env/secret manager and ROTATE the leaked one (it is now in git history)."))
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod) and isinstance(node.left, ast.Constant) and isinstance(node.left.value, str):
            if "SELECT" in node.left.value.upper() or "INSERT" in node.left.value.upper():
                findings.append((line, "SECURITY", "SQL built with string formatting: injection risk. Use parameterised queries (`execute(sql, params)`)."))
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.startswith("http://") and "example" not in node.value.replace("example.com", ""):
            findings.append((line, "SECURITY", "plain http:// URL: use https."))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get" and getattr(node.func.value, "id", "") == "requests":
            if not any(k.arg == "timeout" for k in node.keywords):
                findings.append((line, "BUG", "`requests.get` without a timeout can hang forever. Always set timeout=."))
    imports = [n for n in ast.walk(tree) if isinstance(n, ast.Import) for _ in n.names]
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name.split(".")[0] not in used:
                    findings.append((n.lineno, "NIT", f"unused import `{a.name}`."))
    return sorted(set(findings))


if __name__ == "__main__":
    print("1. a deliberately flawed snippet reviewed by the mini linter\n")
    findings = lint(SNIPPET)
    order = {"SECURITY": 0, "BUG": 1, "DESIGN": 2, "READABILITY": 3, "NIT": 4}
    for line, kind, msg in sorted(findings, key=lambda f: (order[f[1]], f[0])):
        print(f"   line {line:>2}  [{kind:<11}] {msg}")
    print(f"\n   {len(findings)} findings. A real tool (ruff) finds most of these automatically: `ruff check .` in CI + pre-commit,")
    print("   `mypy`/`pyright` for types, `bandit` for security smells, `pip-audit` for vulnerable dependencies, `gitleaks` for secrets.")

    print("""
2. what a HUMAN reviewer should focus on (in this order)
   1) Does it solve the right problem? Read the PR description / ticket first. Is scope too big? Ask to split.
   2) Correctness and edge cases: empty/None/huge input, failure paths, concurrency, idempotency, off-by-one, time zones, money as floats.
   3) Security: authn/authz on every endpoint, input validation, SQL/command injection, secrets, PII in logs, SSRF, dependency changes.
   4) Design: right place for this logic? new abstraction justified? coupling, naming, public API shape, backward compatibility, migrations safe?
   5) Tests: do they fail without the change? do they cover the unhappy paths? are they readable and not over-mocked?
   6) Operability: logs/metrics/alerts for new failure modes, config via env, rollout/rollback plan, DB migration locks, performance (N+1, missing index).
   7) Readability: could a new teammate follow this? Style nits are the linter's job: don't spend human attention on them.

3. GIVING a review
   - Review the CODE, not the person. Ask questions ("what happens if X is empty?") before asserting. Explain WHY, suggest an alternative.
   - Label severity: [blocking] must fix | [suggestion] take it or leave it | [nit] trivial | [question] I don't understand | [praise] call out good work.
   - Be specific and small. Approve when it is better than what exists and safe, don't hold out for your personal style.
   - Review promptly (same day): slow reviews are expensive. Large PRs get skimmed: ask for smaller ones.

4. RECEIVING a review
   - Keep PRs small (< ~400 lines), one purpose, with a clear description: what, why, how tested, screenshots/curl for APIs, risks.
   - Self-review the diff first. Don't take comments personally; assume good intent. Answer every thread (fixed / won't fix because ...).
   - If you disagree, give evidence, or take it to a quick call. If it's taste, defer. Never force-push over review history without telling people.
   - Re-request review after changes; resolve threads only when addressed.

5. PR checklist before you ask for review
   [ ] tests added/updated and passing  [ ] linter/types clean  [ ] no secrets, no debug prints, no commented-out code
   [ ] migrations reversible/safe  [ ] docs/changelog updated  [ ] feature flag or rollback plan for risky changes  [ ] description explains WHY""")
    print("As an FDE you also review customer code, scripts and configs: same list, but lead with security, data safety (backups, destructive operations) and")
    print("operability, because you may not be there when it runs.")
