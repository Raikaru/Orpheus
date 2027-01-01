#!/usr/bin/env python3
"""wine_line.py : the three lines that Wine itself sometimes adds to a Windows program's error output, and the only ones the packed tool's test drops.

    wine: Unhandled page fault on write access to 00007F0206A4FE80 at address 00006FFFFB80327B (thread 00c8), starting debugger...
    wine: Unhandled page fault on read access to 0000000000000008 at address 00006FFFFB7635E4 (thread 00c4), starting debugger...
    wine client error:128: sendmsg: Bad file descriptor

They are Wine's (wine-10.0 of the build image), not ours: python.org's own python.exe (CPython 3.12.10, the embeddable package, without our starter)
on the same sources, started the same way (run_tests.py, its output through pipes), printed all three, at the same places in Wine (the address ends
in 327B or 35E4; Wine loads that library at another base from run to run, in steps of 64 KB). 12/31, the 161 golden cases again and again:

                                      python.exe alone, 33 rounds    orpheus-mods.exe, 6 rounds
    cases with such a line                        18                             3
    write fault at ...327B                        14                             1
    read fault at ...35E4                          1                             1
    wine client error                              3                             1

"wine client error:" names a thread and then "write:" or "sendmsg: Bad file descriptor"; it can also break off after the thread, without the end of
the line (python.exe: twice broken off, once "sendmsg:"; orpheus-mods.exe: "write:").

They are dropped only when the test runs a tool under Wine (run_tests.py --wine) and only when everything else, the exit code included, is as
expected; each time is printed and counted. Every other line of Wine stays a failure.

    python wine_line.py          its own checks
    python wine_line.py --drop   standard input without those lines; exit 0 = one was dropped, 1 = none"""
import re
import sys

AT = r"at address 00006FFF[0-9A-F]{4}%s \(thread [0-9a-f]{4}\), starting debugger\.\.\.\r?\n"
LINE = re.compile(r"^wine(?:: Unhandled page fault on write access to [0-9A-F]{16} " + AT % "327B" +
                  r"|: Unhandled page fault on read access to 0000000000000008 " + AT % "35E4" +
                  # broken off: right before the "exit N" of run_tests.py, or at the very end
                  r"| client error:[0-9a-f]+: (?:(?:write|sendmsg): Bad file descriptor\r?\n|(?=exit \d+$)|\r?\n?\Z))", re.M)


def drop(text):
    """The text without those lines, and how many there were. A "STDERR:" of run_tests.py that had nothing else goes with them."""
    text, n = LINE.subn("", text)
    if n:
        text = re.sub(r"(?m)^STDERR:\n(?=exit \d+$)", "", text)
    return text, n


def selftest():
    a = "wine: Unhandled page fault on write access to 00007F0206A4FE80 at address 00006FFFFB80327B (thread 00c8), starting debugger...\n"
    b = "wine: Unhandled page fault on write access to 000072F974E6FE80 at address 00006FFFFB76327B (thread 00cc), starting debugger...\n"
    r = "wine: Unhandled page fault on read access to 0000000000000008 at address 00006FFFFB7635E4 (thread 00b4), starting debugger...\n"
    c = "wine client error:128: sendmsg: Bad file descriptor\n"
    d = "wine client error:40: write: Bad file descriptor\n"
    cut = "wine client error:40: "
    ours = "$ orpheus-mods check m\nResult: CHECKED\n"
    bad = []

    def is_(what, got, want):
        if got != want:
            bad.append("%s: %r, wanted %r" % (what, got, want))
    for line in (a, b, r, c, d, cut, a.replace("\n", "\r\n"), r.replace("\n", "\r\n"), c.replace("\n", "\r\n")):
        is_("the line alone", drop(ours + "STDERR:\n" + line + "exit 3\n"), (ours + "exit 3\n", 1))
        is_("our own error text stays", drop(ours + "STDERR:\nno such mod\n" + line + "exit 1\n"), (ours + "STDERR:\nno such mod\nexit 1\n", 1))
    is_("two of them", drop(a + r), ("", 2))
    for end in ("", "\n"):
        is_("broken off at the very end", drop(ours + cut + end), (ours, 1))
    for other in (a.replace("327B", "35E4"), r.replace("35E4", "327B"), r.replace("0000000000000008", "0000000000000010"), a.replace("write", "execute"), a.replace("00006FFF", "00000001"),
                  c.replace("sendmsg", "recvmsg"), c.replace("Bad file descriptor", "Broken pipe"), "wine client error:128\n", cut + "no such mod\n", cut + "\n", "wine: could not load kernel32.dll\n",
                  "  " + a, "  " + c, a.replace("...\n", "... and more\n"), a.replace("wine: Unhandled", "wine: Unhandled exception, unhandled")):
        text = ours + "STDERR:\n" + other + "exit 3\n"
        is_("another line stays", drop(text), (text, 0))
    is_("nothing to drop, nothing changed", drop(ours + "STDERR:\nexit 3\n"), (ours + "STDERR:\nexit 3\n", 0))
    for x in bad:
        print("FAIL wine line: " + x)
    print("wine line: %s" % ("FAILED" if bad else "ok (only the three lines of Wine are dropped)"))
    return 1 if bad else 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--drop"]:
        out, count = drop(sys.stdin.buffer.read().decode("utf-8", "surrogateescape"))
        sys.stdout.buffer.write(out.encode("utf-8", "surrogateescape"))
        sys.exit(0 if count else 1)
    sys.exit(selftest())
