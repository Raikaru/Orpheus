#!/usr/bin/env python3
"""poolcount.py: read-only counter of the kernel pool entries behind the Windows GPU kernel leak (Windows only, no admin needed).

dxgkrnl.sys keeps one non-paged pool entry (tag DxPd, a 4512-byte allocation = 2 pages, ~8 KB) for every GPU submission that has not retired; when a process dies with its GL
context alive and submissions pending, the entries are never freed until the next reboot. dxgmms2.sys keeps one packet (tag Via5) per pending submission of a LIVE process. So

    live DxPd - live Via5  =  entries nothing explains  =  the leaked floor  (x 8 KB = the kernel memory it costs)

(src/render/p4gl_fence.h, docs/p3/LOCAL-RUN.md "The Windows GPU kernel leak"; the analysis is Izanagi's PoolLeak-FINAL.md, its pool_guard.py does the same sum).

    poolcount.py                      one line: DxPd and Via5 live entries, the leaked floor, non-paged pool
    poolcount.py --floor [--n 12]     the sample with the lowest leaked floor (DxPd - Via5) of n taken 0.25 s apart: a running GPU process holds the same number of DxPd
                                      and Via5 entries (even 300,000 of them), so the floor does not move for it; the noise is about +-500 entries
    poolcount.py --watch SECS [--interval 0.25] [--csv FILE]   samples for SECS seconds; prints the first, the peak (the backlog a running process holds) and the last
    poolcount.py --json               the same as one JSON object
    poolcount.py --foreign-watch SECS [--interval 5] [--exclude GLOB] --out FILE   every INTERVAL s: the processes (other than GLOB, default p3pc*) that have the NVIDIA OpenGL/Vulkan driver
                                      loaded (nvoglv64.dll), one line `epoch name=count ...` per sample: who else could be loading the GPU while a run goes
    poolcount.py --summary BEFORE.json AFTER.json CSV TAG RC [FOREIGN_FILE [GAME_OUT]]   the result line of tools/p3/local/poolrun.sh

Via5 and DxPd are SYSTEM-wide kernel counters: every GPU process of the PC adds to them (another lane's K=4 test peaked at 560,841 Via5 / 10.2 GB of non-paged pool while a 60 fps Orpheus
run was watching). Attribute a backlog to a process with that process's own numbers: the game's `p4gl: GPU frames in flight bounded to N ...` line says at how many frames the GPU still held
the frame N back (0 = the process never queued more than N frames); the foreign-watch names the other candidates.
"""
import ctypes
import ctypes.wintypes as wt
import fnmatch
import json
import re
import struct
import subprocess
import sys
import time

ntdll = ctypes.WinDLL("ntdll")
ntdll.NtQuerySystemInformation.argtypes = [wt.ULONG, ctypes.c_void_p, wt.ULONG, ctypes.POINTER(wt.ULONG)]
SystemPoolTagInformation = 22


def tags():
    """{tag: (non-paged bytes, live allocations)} of the tags that hold non-paged pool"""
    size = 1 << 20
    while True:
        buf = ctypes.create_string_buffer(size)
        ret = wt.ULONG()
        status = ntdll.NtQuerySystemInformation(SystemPoolTagInformation, buf, size, ctypes.byref(ret)) & 0xFFFFFFFF
        if status == 0:
            break
        if status in (0xC0000004, 0x80000005):
            size = max(ret.value, size) + (1 << 20)
            continue
        raise OSError(hex(status))
    count = struct.unpack_from("<I", buf, 0)[0]
    raw = buf.raw
    out = {}
    for i in range(count):
        o = 8 + i * 40
        allocs, frees = struct.unpack_from("<II", raw, o + 24)
        used = struct.unpack_from("<Q", raw, o + 32)[0]
        if used:
            out[raw[o:o + 4].decode("latin1")] = (used, allocs - frees)
    return out


class PERF(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD)] + [(n, ctypes.c_size_t) for n in (
        "CommitTotal", "CommitLimit", "CommitPeak", "PhysicalTotal", "PhysicalAvailable", "SystemCache", "KernelTotal", "KernelPaged", "KernelNonpaged", "PageSize")] + [
        (n, wt.DWORD) for n in ("HandleCount", "ProcessCount", "ThreadCount")]


def nonpaged_bytes():
    p = PERF()
    p.cb = ctypes.sizeof(p)
    ctypes.WinDLL("kernel32").K32GetPerformanceInfo(ctypes.byref(p), p.cb)
    return p.KernelNonpaged * p.PageSize


def sample():
    t = tags()
    dxpd, via5 = t.get("DxPd", (0, 0))[1], t.get("Via5", (0, 0))[1]
    return {"t": time.time(), "dxpd": dxpd, "via5": via5, "floor": max(0, dxpd - via5), "nonpaged_bytes": nonpaged_bytes()}


def line(s):
    return "DxPd live %d, Via5 live %d, leaked floor %d entries (~%.1f MB), non-paged pool %.2f GB" % (s["dxpd"], s["via5"], s["floor"], s["floor"] * 8192 / 2**20, s["nonpaged_bytes"] / 2**30)


def floor(n=12, interval=0.25):
    """the sample with the lowest leaked floor of n"""
    best = None
    for i in range(n):
        s = sample()
        if best is None or s["floor"] < best["floor"]:
            best = s
        if i + 1 < n:
            time.sleep(interval)
    return best


def watch(seconds, interval, csv):
    samples = []
    end = time.time() + seconds
    out = open(csv, "w") if csv else None
    if out:
        out.write("t,dxpd,via5,floor,nonpaged_bytes\n")
    while True:
        s = sample()
        samples.append(s)
        if out:
            out.write("%.2f,%d,%d,%d,%d\n" % (s["t"], s["dxpd"], s["via5"], s["floor"], s["nonpaged_bytes"]))
            out.flush()
        if time.time() >= end:
            break
        time.sleep(interval)
    if out:
        out.close()
    first, last = samples[0], samples[-1]
    low = min(samples, key=lambda s: s["floor"])
    high = max(samples, key=lambda s: s["floor"])
    via5 = sorted(s["via5"] for s in samples)
    print("watch %d samples over %.0f s: leaked floor first %d, min %d, max %d, last %d (%+d over the first); Via5 live median %d, max %d" % (
        len(samples), last["t"] - first["t"], first["floor"], low["floor"], high["floor"], last["floor"], last["floor"] - first["floor"], via5[len(via5) // 2], via5[-1]))
    return 0


def foreign(exclude="p3pc*"):
    """{image name: count} of the processes with the NVIDIA OpenGL/Vulkan driver loaded, not matching `exclude` (the game under test)"""
    out = subprocess.run(["tasklist", "/m", "nvoglv64.dll", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout
    names = {}
    for ln in out.splitlines():
        parts = [x.strip('"') for x in ln.split('","')]
        if len(parts) >= 2 and parts[0] and not fnmatch.fnmatch(parts[0].lower(), exclude.lower()):
            name = parts[0].lower()
            names[name] = names.get(name, 0) + 1
    return names


def foreign_watch(seconds, interval, exclude, path):
    end = time.time() + seconds
    with open(path, "w") as f:
        while True:
            names = foreign(exclude)
            f.write("%.1f %s\n" % (time.time(), " ".join("%s=%d" % kv for kv in sorted(names.items()))))
            f.flush()
            if time.time() >= end:
                break
            time.sleep(interval)
    return 0


def foreign_summary(path):
    """'name xN (max at once), ...' of a foreign-watch file, '' when it has none"""
    most = {}
    try:
        lines = open(path).read().splitlines()
    except OSError:
        return ""
    for ln in lines:
        for kv in ln.split()[1:]:
            name, _, n = kv.rpartition("=")
            most[name] = max(most.get(name, 0), int(n))
    return ", ".join("%s x%d" % kv for kv in sorted(most.items(), key=lambda kv: (-kv[1], kv[0])))


def game_queue(out_file):
    """the game's own view of its GPU queue (p4gl_fence_report's line in the run's output), '' when it has none"""
    try:
        text = open(out_file, errors="replace").read()
    except OSError:
        return ""
    m = re.search(r"p4gl: GPU frames in flight bounded to (\d+): (\d+) frames fenced, the CPU waited ([\d.]+) ms for the GPU in all .*?still held the frame \d+ back at (\d+) of them, the longest wait ([\d.]+) ms", text)
    if not m:
        return "the game's own fence ring did not run (or no report: it ended without exit())"
    return "the game's own queue (its fence ring, depth %s): %s frames fenced, the GPU was still on the older frame at %s of them, longest wait %s ms, CPU waited %s ms in all" % (
        m.group(1), m.group(2), m.group(4), m.group(5), m.group(3))


def summary(before_json, after_json, csv_file, tag, rc, foreign_file=None, game_out=None):
    """poolrun.sh's result line: the floor before and after a run (json of --floor) and the Via5 levels of its samples (the --watch csv)"""
    before, after = json.loads(before_json), json.loads(after_json)
    rows = open(csv_file).read().splitlines()[1:]
    via5 = sorted(int(r.split(",")[2]) for r in rows) or [0]
    leak = after["floor"] - before["floor"]
    print("poolrun %s: lrun exit %s; leaked floor before %d, after %d: LEAKED %+d entries (~%+.1f MB of non-paged pool); Via5 live during the run: median %d, max %d (%d samples)" % (
        tag, rc, before["floor"], after["floor"], leak, leak * 8192 / 2**20, via5[len(via5) // 2], via5[-1], len(rows)))
    if foreign_file:
        names = foreign_summary(foreign_file)
        print("  Via5 is system-wide. Other processes with the NVIDIA GL/Vulkan driver loaded during the run (max at once): %s" % (names or "none"))
    if game_out:
        q = game_queue(game_out)
        if q:
            print("  " + q)
    return 0


def main():
    a = sys.argv[1:]
    if a and a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    def opt(name, default, cast):
        return cast(a[a.index(name) + 1]) if name in a else default
    if a and a[0] == "--summary":
        return summary(*a[1:9])
    if "--foreign-watch" in a:
        return foreign_watch(opt("--foreign-watch", 10.0, float), opt("--interval", 5.0, float), opt("--exclude", "p3pc*", str), opt("--out", "foreign.txt", str))
    if "--watch" in a:
        return watch(opt("--watch", 10.0, float), opt("--interval", 0.25, float), opt("--csv", None, str))
    s = floor(opt("--n", 12, int)) if "--floor" in a else sample()
    print(json.dumps(s) if "--json" in a else line(s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
