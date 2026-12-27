"""The shared engine (the `engine` submodule) as the generators see it: the port's source trees, read with the engine's address symbols expanded.

The generators read port sources as text (prototypes, float results, seams). Engine files name retail functions as EN_<symbol>
(engine/games/p3fes/ps2e/game_addrs.h); `read` replaces the symbols with Persona 3's func_<address> names, as the preprocessor will."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = "p3fes"
_TABLES = {}


def _table(root):
    root = Path(root).resolve()
    if root not in _TABLES:
        header = root / "engine" / "games" / GAME / "ps2e" / "game_addrs.h"
        table = None
        if header.is_file():      # a synthetic tree (a tool's selftest) has no engine
            spec = importlib.util.spec_from_file_location("ps2e_addrs", root / "engine" / "tools" / "addrs.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            table = (module, module.load(header))
        _TABLES[root] = table
    return _TABLES[root]


def include_roots(root=ROOT):
    """The directories a `p4pc/...` include resolves against."""
    root = Path(root)
    return [root / "include", root / "engine" / "include", root / "engine" / "games" / GAME]


def source_roots(root=ROOT):
    return [Path(root) / "src", Path(root) / "engine" / "src"]


def files(roots, *patterns):
    return sorted(p for r in roots if r.is_dir() for pattern in patterns for p in r.rglob(pattern))


def read(path, root=ROOT, errors="surrogateescape"):
    text = Path(path).read_text(encoding="utf-8", errors=errors)
    table = _table(root)
    if table and "EN_" in text and (Path(root).resolve() / "engine") in Path(path).resolve().parents:
        text = table[0].expand(text, table[1])
    return text
