#!/usr/bin/env bash
# The command line: navigation, pipes, redirection, exit codes, text tools, env vars, small scripts.
# Run:  bash cli_cheatsheet.sh        (Git Bash / WSL / Linux / macOS; PowerShell equivalents are noted in comments)
# Everything happens inside a temp directory that is deleted at the end.

set -euo pipefail        # -e stop on error | -u error on unset variable | -o pipefail a pipe fails if ANY stage fails
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT; cd "$WORK"
say() { printf '\n== %s\n' "$*"; }

say "1. navigation (PowerShell: Get-Location, Set-Location, Get-ChildItem)"
mkdir -p project/src project/logs
touch project/src/app.py project/src/util.py project/README.md
pwd; ls project; ls -la project | head -4
echo "tree-ish:"; find project -type f | sort

say "2. three streams: stdin (0), stdout (1), stderr (2). Redirect them separately."
ls project nope_does_not_exist > out.txt 2> err.txt || true      # > overwrite  2> stderr to a file
echo "stdout captured: $(wc -l < out.txt) lines | stderr captured: $(cat err.txt | head -c 40)..."
echo "first"  >  log.txt                                         # > truncate
echo "second" >> log.txt                                         # >> append
cat log.txt
ls nope 2>&1 | head -1 || true                                   # 2>&1 merges stderr into stdout (before the pipe)
ls nope 2>/dev/null || echo "(errors hidden with 2>/dev/null; PowerShell: 2>\$null)"

say "3. pipes: small tools, each doing one thing, connected by |"
cat > access.log <<'EOF'
10.0.0.1 GET /home 200
10.0.0.2 GET /api/users 200
10.0.0.1 GET /api/users 500
10.0.0.3 POST /api/orders 201
10.0.0.2 GET /api/users 500
10.0.0.1 GET /home 200
EOF
echo "requests per IP:";            awk '{print $1}' access.log | sort | uniq -c | sort -rn
echo "5xx lines:";                  grep -E ' 5[0-9]{2}$' access.log
echo "count of 200s:";              grep -c ' 200$' access.log
echo "most requested path:";        awk '{print $3}' access.log | sort | uniq -c | sort -rn | head -1
echo "column 3 uppercased:";        cut -d' ' -f3 access.log | tr 'a-z' 'A-Z' | head -2

say "4. exit codes: 0 = success. \$? holds the last one. && runs next only on success, || only on failure."
true;  echo "true  -> $?"
false || echo "false -> non-zero, so the || branch ran"
grep -q "/home" access.log && echo "grep found /home (exit 0)"
grep -q "/nothing" access.log || echo "grep did not find /nothing (exit 1)"

say "5. find / sed / xargs"
find project -name "*.py" | xargs -n1 basename
sed 's/GET/FETCH/' access.log | head -2
sed -i.bak 's/500/503/' access.log && grep -c 503 access.log   # -i edits in place (keep a .bak!)

say "6. environment variables and PATH"
export GREETING="hello"
bash -c 'echo "child sees GREETING=$GREETING"'                 # exported -> inherited by child processes
unexported=secret
bash -c 'echo "child sees unexported=${unexported:-<nothing>}"'
echo "PATH has $(echo "$PATH" | tr ':' '\n' | wc -l) entries; first match for 'bash': $(command -v bash)"
MY_FLAG=on bash -c 'echo "one-shot variable for a single command: $MY_FLAG"'

say "7. job control and subshells"
sleep 0.2 &                                                    # & = run in background
pid=$!; echo "started background job pid $pid"; wait "$pid"; echo "waited, exit $?"
( cd project && pwd )                                          # subshell: cd doesn't leak out
pwd

say "8. a tiny, safe script: arguments, functions, quoting, loops, error handling"
cat > count_lines.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
usage() { echo "usage: $0 FILE..." >&2; exit 2; }
[ $# -ge 1 ] || usage
for f in "$@"; do                       # "$@" keeps arguments with spaces intact: ALWAYS quote variables
  if [ ! -f "$f" ]; then echo "skip: $f not found" >&2; continue; fi
  printf '%s: %s lines\n' "$f" "$(wc -l < "$f")"
done
EOF
chmod +x count_lines.sh
./count_lines.sh access.log log.txt missing.txt
./count_lines.sh || echo "exit code was $? (usage error)"

say "9. trap: clean up even when the script fails (same idea as try/finally and graceful shutdown)"
( trap 'echo "cleanup ran"' EXIT; echo "doing work"; exit 0 )   # inner trap; the outer one removes the temp dir

echo
echo "Cheat sheet: cd ls pwd mkdir cp mv rm | cat less head tail -f | grep -E | sort uniq -c | awk cut tr sed | find xargs |"
echo "curl -sS -o /dev/null -w '%{http_code}' URL | jq '.a.b' (JSON) | ps/top/kill | df -h du -sh | tar -czf | chmod chown."
echo "Rules: quote \"\$vars\" | set -euo pipefail in scripts | never rm -rf with an unchecked variable | read the man page"
echo "(man x / x --help) | pipelines beat loops | for anything over ~50 lines or with logic, use Python instead."
