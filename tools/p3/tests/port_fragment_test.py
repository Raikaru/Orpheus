#!/usr/bin/env python3
"""A port fragment (include/p4pc/<name>_game.inc) is pasted where a row puts its #include. It may not land between a `// FUN_`
marker and the game's function: the fragment's first function would take that retail address. tools/gen_port.py stops the build."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # tools/
import gen_port  # noqa: E402

FRAGMENT = "static int helper(void)\n{\n    return 1;\n}\n"
INCLUDE = '#include "p4pc/x_game.inc"\n'
GOOD = INCLUDE + "// FUN_00100010\nu32 second(void)\n{\n    return 0;\n}\n"
BAD = "// FUN_00100010\n" + INCLUDE + "u32 second(void)\n{\n    return 0;\n}\n"


def paste(unit):
    """The number of fragments pasted, or the build's error."""
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / "include" / "p4pc").mkdir(parents=True)
        (root / "include" / "p4pc" / "x_game.inc").write_text(FRAGMENT, encoding="utf-8", newline="\n")
        (root / "mirror" / "src").mkdir(parents=True)
        (root / "mirror" / "src" / "x.c").write_text(unit, encoding="utf-8", newline="\n")
        gen_port.ROOT = root
        try:
            return gen_port.paste_port_fragments(root / "mirror")
        except SystemExit as e:
            return str(e.code)


failed = 0
got = paste(GOOD)
if got != 1:
    print("port_fragment_test: above the marker: refused: %s" % got)
    failed += 1
got = paste(BAD)
if not (isinstance(got, str) and "x.c" in got and "marker" in got):
    print("port_fragment_test: under the marker: not stopped: %r" % got)
    failed += 1
print("port_fragment_test: %s" % ("FAILED" if failed else "ok"))
sys.exit(1 if failed else 0)
