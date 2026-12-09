#!/usr/bin/env python3
"""Start p3pc.exe the way a player does (a visible window, the game's own input path, no P4PC_* test variable) and drive it from outside with real
keyboard events (SendInput, hardware scancodes), taking screenshots of its window. For the check that a player-mode run (the 3x internal resolution,
vsync, the system audio device) works, which the scripted P4PC_AUTOPRESS runs cannot show: they are non-player runs by definition (p4cfg_player_run).

    keys.py --exe build/p3pc.exe --keys "left@5:0.2,cross@7.3:0.1,..." --shots 110,125 --out DIR [--limit SECS] [--env NAME=VALUE ...]

--keys: <button>@<seconds since the start>:<hold seconds>, the buttons of the keyboard defaults (docs/platform/input.md): up down left right (arrows),
cross circle triangle square (Z X C V), start (Enter), select (Backspace), l1 r1 (Q E). --shots: seconds at which the window is saved as DIR/win_<s>.png.
The window must be able to take the foreground (the script tries); do not touch the keyboard while it runs. Windows only.
"""
import argparse
import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from softstop import soft_stop

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()

# Windows set-1 scancodes; arrows are extended keys.
KEYS = {"up": (0x48, 1), "down": (0x50, 1), "left": (0x4B, 1), "right": (0x4D, 1), "cross": (0x2C, 0), "circle": (0x2D, 0), "triangle": (0x2E, 0),
        "square": (0x2F, 0), "start": (0x1C, 0), "select": (0x0E, 0), "l1": (0x10, 0), "r1": (0x12, 0)}
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_SCANCODE = 1, 2, 8


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]
    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _U)]


def send(button, up):
    scan, ext = KEYS[button]
    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_EXTENDEDKEY if ext else 0) | (KEYEVENTF_KEYUP if up else 0)
    i = INPUT(type=1)
    i.ki = KEYBDINPUT(0, scan, flags, 0, 0)
    user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(INPUT))


def windows_of(pid):
    found = []
    cb = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def each(hwnd, _):
        p = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True
    user32.EnumWindows(cb(each), 0)
    return found


def foreground(hwnd):
    user32.ShowWindow(hwnd, 9)
    user32.keybd_event(0x12, 0, 0, 0)   # the Alt tap that lets SetForegroundWindow through
    user32.SetForegroundWindow(hwnd)
    user32.keybd_event(0x12, 0, 2, 0)


def shot(hwnd, path):
    from PIL import ImageGrab
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    ImageGrab.grab(bbox=(pt.x, pt.y, pt.x + r.right, pt.y + r.bottom), all_screens=True).save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--keys", default="")
    ap.add_argument("--shots", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=float, default=0, help="seconds, then the game is killed (default: the last event + 5)")
    ap.add_argument("--env", action="append", default=[])
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    events = []   # (time, button, down?)
    for item in filter(None, a.keys.split(",")):
        b, rest = item.split("@")
        t, hold = (rest.split(":") + ["0.1"])[:2]
        events.append((float(t), b, True))
        events.append((float(t) + float(hold), b, False))
    for s in filter(None, a.shots.split(",")):
        events.append((float(s), "shot", float(s)))
    events.sort(key=lambda e: e[0])
    limit = a.limit or (events[-1][0] + 5 if events else 30)
    env = dict(os.environ)
    for kv in a.env:
        k, v = kv.split("=", 1)
        env[k] = v
    exe = Path(a.exe).resolve()
    log = open(out / "run.out", "wb")
    proc = subprocess.Popen([str(exe)], cwd=str(out), env=env, stdout=log, stderr=subprocess.STDOUT)
    t0 = time.time()
    hwnd = None
    try:
        for t, what, arg in events:
            while time.time() - t0 < t:
                time.sleep(0.005)
                if proc.poll() is not None:
                    raise SystemExit("p3pc exited with %s at %.1fs" % (proc.returncode, time.time() - t0))
            if hwnd is None or not user32.IsWindow(hwnd):
                w = windows_of(proc.pid)
                hwnd = w[0] if w else None
            if hwnd is None:
                print("%.1fs: no window yet" % t)
                continue
            if what == "shot":
                shot(hwnd, out / ("win_%g.png" % arg))
                print("%.1fs: screenshot" % t)
            else:
                if arg:
                    foreground(hwnd)
                send(what, not arg)
        while time.time() - t0 < limit and proc.poll() is None:
            time.sleep(0.1)
    finally:
        if proc.poll() is None:
            soft_stop(proc)   # a close request first, then forced (a forced GPU process leaks kernel pool: softstop.py)
        log.close()
    print("p3pc ran %.1fs, exit code %s" % (time.time() - t0, proc.returncode))


if __name__ == "__main__":
    sys.exit(main())
