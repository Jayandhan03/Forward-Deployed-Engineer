"""Packaging and virtualenvs: why venvs exist, how imports resolve, and how a pyproject.toml project is laid out.

A venv is just a folder with its own python + site-packages, so each project pins its own dependency versions.
Everything below runs in a temp dir (nothing installed into your system Python).
Run:  python packaging_and_venvs.py   (stdlib only; creates a throwaway venv, takes ~10-20 s)
"""

import importlib.metadata as md
import os
import subprocess
import sys
import sysconfig
import tempfile
import venv
from pathlib import Path

print("1. which Python am I? (inside a venv, sys.prefix != sys.base_prefix)")
print("   executable:", sys.executable)
print("   in a venv:", sys.prefix != sys.base_prefix, "| version:", sys.version.split()[0])

print("\n2. how `import x` is resolved: sys.modules cache -> each entry of sys.path in order (script dir first, then site-packages)")
print("   sys.path[0:3]:", [p[-45:] for p in sys.path[:3]])
print("   site-packages:", sysconfig.get_paths()["purelib"][-45:])
print("   `python -m pip` (not bare `pip`) guarantees you install into the SAME interpreter you run.")

print("\n3. build a real venv and install into it")
with tempfile.TemporaryDirectory() as tmp:
    env = Path(tmp) / ".venv"
    venv.create(env, with_pip=True, clear=True)
    py = env / ("Scripts" if os.name == "nt" else "bin") / ("python.exe" if os.name == "nt" else "python")
    out = subprocess.run([str(py), "-c", "import sys; print(sys.prefix != sys.base_prefix, sys.prefix[-12:])"], capture_output=True, text=True)
    print("   child python inside venv:", out.stdout.strip(), "(activation just puts that bin/ dir first on PATH; you can call the python directly)")

    print("\n4. a minimal installable package (src layout + pyproject.toml)")
    proj = Path(tmp) / "mypkg"
    (proj / "src" / "greeter").mkdir(parents=True)
    (proj / "src" / "greeter" / "__init__.py").write_text('__version__ = "0.1.0"\ndef hello(name):\n    return f"hello {name}"\n')
    (proj / "src" / "greeter" / "cli.py").write_text('from . import hello\ndef main():\n    print(hello("world"))\n')
    (proj / "pyproject.toml").write_text('''[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "greeter"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = []                 # runtime deps, with ranges: "requests>=2.31,<3"

[project.optional-dependencies]
dev = ["pytest", "ruff", "mypy"]

[project.scripts]
greet = "greeter.cli:main"        # creates a `greet` command on install

[tool.setuptools.packages.find]
where = ["src"]
''')
    r = subprocess.run([str(py), "-m", "pip", "install", "-q", "--no-input", "--disable-pip-version-check", "-e", str(proj)], capture_output=True, text=True)
    if r.returncode:
        print("   pip install skipped (offline/setuptools unavailable):", r.stderr.strip().splitlines()[-1][:100])
    else:
        r2 = subprocess.run([str(py), "-c", "import greeter, importlib.metadata as m; print(greeter.hello('FDE'), m.version('greeter'))"], capture_output=True, text=True)
        print("   editable install works:", r2.stdout.strip(), "(-e = code changes take effect without reinstalling)")
        scripts = env / ("Scripts" if os.name == "nt" else "bin")
        print("   console script created:", [p.name for p in scripts.iterdir() if p.stem == "greet"])
    print("   (the throwaway venv is deleted when this block ends)")

print("\n5. inspect installed packages")
for name in ("pip", "setuptools"):
    try:
        print(f"   {name} {md.version(name)}")
    except md.PackageNotFoundError:
        print(f"   {name}: not installed")

print("\n6. reproducibility: three levels")
print("""   requirements.txt        pip freeze > requirements.txt; pip install -r requirements.txt  (pins everything, simple)
   pyproject + lockfile    uv lock / poetry.lock / pip-tools (compile): pin transitive deps + hashes
   container image         the final guarantee: same OS libs + Python + deps on every machine""")
print("   Modern tooling: `uv` (very fast: uv venv, uv pip install, uv run, uv lock) is where the ecosystem is heading; pip/venv always work.")

print("\nRules: one venv per project, never `sudo pip install` | never commit .venv | commit pyproject + lockfile | pin versions in")
print("production, use ranges in libraries | `python -m` forms avoid wrong-interpreter mistakes | on a customer box, check")
print("`which python`, `python -V`, `pip list` first | ModuleNotFoundError usually = wrong interpreter/venv, not a missing install.")
