"""Every third-party module the app imports must be in requirements.txt (production installs only that file)."""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# import name -> distribution name, where they differ
ALIASES = {"sklearn": "scikit-learn"}


def test_runtime_imports_are_in_requirements():
    reqs = set()
    for line in (ROOT / "requirements.txt").read_text().splitlines():
        line = line.split("#")[0].strip()
        if line and not line.startswith("-"):
            reqs.add(line.split("[")[0].split(">")[0].split("=")[0].split("<")[0].strip().lower())
    missing = set()
    for path in (ROOT / "app").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            for n in names:
                top = n.split(".")[0]
                if top == "app" or top in sys.stdlib_module_names or top == "__future__":
                    continue
                if ALIASES.get(top, top).lower().replace("_", "-") not in reqs:
                    missing.add(f"{top} ({path.relative_to(ROOT)})")
    assert not missing, f"Imported but not in requirements.txt: {sorted(missing)}"
