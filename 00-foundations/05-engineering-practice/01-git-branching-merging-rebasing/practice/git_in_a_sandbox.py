"""Git by doing: build a THROWAWAY repo in a temp folder and watch branches, merge, rebase, conflicts, reflog rescue, bisect.

Safe: every command runs with `git -C <temp repo>` and a private identity; your real repositories and global git config are
never touched (GIT_CONFIG_GLOBAL/SYSTEM are pointed at nothing). The temp folder is deleted at the end.
Needs the `git` CLI on PATH.   Run:  python git_in_a_sandbox.py
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="git-sandbox-"))
REPO = TMP / "repo"
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "Dev", "GIT_AUTHOR_EMAIL": "dev@example.com",
       "GIT_COMMITTER_NAME": "Dev", "GIT_COMMITTER_EMAIL": "dev@example.com", "GIT_EDITOR": "true", "GIT_TERMINAL_PROMPT": "0"}


def git(*args, check=True, show=False):
    r = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, env=ENV)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    if show:
        print("   $ git " + " ".join(args)); [print("     " + l) for l in (r.stdout + r.stderr).strip().splitlines()]
    return r.stdout.strip()


def commit(file, text, msg, append=False):
    p = REPO / file
    p.write_text((p.read_text() if append and p.exists() else "") + text)
    git("add", file); git("commit", "-q", "-m", msg)


def graph():
    return git("log", "--oneline", "--graph", "--all", "--decorate")


if __name__ == "__main__":
    try:
        REPO.mkdir()
        git("init", "-q", "-b", "main")
        print("1. a commit is a SNAPSHOT + parent pointer + message, identified by a hash. A branch is just a movable label on a commit.")
        commit("app.py", "print('v1')\n", "feat: first version")
        commit("README.md", "# demo\n", "docs: add readme")
        git("branch", "feature/login")
        print("   branch list:", git("branch", "--list").replace("\n", " | "), "| HEAD ->", git("rev-parse", "--abbrev-ref", "HEAD"))
        print("   `git branch` created no files and copied nothing: only a 41-byte pointer.")

        print("\n2. diverge: main and feature each get commits")
        git("switch", "-q", "feature/login")
        commit("login.py", "def login(): ...\n", "feat: login")
        git("switch", "-q", "main")
        commit("app.py", "print('v1')\nprint('hotfix')\n", "fix: hotfix on main")
        print(graph())

        print("\n3. MERGE keeps history as it happened (adds a merge commit when both sides moved)")
        git("merge", "--no-ff", "-q", "-m", "merge feature/login", "feature/login")
        print(graph())

        print("\n4. REBASE rewrites your branch commits on top of the new base: linear history, NEW hashes (never rebase shared/pushed branches)")
        git("switch", "-q", "-c", "feature/search", "HEAD~1")        # branch from before the merge
        commit("search.py", "def search(): ...\n", "feat: search")
        before = git("rev-parse", "--short", "HEAD")
        git("rebase", "-q", "main")
        print(f"   commit 'feat: search' was {before}, after rebase onto main it is {git('rev-parse', '--short', 'HEAD')} (same change, new parent => new hash)")
        print(git("log", "--oneline", "-4"))

        print("\n5. CONFLICT: both sides edit the same line")
        git("switch", "-q", "main"); git("switch", "-q", "-c", "feat/a")
        commit("config.txt", "timeout=10\n", "chore: config a")
        git("switch", "-q", "main"); git("switch", "-q", "-c", "feat/b", "main")
        commit("config.txt", "timeout=30\n", "chore: config b")
        git("switch", "-q", "feat/a")
        r = git("merge", "feat/b", check=False)
        print("   merge output:", r.splitlines()[-1] if r else "(see status)", "| status:", git("status", "--short"))
        print("   file now contains conflict markers:")
        [print("     " + l) for l in (REPO / "config.txt").read_text().splitlines()]
        (REPO / "config.txt").write_text("timeout=20\n")               # YOU decide the final content, remove ALL markers
        git("add", "config.txt"); git("commit", "-q", "-m", "merge feat/b, timeout=20")
        print("   resolved: edit the file, `git add`, `git commit` (or `git merge --abort` / `git rebase --abort` to back out).")

        print("\n6. REFLOG rescue: you 'lost' commits with reset --hard, but git remembers where HEAD was for ~90 days")
        git("switch", "-q", "main")
        commit("secret.py", "KEEP = True\n", "feat: important work")
        lost = git("rev-parse", "--short", "HEAD")
        git("reset", "-q", "--hard", "HEAD~1")
        print(f"   after `reset --hard HEAD~1`: secret.py exists? {(REPO / 'secret.py').exists()} (commit {lost} is no longer on any branch)")
        print("   reflog top:", git("reflog", "-3").splitlines()[:2])
        git("reset", "-q", "--hard", lost)
        print("   `git reset --hard <hash from reflog>` -> secret.py back:", (REPO / "secret.py").exists())

        print("\n7. undo safely: `git revert <hash>` adds a NEW commit that reverses one (safe for shared history); `reset` rewrites (local only)")
        git("revert", "--no-edit", "HEAD")
        print("  ", git("log", "--oneline", "-2").replace("\n", " | "))

        print("\n8. cherry-pick one commit onto another branch; stash to park uncommitted work")
        git("switch", "-q", "feature/login")
        git("cherry-pick", lost)
        (REPO / "wip.txt").write_text("half done\n"); git("add", "wip.txt")
        git("stash", "push", "-q", "-m", "wip")
        print("   stashed; working tree clean:", git("status", "--short") == "", "| stash list:", git("stash", "list"))
        git("stash", "pop", "-q")

        print("\n9. bisect: binary-search history for the commit that broke something (log2 n steps instead of n)")
        git("switch", "-q", "-c", "bisect-demo", "main")
        for i in range(1, 9):
            commit("value.txt", f"{'BAD' if i >= 6 else 'ok'} {i}\n", f"change {i}")
        git("bisect", "start", "HEAD", "HEAD~7")
        out = git("bisect", "run", "python", "-c", "import sys; sys.exit(1 if 'BAD' in open('value.txt').read() else 0)", check=False)
        first_bad = [l for l in out.splitlines() if "is the first bad commit" in l]
        bad_hash = first_bad[0].split()[0] if first_bad else None
        print("   first bad commit:", git("log", "-1", "--format=%h %s", bad_hash) if bad_hash else out.splitlines()[-1], "(expected 'change 6')")
        git("bisect", "reset")

        print("\nCheat sheet")
        print("""   git status / diff / log --oneline --graph --all    look before you act
   git switch -c name         new branch      | git restore file   discard working changes
   git add -p                 stage hunks     | git commit --amend  fix the last LOCAL commit
   git fetch (safe) vs pull (fetch + merge/rebase)   | git pull --rebase keeps history linear
   git rebase -i HEAD~n       squash/reorder/reword (interactive: run in your own terminal)
   git push --force-with-lease (never plain --force, never on main)
   .gitignore secrets/venvs/build output; if a secret was committed, ROTATE it (history keeps it)""")
        print("Workflow: small branches off main -> commits with conventional messages (feat:/fix:/docs:/chore:) -> PR -> review -> squash or merge -> delete branch.")
        print("Rules: commit often, small and focused | never rewrite history others have pulled | pull before you push | resolve conflicts by understanding both sides, then run the tests.")
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
        print("\n(sandbox deleted)")
