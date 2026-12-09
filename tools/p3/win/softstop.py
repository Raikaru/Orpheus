#!/usr/bin/env python3
"""softstop.py: stop a Windows GPU process the way a user does, and force it only if it will not go (Windows only).

A process that dies (TerminateProcess, taskkill /F, Popen.kill, os._exit) with an OpenGL context alive and GPU work still queued leaks about 8 KB of the kernel's non-paged
pool (dxgkrnl pool tag DxPd) per pending submission until the next reboot (docs/p3/bug-classes.md, "dxgkrnl DxPd leak"). A close request instead reaches the game's
window procedure: SDL_EVENT_QUIT, exit(0), and the port's exit handler finishes the GPU work and destroys the context (src/render/p4gl_context.c). This posts WM_CLOSE to every
top-level window of the process and of its children (hidden windows included: the game's window is never shown), waits, and returns False when the process had to be forced.

    python softstop.py PID [--wait 10]          exit status 0: it left by itself, 1: forced, 2: no such process
    python softstop.py --post PID               only post the close request: exit status 0 when it reached at least one window, 1 when there was none (llib.sh waits itself)
As a module:  softstop.soft_stop(popen, wait=10.0) -> True when the process exited by itself; otherwise popen.kill() (and its children via taskkill /F /T) and False.
"""
import ctypes
import ctypes.wintypes as wt
import subprocess
import sys
import time

user32 = ctypes.windll.user32
k32 = ctypes.windll.kernel32
WM_CLOSE = 0x0010
WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.PostMessageW.restype = wt.BOOL


def _pairs():
    """[(pid, parent pid)] of every process (a toolhelp snapshot)"""
    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD),
                    ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD), ("szExeFile", ctypes.c_wchar * 260)]
    k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    out = []
    if snap in (None, wt.HANDLE(-1).value, -1):
        return out
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
    ok = k32.Process32FirstW(wt.HANDLE(snap), ctypes.byref(entry))
    while ok:
        out.append((entry.th32ProcessID, entry.th32ParentProcessID))
        ok = k32.Process32NextW(wt.HANDLE(snap), ctypes.byref(entry))
    k32.CloseHandle(wt.HANDLE(snap))
    return out


def tree(pid):
    """the pid and its descendants"""
    found, pairs, grew = {pid}, _pairs(), True
    while grew:
        grew = False
        for child, parent in pairs:
            if parent in found and child not in found:
                found.add(child)
                grew = True
    return found


# windows the input method and the graphics driver create inside every process: not the program's own, nothing to close
SYSTEM_CLASSES = ("IME", "MSCTFIME UI", "NVOpenGLPbuffer")


def post_close(pids):
    """WM_CLOSE to every top-level window (visible or not) of the given pids that is the program's own; the number of windows asked.
    (`taskkill` without /F reported success and did nothing for the port's hidden game window, 12/8: this posts the message itself.)"""
    asked = []

    @WNDENUMPROC
    def each(hwnd, _lp):
        owner = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value not in pids:
            return True
        name = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, name, 64)
        if name.value not in SYSTEM_CLASSES and user32.PostMessageW(hwnd, WM_CLOSE, 0, 0):
            asked.append(hwnd)
        return True
    user32.EnumWindows(each, 0)
    return len(asked)


def soft_stop(popen, wait=10.0, log=sys.stderr):
    """Ask popen's process tree to close, wait up to `wait` seconds for popen to exit; force it (and its children) when it does not. True: it left by itself."""
    if popen.poll() is not None:
        return True
    windows = post_close(tree(popen.pid))
    if windows == 0:
        print("softstop: pid %d has no window to close: forcing it" % popen.pid, file=log)
    else:
        try:
            popen.wait(timeout=wait)
            return True
        except subprocess.TimeoutExpired:
            print("softstop: pid %d ignored the close request for %g s: forcing it (its queued GPU work may leak kernel pool)" % (popen.pid, wait), file=log)
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(popen.pid)], capture_output=True)
    try:
        popen.wait(timeout=5)
    except subprocess.TimeoutExpired:
        popen.kill()
    return False


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    if args[0] == "--post":
        return 0 if post_close(tree(int(args[1]))) else 1
    pid, wait = int(args[0]), 10.0
    if "--wait" in args:
        wait = float(args[args.index("--wait") + 1])
    if pid not in {p for p, _ in _pairs()}:
        print("softstop: no process %d" % pid)
        return 2
    members = tree(pid)
    n = post_close(members)
    print("softstop: WM_CLOSE posted to %d window(s) of %d process(es)" % (n, len(members)))
    end = time.time() + wait
    while time.time() < end:
        if pid not in {p for p, _ in _pairs()}:
            print("softstop: pid %d left by itself" % pid)
            return 0
        time.sleep(0.2)
    print("softstop: pid %d still running after %g s: forcing it" % (pid, wait))
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
