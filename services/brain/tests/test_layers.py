import ast
from pathlib import Path

import evie

PKG = Path(evie.__file__).parent
# layer -> the evie layers it may import (decision 32): core -> src -> services, utils from anywhere
ALLOWED = {
    "core": {"core", "src", "services", "utils"},
    "src": {"src", "services", "utils"},
    "services": {"services", "utils"},
    "utils": {"utils"},
}


def _evie_imports(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.module


def test_layers():
    """No file imports a layer above its own: services never use src or core, src never uses core."""
    wrong = []
    for path in PKG.rglob("*.py"):
        layer = path.relative_to(PKG).parts[0]
        if layer not in ALLOWED:  # top-level entry points (mcp_server, claude_hook) may use any layer
            continue
        for name in _evie_imports(ast.parse(path.read_text(encoding="utf-8"))):
            parts = name.split(".")
            if parts[0] == "evie" and len(parts) > 1 and parts[1] not in ALLOWED[layer]:
                wrong.append(f"{path.relative_to(PKG)} imports {name}")
    assert not wrong, "\n".join(wrong)
