#!/usr/bin/env python3
"""Prove that a p3pc.exe run shows nothing and takes no focus (Windows): start it the way tools/p3/win/run.sh does (P4PC_HIDDEN_WINDOW=1, the dummy audio driver), poll every
top-level window of the process (EnumWindows) and the foreground window for a while, and fail when a window of the process is ever visible (IsWindowVisible), is ever the foreground
window, or when the foreground window changes during the run (a focus steal).

    python tools/p3/win/check_hidden.py [--exe p3pc.exe] [--secs 25] [--save-in card.tar]
    python tools/p3/win/check_hidden.py --secs 40 --launch bash <local>/lrun.sh -t 30 -n hid1       (a run started through lrun.sh: every process of the launched
                                                                                                          command tree is watched; --launch takes the rest of the line)

(The check sees the hidden "Persona 4 PC" window and the SDL helper windows by title and reports IsWindowVisible for each: a window that were shown would be counted. There is no
control run with a visible window: nothing of Orpheus is shown on the desktop of the local machine.)

The disc is P4PC_ISO or the one the game remembers. Exit status 0: nothing visible, no focus change."""
import argparse
import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from softstop import soft_stop   # a close request first: a forced end of a GPU process leaks kernel pool (softstop.py)

user32 = ctypes.windll.user32
EnumWindows = user32.EnumWindows
WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)


def windows_of(pids):
    found = []

    @WNDENUMPROC
    def cb(hwnd, _lp):
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids:
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            found.append((hwnd, bool(user32.IsWindowVisible(hwnd)), buf.value))
        return True
    EnumWindows(cb, 0)
    return found


def process_pairs():
    """[(pid, parent pid)] of every process (a toolhelp snapshot: wmic is not installed on current Windows 11)"""
    TH32CS_SNAPPROCESS = 2

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD),
                    ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

    k32 = ctypes.windll.kernel32
    k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    pairs = []
    if snap in (None, wt.HANDLE(-1).value, -1):
        return pairs
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
    ok = k32.Process32FirstW(wt.HANDLE(snap), ctypes.byref(entry))
    while ok:
        pairs.append((entry.th32ProcessID, entry.th32ParentProcessID))
        ok = k32.Process32NextW(wt.HANDLE(snap), ctypes.byref(entry))
    k32.CloseHandle(wt.HANDLE(snap))
    return pairs


def descendants(pid):
    """the pids of the process and its children, grandchildren, ... (the launcher scripts start the exe below a shell)"""
    out = {pid}
    pairs = process_pairs()
    changed = True
    while changed:
        changed = False
        for child, parent in pairs:
            if parent in out and child not in out:
                out.add(child)
                changed = True
    return out


def watch_launched(a):
    """--launch CMD...: the command (lrun.sh) starts the game itself, hidden and silent by its own rules; this only watches the windows of the whole process tree"""
    fg0 = user32.GetForegroundWindow()
    cmd = list(a.launch)
    git_bash = "C:/Program Files/Git/bin/bash.exe"   # a bare `bash` would be Windows' WSL launcher
    if cmd[0] in ("bash", "bash.exe") and os.path.exists(git_bash):
        cmd[0] = git_bash
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    seen_visible, seen_windows, fg_changes, fg_is_ours, polls, game_polls = 0, set(), 0, 0, 0, 0
    last_fg, pids = fg0, {p.pid}
    t0 = time.time()
    while time.time() - t0 < a.secs and p.poll() is None:
        if polls % 10 == 0:
            pids = descendants(p.pid)
        polls += 1
        ws = windows_of(pids)
        if ws:
            game_polls += 1
        for hwnd, vis, title in ws:
            seen_windows.add((hwnd, title))
            if vis:
                seen_visible += 1
        fg = user32.GetForegroundWindow()
        if fg != last_fg:
            fg_changes += 1
            last_fg = fg
        if fg and any(h == fg for h, _t in seen_windows):
            fg_is_ours += 1
        time.sleep(0.05)
    alive = p.poll() is None
    if alive:
        soft_stop(p)
    print(f"check_hidden --launch: {polls} polls in {time.time() - t0:.0f}s ({game_polls} with a window of the tree), launched command {'still running, killed' if alive else 'exited %s' % p.returncode}; "
          f"top-level windows of the tree: {len(seen_windows)} ({', '.join(t or '(untitled)' for _h, t in sorted(seen_windows, key=lambda x: x[1]))}); "
          f"visible polls: {seen_visible}; foreground changes: {fg_changes}; foreground was ours: {fg_is_ours}")
    if not game_polls:
        print("FAIL: no window of the launched tree was ever seen (the game did not start, or started after the check ended): nothing proven")
        return 1
    bad = seen_visible or fg_changes or fg_is_ours
    print("FAIL: a window was shown or focus moved" if bad else "OK: nothing shown, no focus change")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "orpheus-win64-build", "p3pc.exe"))
    ap.add_argument("--secs", type=float, default=25)
    ap.add_argument("--save-in")
    ap.add_argument("--launch", nargs=argparse.REMAINDER, help="start this command instead of --exe and watch every window of its process tree (lrun.sh and the game below it)")
    a = ap.parse_args()
    exe = os.path.abspath(a.exe)
    if a.launch:
        return watch_launched(a)
    run = tempfile.mkdtemp(prefix="p3hidden-")
    os.makedirs(os.path.join(run, "save"))
    env = dict(os.environ, P4PC_SAVE_DIR=os.path.join(run, "save"), P4PC_LOG_FILE=os.path.join(run, "p4pc.log"), P4PC_DIAG="1", P4PC_TRAP_CONTINUE="1",
               P4PC_MC_NO_CARD="1", P4PC_TURBO="1")
    if a.save_in:
        subprocess.run(["tar", "--force-local", "-x", "-C", os.path.join(run, "save"), "-f", a.save_in], check=True)
        env.pop("P4PC_MC_NO_CARD")
    env.update(P4PC_HIDDEN_WINDOW="1", SDL_AUDIODRIVER="dummy", SDL_AUDIO_DRIVER="dummy")
    env.setdefault("P4PC_GLFINISH", "1")   # no GPU backlog: see softstop.py
    fg0 = user32.GetForegroundWindow()
    out = open(os.path.join(run, "run.out"), "wb")
    p = subprocess.Popen([exe], cwd=run, env=env, stdout=out, stderr=subprocess.STDOUT)
    seen_visible, seen_windows, fg_changes, fg_is_ours = 0, set(), 0, 0
    last_fg = fg0
    t0 = time.time()
    polls = 0
    while time.time() - t0 < a.secs and p.poll() is None:
        pids = descendants(p.pid) if polls % 10 == 0 else pids
        polls += 1
        for hwnd, vis, title in windows_of(pids):
            seen_windows.add((hwnd, title))
            if vis:
                seen_visible += 1
        fg = user32.GetForegroundWindow()
        if fg != last_fg:
            fg_changes += 1
            last_fg = fg
        if fg and any(h == fg for h, _t in seen_windows):
            fg_is_ours += 1
        time.sleep(0.05)
    alive = p.poll() is None
    if alive:
        soft_stop(p)
    out.close()
    print(f"check_hidden: {polls} polls in {time.time() - t0:.0f}s, process {'ran to the end of the check' if alive else 'exited early (code %s)' % p.returncode}; "
          f"top-level windows of the process: {len(seen_windows)} ({', '.join(t or '(untitled)' for _h, t in sorted(seen_windows, key=lambda x: x[1]))}); "
          f"visible polls: {seen_visible}; foreground changes: {fg_changes}; foreground was ours: {fg_is_ours}")
    bad = seen_visible or fg_changes or fg_is_ours
    print("FAIL: a window was shown or focus moved" if bad else "OK: nothing shown, no focus change")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
