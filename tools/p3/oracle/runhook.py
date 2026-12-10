#!/usr/bin/env python3
"""runhook.py OUT [--timeout S] [--card TAR|DIR] [--patches DIR] -- p4hook args...   (retail P3 under p4hook: headless, below-normal, no console window)

Runs Izanagi's p4hook (the PCSX2 core with hooks; software GS, no window, no audio device) on the Persona 3 FES disc. Adds --bios, --out and the ISO. OUT must not exist (p4hook
refuses to overwrite evidence); its siblings OUT.stderr.txt (the run log), OUT.data (private PCSX2 data dir) and OUT.card (the staged card) are made beside it.
--card: a .tar (an Orpheus fixture: ./mc0/BASLUS-21621Save0/...) or a folder; staged into OUT.card with a PCSX2 folder-card superblock (made here: no binary file needed).
--patches DIR: a folder of .pnach files (PCSX2HOOK_PATCHES: the hook turns EnablePatches on); tools/p3/oracle/ws_pnach.py makes the folder of the community widescreen patch (docs/p3/WIDESCREEN.md).

Paths (hook, bios, iso, work dir) come from oracle_cfg.py (ORACLE_HOOK, ORACLE_BIOS, ORACLE_ISO, ORACLE_WORK or oracle.json). The command line is kept in OUT.cmd. Relative paths in the p4hook arguments (--state, --walk, --walk-save, --call-trace ...) are relative to the current directory.
Importable: runhook.run(out, hook_args, card=None, timeout=1800) -> (returncode or 'timeout', wall seconds).

Stopping: at the timeout the process is killed (TerminateProcess) with no close request first, on purpose. p4hook has no window to close and, unlike the game, no GPU context:
it renders with the null renderer or, with --software-gs, the software rasteriser (a patch of Izanagi's PCSX2 hook, not part of this repository: `software_gs`
non-zero = software, zero = null renderer), so a kill leaves no queued GPU submissions and cannot cause the Windows dxgkrnl DxPd kernel-pool leak (docs/p3/LOCAL-RUN.md).
Anything that starts a GPU process (the game, Izanagi's p4pc64w) must use tools/p3/win/softstop.py or lrun.sh's soft stop instead.
"""
import subprocess, sys, os, time, shutil, tarfile, struct

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oracle_cfg


def superblock():
    """The 8 KiB superblock of an empty 8 MB PS2 card ("Sony PS2 Memory Card Format 1.2.0.0", 512-byte pages, 2 pages per cluster, 8192 clusters, allocatable area
    from cluster 41, root directory at allocatable cluster 0): what a PCSX2 folder card needs as _pcsx2_superblock. Byte-identical to Izanagi's ps2save.build_card([])[:8192]."""
    b = bytearray(8192)
    b[0:35] = b"Sony PS2 Memory Card Format 1.2.0.0"
    struct.pack_into("<HHHHIIIIII", b, 0x28, 512, 2, 16, 0, 8192, 41, 8151, 0, 1023, 1022)
    struct.pack_into("<I", b, 0x50, 8)           # ifc_list[0]: the indirect FAT cluster
    struct.pack_into("<I", b, 0xd0, 0xFFFFFFFF)  # bad_block_list[0]: none
    b[0x150], b[0x151] = 2, 0x2b                 # card type (PS2), flags
    return bytes(b)


def stage_card(src, dst):
    os.makedirs(dst)
    if src.endswith(".tar"):
        with tarfile.open(src) as t:
            for m in t.getmembers():
                if m.isfile() and m.name.startswith("./mc0/"):
                    rel = m.name[len("./mc0/"):]
                    p = os.path.join(dst, rel)
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    with open(p, "wb") as f:
                        f.write(t.extractfile(m).read())
    else:
        shutil.copytree(src, dst, dirs_exist_ok=True)
    with open(os.path.join(dst, "_pcsx2_superblock"), "wb") as f:
        f.write(superblock())


def run(out, hook_args, card=None, timeout=1800, patches=None):
    hook, bios, iso = oracle_cfg.get("hook"), oracle_cfg.get("bios"), oracle_cfg.get("iso")
    out = os.path.abspath(out)
    if os.path.exists(out):
        raise FileExistsError(out)
    for extra in (out + ".card", out + ".data"):
        if os.path.exists(extra):
            shutil.rmtree(extra)
    cmd = [hook, "--bios", bios, "--out", out]
    if card:
        cdir = out + ".card"
        stage_card(card, cdir)
        cmd += ["--memcard", cdir]
    cmd += list(hook_args) + [iso]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out + ".cmd", "w") as f:
        f.write(" ".join('"%s"' % c if " " in c else c for c in cmd) + "\n")
    flags = 0x00004000 | 0x08000000  # BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW
    env = dict(os.environ, PCSX2HOOK_DATA_DIR=out + ".data", SDL_AUDIODRIVER="dummy")
    if patches:
        env["PCSX2HOOK_PATCHES"] = os.path.abspath(patches)
    t0 = time.time()
    with open(out + ".stderr.txt", "wb") as f:
        p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, creationflags=flags, cwd=os.getcwd(), env=env)
        try:
            rc = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            rc = "timeout"
    return rc, time.time() - t0


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    out = a.pop(0)
    timeout, card, patches = 1800, None, None
    while a and a[0] != "--":
        k = a.pop(0)
        if k == "--timeout":
            timeout = float(a.pop(0))
        elif k == "--card":
            card = a.pop(0)
        elif k == "--patches":
            patches = a.pop(0)
        else:
            print("unknown option", k)
            return 2
    if a and a[0] == "--":
        a.pop(0)
    try:
        rc, wall = run(out, a, card, timeout, patches)
    except FileExistsError as e:
        print("exists:", e)
        return 2
    print("rc", rc, "wall %.1f" % wall, "log", os.path.abspath(out) + ".stderr.txt")
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
