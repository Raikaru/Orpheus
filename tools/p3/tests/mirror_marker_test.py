#!/usr/bin/env python3
"""A config/mirror_fixes.txt row may not move a retail address: a `// FUN_` marker names the first thing under it, so a helper
or a declaration a row puts between the marker and the game's function takes that function's address in the function table,
and every call by address goes to the wrong code. tools/gen_port.py stops the build and names the row (marker_moves)."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # tools/
import gen_port  # noqa: E402

UNIT = """#include "x.h"

// FUN_00100000
void first(void)
{
    step();
}

// FUN_00100010
u32 second(void)
{
    return 0;
}
"""


def row(old, new):
    return "src/x.c\t%s\t%s\ta test row\n" % (old.replace("\n", "\\n"), new.replace("\n", "\\n"))


GOOD = {
    "a helper above the marker": row("// FUN_00100010\nu32 second(void)\n", "static int helper(void)\n{\n    return 1;\n}\n// FUN_00100010\nu32 second(void)\n"),
    "a change inside a function": row("    step();\n", "    if (on) {\n        step();\n    }\n"),
    "an include": row('#include "x.h"\n', '#include "x.h"\n#include "y.h"\n'),
}
BAD = {
    "a helper under the marker": row("u32 second(void)\n", "int helper(void)\n{\n    return 1;\n}\nu32 second(void)\n"),
    "a declaration under the marker": row("u32 second(void)\n", "int flag;\nu32 second(void)\n"),
    "a dropped marker": row("// FUN_00100010\n", ""),
}


def apply(rows):
    """The number of rows applied, or the build's error."""
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / "config").mkdir()
        (root / "config" / "mirror_fixes.txt").write_text(rows, encoding="utf-8", newline="\n")
        (root / "mirror" / "src").mkdir(parents=True)
        (root / "mirror" / "src" / "x.c").write_text(UNIT, encoding="utf-8", newline="\n")
        gen_port.ROOT = root
        try:
            return gen_port.apply_mirror_fixes(root / "mirror")
        except SystemExit as e:
            return str(e.code)


failed = 0
for name, rows in GOOD.items():
    got = apply(rows)
    if got != 1:
        print("mirror_marker_test: %s: refused: %s" % (name, got))
        failed += 1
for name, rows in BAD.items():
    # behind a good row: the error must name the second row
    got = apply(GOOD["a change inside a function"] + rows)
    if not (isinstance(got, str) and "config/mirror_fixes.txt:2:" in got and "FUN_00100010" in got):
        print("mirror_marker_test: %s: not stopped: %r" % (name, got))
        failed += 1
print("mirror_marker_test: %s" % ("FAILED" if failed else "ok"))
sys.exit(1 if failed else 0)
