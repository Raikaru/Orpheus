"""Persona 3 FES mirror pass: file-local retail objects the port places at their retail address (imported by tools/p3_mirror.py)."""
import re
from pathlib import Path

STATIC_DEF_RE = re.compile(
    r"^static[ \t]+(?!inline\b)(?:const[ \t]+)?[A-Za-z_][\w \t\*]*?[ \t\*](\w+)(?:\[[^\]]*\])*(?:[ \t]*__attribute__\(\([^;=]*?\)\))*[ \t]*(?:=.*)?;")


def globalize_placed_statics(mirror, names):
    """A file-local (`static`) retail object the port places at its retail address (config/port_symbols.txt `name 0xADDR data`): drop the `static` of its
    top-level definition so externalize_named_data can make it extern. The translated retail functions (overrides/) reach it by address, the decomp's own
    C by name; one object at one address keeps the two views the same. Returns the number of definitions changed."""
    count = 0
    for path in sorted((Path(mirror) / "src").rglob("*.c")):
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        if not any(n in text for n in names):
            continue
        out = []
        changed = 0
        for line in text.split("\n"):
            m = STATIC_DEF_RE.match(line)
            if m and m.group(1) in names and "(" not in re.sub(r"__attribute__\(\(.*?\)\)", "", line.split("//", 1)[0].split("=", 1)[0]):
                line = line[len("static"):].lstrip(" \t")
                changed += 1
            out.append(line)
        if changed:
            path.write_text("\n".join(out), encoding="utf-8", errors="surrogateescape")
            count += changed
    return count
