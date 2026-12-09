#!/usr/bin/env python3
"""Per-category CPU breakdown of a P4PC_PROFILE run, by symbol AND inlined helper (an earlier batch; docs/p3/OVERHEAD.md).

    profcat.py RUN.out --bin p3pc-lx [--hz 997] [--window BENCH|a,b] [--json F] [--top N] [--cats cats.json] [--frames N]

RUN.out is the run's stdout+stderr with `MOD`, `PROF-AT`, `PROF pc ra1..` and `PROF-END flip N samples M` lines (P4PC_PROFILE=<hz> P4PC_PROFILE_EVERY=<flips>
[P4PC_PROFILE_TIMESTAMPS=1]); --bin is the exact executable (ELF or PE with DWARF line tables, -g1). Every distinct pc is resolved with `llvm-symbolizer --inlines`
so the INNERMOST inlined frame is known: a pc inside an inlined p4_g2h, p4pc_ee_add_inl, a vu0 helper or a P4_ macro's function counts for that helper's category and
not for the game function it was inlined into (the point of the tool: "address translation" and "EE float" are inlined into game code). Where no helper frame is
found, the outermost function's source file (and name) decides: the decomp's own directories, the RenderWare library, the port's renderer, kernel, heap, sound ...
Linux samples are CPU time of the game thread (SIGPROF); Windows samples are wall time of the game thread (waits show up as their own pcs).
--window BENCH|a,b : only the reports whose `PROF-END flip N` lies in the window of the route's BENCH_START / BENCH_END (flip numbers from --out2 or the same file).
Prints the category table (samples, share, ms per frame when --frames/--window gives the frame count) and the top symbols of each category.
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys

SYMBOLIZER = os.environ.get("LLVM_SYMBOLIZER", "llvm-symbolizer")

# Helper rules are tried on EVERY frame of the inline chain, innermost first (a pc inside an inlined helper counts for the helper, not for the game function around it).
# (category, regex on the function name, regex on the file path)
HELPER_RULES = [
    ("address translation", r"^(p4_g2h|p4_h2g|p4_g2h_off|p4_g2h_slow|p4_h2g_slow|p4_fn_g2h|p4_fn_h2g|p4_fn_g2h_sig|p4_fn_for_site|p4_fn_adapt|p4_fn_known)$", r""),
    ("EE float wrappers (add/sub/div/sqrt)", r"^(p4pc_ee_|bits_of$|float_of$|add_checked$)", r"/(ee_float\.c|eefloat\.h)$"),
    ("VU0 emulation", r"^(p4_vu0|p4_vu|vu0_|p3a_|rwcVu)", r"(/vu0\.c|/vu0\.h|p3_vu_asm\.h|asm_vu|/rwc_vu0\.c)$"),
]
# Outermost function's file (and name) decide the rest; first match wins.
FILE_RULES = [
    ("skinning / transforms (CPU)", r"(?i)(skin|p4_anim_|slerp|rtanim|RtAnim|hanim|HAnim|bone|matrix_concat|MatrixMultiply|MatrixInvert|rtquat|RtQuat|quat)", r""),
    ("skinning / transforms (CPU)", r"", r"(rw_rtanim|rtanim_half|rwc_matrix|rwc_anim|rwc_quat|rt_anim|rtquat|rtanim)"),
    ("rendering (p4gl)", r"", r"/src/render/"),
    ("sound / CRI / movies", r"", r"(/src/cri/|/src/movie/|/platform/sound/|/gen/decomp/src/cri/|/decomp/src/cri/|h_snd|h_sfdply|h_sndcom)"),
    ("heap / mem*", r"(?i)(^malloc|^calloc|^free$|^realloc|^heap_|^memset|^memcpy|^memmove|sceAllocate|H_Malloc|hmalloc)", r"(ee_heap|kernel_heap|rx_heap|ee_bytes|ps2_libc|libc_core|h_malloc|crt\.c$)"),
    ("kernel / threads / IOP / disc", r"^(kt_|p4pc_(vsync|wait|set_alarm|vblank)|sce)", r"(kernel_thread|ps2_kernel|kernel_init|ps2_dma|p3_iop|/platform/files/|/platform/os/|/gen/decomp/src/sce/|libcdvd|h_cdvd|/platform/pad/|input_script)"),
    ("RW library (RenderWare)", r"", r"(/gen/p4rw/|/izrwc/|/izroot/|/rwclean/|/gen/decomp/src/rw/|/decomp/src/rw/|rw_[a-z0-9_]+\.c$|p4rw)"),
    ("game graphics code (decomp: effects, models, camera)", r"", r"(/decomp/src/Graphics/|/Graphics/Effect/|/Graphics/Model/|/Graphics/primitive|k_clump|mdl[A-Z])"),
    ("game logic (decomp)", r"", r"(/gen/decomp/src/|/decomp/src/|^/orpheus/[^/]+/src/[A-Za-z0-9_]+\.c$|/mirror/)"),
]
MODULE_RULES = [
    ("GL driver / system libraries", r"(?i)(libGL|libEGL|libgallium|radeonsi|dri|mesa|nvoglv|opengl32|nvgl|igxelpicd|atio|amdvlk|libvulkan|libdrm|llvmpipe|libLLVM|libGLX|libGLdispatch|nvidia|d3d|libSDL|SDL3|libc\.|libm\.|ld-linux|libpthread|ucrtbase|msvcrt|kernel32|ntdll|kernelbase|libgcc|libstdc|vdso|win32u|user32|gdi32|avcodec|avutil|swscale|libav)"),
]


def lib_category(dso):
    """A pc outside the executable: the library it is in (perf script's dso), or the JIT code of the GL driver (llvmpipe) when there is none."""
    d = (dso or "").lower()
    if "libc" in d or "libm" in d or "ld-linux" in d or "libpthread" in d:
        return "libc / libm (memcpy, memset, math)"
    if "libsdl" in d or "sdl3" in d:
        return "SDL"
    if "libavcodec" in d or "libavutil" in d or "libswscale" in d:
        return "FFmpeg"
    if d == "":
        return "GL driver + libraries (dso not recorded)"
    if d in ("[unknown]", "unknown", "//anon", "[heap]", "[stack]"):
        return "GL driver (JIT code, anonymous)"
    return "GL driver / system libraries"


def sym_rows(binary, pcs, rel_base=None):
    """pc -> [(function, file:line), ...] innermost first."""
    out = {}
    if not pcs:
        return out
    pcs = sorted(pcs)
    args = [SYMBOLIZER, "--inlining", "--demangle", "--functions=short", "--obj=" + binary, "--print-source-context-lines=0"]
    if rel_base is not None:
        args.append("--relative-address")
    inp = "\n".join(hex(pc - (rel_base or 0)) for pc in pcs) + "\n"
    r = subprocess.run(args, input=inp, capture_output=True, text=True, errors="replace")
    blocks = r.stdout.replace("\r", "").split("\n\n")
    if blocks and blocks[-1].strip() == "":
        blocks = blocks[:-1]
    # llvm-symbolizer separates the answer for each address with an empty line
    for pc, blk in zip(pcs, blocks):
        lines = [l for l in blk.split("\n") if l != ""]
        frames = []
        for i in range(0, len(lines) - 1, 2):
            frames.append((lines[i], lines[i + 1]))
        out[pc] = frames
    return out


def categorize(frames, module):
    if module is not None:
        for cat, pat in MODULE_RULES:
            if re.search(pat, module):
                return cat
        return "GL driver / system libraries"
    if not frames or frames[0][0] in ("??", ""):
        return "GL driver / system libraries"
    for fn, loc in frames:
        path = (loc.rsplit(":", 2)[0] if loc.count(":") >= 2 else loc).replace("\\", "/")
        for cat, fpat, ppat in HELPER_RULES:
            if (fpat and re.search(fpat, fn)) or (ppat and re.search(ppat, path)):
                return cat
    fn, loc = frames[-1]
    path = (loc.rsplit(":", 2)[0] if loc.count(":") >= 2 else loc).replace("\\", "/")
    for cat, fpat, ppat in FILE_RULES:
        if (fpat and re.search(fpat, fn)) or (ppat and re.search(ppat, path)):
            return cat
    return "other port code"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out")
    ap.add_argument("--bin", required=True)
    ap.add_argument("--hz", type=float, default=0, help="sample rate (the `profiler on at N Hz` line of the run if omitted)")
    ap.add_argument("--window")
    ap.add_argument("--frames", type=int, default=0)
    ap.add_argument("--json")
    ap.add_argument("--top", type=int, default=8)
    ap.add_argument("--image-base", help="PE: preferred ImageBase (hex) when the run was relocated")
    a = ap.parse_args()

    txt = open(a.out, errors="replace").read().replace("\r", "").split("\n")
    mods = []
    win = None
    hz = a.hz
    bench = {}
    for l in txt:
        if l.startswith("MOD "):
            _, b, s, n = l.split(" ", 3)
            mods.append((int(b, 16), int(s, 16), n))
        m = re.search(r"profiler on at (\d+) Hz", l)
        if m and not hz:
            hz = float(m.group(1))
        m = re.search(r"flip=(\d+) (BENCH_START|BENCH_END)", l)
        if m:
            bench[m.group(2)] = int(m.group(1))
    if a.window == "BENCH" and len(bench) == 2:
        win = (bench["BENCH_START"], bench["BENCH_END"])
    elif a.window and "," in a.window:
        win = tuple(int(x) for x in a.window.split(","))
    # the exe module: the one whose name looks like p3pc
    exe = [m for m in set(mods) if re.search(r"p3pc|p4pc", os.path.basename(m[2].replace("\\", "/")).lower())]
    exe = sorted(exe)[0] if exe else None
    # samples per report
    samples = []
    cur = []
    for l in txt:
        if l.startswith("PROF-END flip "):
            f = int(l.split()[2])
            if win is None or (win[0] < f <= win[1]):
                samples.extend(cur)
            cur = []
        elif l.startswith("PROF-HITCH") or l.startswith("PROF-REPORT"):
            pass
        elif l.startswith("PROF ") and not l.startswith("PROF-"):
            p = l.split()
            try:
                cur.append(int(p[1], 16))
            except (ValueError, IndexError):
                pass
    if not samples:
        print("no samples (window", win, ")", file=sys.stderr)
        return 1
    # module of each pc
    def module_of(pc):
        for b, s, n in mods:
            if b <= pc < b + s:
                return (b, n)
        return None

    exe_pcs = set()
    for pc in samples:
        m = module_of(pc)
        if exe is None or (m and m[0] == exe[0]):
            exe_pcs.add(pc)
    is_pe = a.bin.lower().endswith(".exe")
    rel = None
    if exe is not None and (is_pe or True):
        # PIE / relocated: addresses relative to the module's runtime base
        if is_pe or os.environ.get("PROF_RELATIVE") == "1":
            rel = exe[0]
    sym = sym_rows(a.bin, exe_pcs, rel)
    cats = collections.Counter()
    bysym = collections.defaultdict(collections.Counter)
    for pc in samples:
        m = module_of(pc)
        if m and (exe is None or m[0] != exe[0]):
            cat = categorize(None, os.path.basename(m[1].replace("\\", "/")))
            name = os.path.basename(m[1].replace("\\", "/"))
        else:
            fr = sym.get(pc, [])
            cat = categorize(fr, None)
            name = (fr[0][0] + " <- " + fr[-1][0]) if len(fr) > 1 and fr[0][0] != fr[-1][0] else (fr[-1][0] if fr else hex(pc))
        cats[cat] += 1
        bysym[cat][name] += 1
    n = sum(cats.values())
    frames = a.frames or ((win[1] - win[0]) if win else 0)
    ms_per_sample = 1000.0 / hz if hz else 0.0
    print(f"{a.out}: {n} samples at {hz:g} Hz, window {win}, frames {frames}")
    rows = []
    for cat, c in cats.most_common():
        row = {"category": cat, "samples": c, "share": c / n}
        if frames and hz:
            row["ms_per_frame"] = c * ms_per_sample / frames
        rows.append(row)
        print(f"  {cat:28s} {c:8d} {100.0*c/n:6.1f}%" + (f"  {row['ms_per_frame']:7.3f} ms/frame" if "ms_per_frame" in row else ""))
        for name, k in bysym[cat].most_common(a.top):
            print(f"        {100.0*k/n:5.1f}%  {name}")
    if a.json:
        json.dump({"samples": n, "hz": hz, "window": win, "frames": frames, "categories": rows,
                   "symbols": {c: bysym[c].most_common(40) for c in bysym}}, open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
