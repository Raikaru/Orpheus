"""swapflood.py MODE SECONDS [DRAWS] [SIZE]: one hidden WGL window, a frame loop of Orpheus's shape (DRAWS full-window quads, SwapBuffers with interval 0, an optional bound),
and the kernel's live Via5/DxPd counts (poolcount.py) sampled while it runs: does a swap loop at thousands of fps build a GPU submission backlog, and which bound stops it?

MODE  none     no bound (WGL has none)
      ring2    p4gl_fence.c's ring: glFenceSync after the swap, wait (FLUSH_COMMANDS_BIT) for the fence two frames back, delete it
      ring1    the same with one frame
      finish   glFinish before every swap (P4PC_GLFINISH=1)
      finishn  glFinish after every 8th swap
      flush    glFlush after the swap, no wait
Env: NOSWAP=1 flushes (glFlush) instead of swapping, like the OFFSCREEN path with no blit; LIMIT=N the abort threshold; run it only inside the single game slot
(tools/p3/local: take it with llib_wait_slot, like lrun.sh) and below normal priority. Measured 12/8 (docs/p3/LOCAL-RUN.md "Via5 is system-wide"): with SwapBuffers (interval 0) no backlog
at 2,700 fps or with 100 full 2048x2048 quads a frame, whatever the mode; with NOSWAP=1 and 10 full 4096x4096 quads a frame `none` queued +58,536 Via5 in 2 s (one packet per flushed frame,
30,000 fps; the repeat +55,840) and aborted, `ring2` +15 / 0 (the CPU waits 1.0-1.5 ms a frame for the GPU, 908 / 583 fps), `ring1` 0, `finish` 0.
Safety: aborts (glFinish, destroys the context, exits 0) when live Via5 rises more than LIMIT (env, default 40000) over the start, or after SECONDS.
Prints one line per second: frames, fps, Via5 over base, non-paged MB; and a summary line (JSON) at the end."""
import ctypes
import ctypes.wintypes as w
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import poolcount  # noqa: E402

mode = sys.argv[1]
secs = float(sys.argv[2])
draws = int(sys.argv[3]) if len(sys.argv) > 3 else 0
size = int(sys.argv[4]) if len(sys.argv) > 4 else 64
limit = int(os.environ.get("LIMIT", "40000"))
noswap = os.environ.get("NOSWAP", "") == "1"

u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32")
g32 = ctypes.WinDLL("gdi32")
gl = ctypes.WinDLL("opengl32")
HINST = k32.GetModuleHandleW(None)
u32.CreateWindowExW.restype = w.HWND
u32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
u32.GetDC.restype = w.HDC
u32.GetDC.argtypes = [w.HWND]
u32.DestroyWindow.argtypes = [w.HWND]
u32.ReleaseDC.argtypes = [w.HWND, w.HDC]


class PFD(ctypes.Structure):
    _fields_ = [("nSize", w.WORD), ("nVersion", w.WORD), ("dwFlags", w.DWORD), ("iPixelType", w.BYTE), ("cColorBits", w.BYTE),
                ("cRedBits", w.BYTE), ("cRedShift", w.BYTE), ("cGreenBits", w.BYTE), ("cGreenShift", w.BYTE), ("cBlueBits", w.BYTE),
                ("cBlueShift", w.BYTE), ("cAlphaBits", w.BYTE), ("cAlphaShift", w.BYTE), ("cAccumBits", w.BYTE), ("cAccumRedBits", w.BYTE),
                ("cAccumGreenBits", w.BYTE), ("cAccumBlueBits", w.BYTE), ("cAccumAlphaBits", w.BYTE), ("cDepthBits", w.BYTE),
                ("cStencilBits", w.BYTE), ("cAuxBuffers", w.BYTE), ("iLayerType", w.BYTE), ("bReserved", w.BYTE), ("dwLayerMask", w.DWORD),
                ("dwVisibleMask", w.DWORD), ("dwDamageMask", w.DWORD)]


gl.wglCreateContext.restype = w.HANDLE
gl.wglCreateContext.argtypes = [w.HDC]
gl.wglMakeCurrent.argtypes = [w.HDC, w.HANDLE]
gl.wglDeleteContext.argtypes = [w.HANDLE]
gl.wglGetProcAddress.restype = ctypes.c_void_p
gl.wglGetProcAddress.argtypes = [ctypes.c_char_p]
g32.ChoosePixelFormat.argtypes = [w.HDC, ctypes.POINTER(PFD)]
g32.SetPixelFormat.argtypes = [w.HDC, ctypes.c_int, ctypes.POINTER(PFD)]
g32.SwapBuffers.argtypes = [w.HDC]
gl.glClearColor.argtypes = [ctypes.c_float] * 4
gl.glRectf.argtypes = [ctypes.c_float] * 4
gl.glColor4f.argtypes = [ctypes.c_float] * 4


def proc(name, res, *args):
    return ctypes.WINFUNCTYPE(res, *args)(gl.wglGetProcAddress(name.encode()))


def counts():
    s = poolcount.sample()
    return s["via5"], s["dxpd"], s["nonpaged_bytes"]


hwnd = u32.CreateWindowExW(0, "Static", "swapflood", 0x80000000, 0, 0, size, size, None, None, HINST, None)  # WS_POPUP, never shown
hdc = u32.GetDC(hwnd)
pfd = PFD()
pfd.nSize = ctypes.sizeof(pfd)
pfd.nVersion = 1
pfd.dwFlags = 0x25  # DRAW_TO_WINDOW | SUPPORT_OPENGL | DOUBLEBUFFER
pfd.cColorBits = 32
pfd.cDepthBits = 24
pf = g32.ChoosePixelFormat(hdc, ctypes.byref(pfd))
g32.SetPixelFormat(hdc, pf, ctypes.byref(pfd))
ctx = gl.wglCreateContext(hdc)
gl.wglMakeCurrent(hdc, ctx)
U = ctypes.c_uint
swapint = proc("wglSwapIntervalEXT", ctypes.c_int, ctypes.c_int)
swapint(0)
fs = proc("glFenceSync", ctypes.c_void_p, U, U)
cw = proc("glClientWaitSync", U, ctypes.c_void_p, U, ctypes.c_uint64)
ds = proc("glDeleteSync", None, ctypes.c_void_p)

depth = {"ring2": 2, "ring1": 1}.get(mode, 0)
ring = []
via0, dxpd0, np0 = counts()
print("mode %s secs %.0f draws %d size %d: base Via5 %d DxPd %d np %.2f GB" % (mode, secs, draws, size, via0, dxpd0, np0 / 2**30), flush=True)
t0 = time.time()
tlast = t0
flast = 0
frames = 0
peak = 0
waits = 0
waitns = 0
aborted = ""
samples = []
try:
    while True:
        now = time.time()
        if now - t0 >= secs:
            break
        if now - tlast >= 1.0:
            v, d, n = counts()
            peak = max(peak, v - via0)
            samples.append((round(now - t0, 1), frames, v - via0))
            print("t %4.1f frames %7d fps %6.0f Via5 +%d DxPd +%d np %.2f GB" % (now - t0, frames, (frames - flast) / (now - tlast), v - via0, d - dxpd0, n / 2**30), flush=True)
            if v - via0 > limit:
                aborted = "Via5 +%d over the limit %d" % (v - via0, limit)
                break
            tlast = now
            flast = frames
        gl.glClearColor(0.1, 0.2, (frames & 255) / 255.0, 1.0)
        gl.glClear(0x4100)
        for i in range(draws):
            gl.glColor4f((i & 7) / 7.0, 0.3, 0.5, 1.0)
            gl.glRectf(-1.0, -1.0, 1.0, 1.0)
        if mode == "finish":
            gl.glFinish()
        if noswap:
            gl.glFlush()
        else:
            g32.SwapBuffers(hdc)
        frames += 1
        if mode == "finishn" and frames % 8 == 0:
            gl.glFinish()
        elif mode == "flush":
            gl.glFlush()
        elif depth:
            ring.append(fs(0x9117, 0))
            if len(ring) > depth:
                old = ring.pop(0)
                t1 = time.perf_counter_ns()
                r = cw(old, 1, 100000000)
                while r not in (0x911A, 0x911C):
                    if r == 0x911D:
                        raise SystemExit("wait failed")
                    r = cw(old, 1, 100000000)
                waitns += time.perf_counter_ns() - t1
                waits += 1
                ds(old)
except BaseException as e:
    aborted = repr(e)
dt = time.time() - t0
gl.glFinish()
v1, d1, n1 = counts()
gl.wglMakeCurrent(None, None)
gl.wglDeleteContext(ctx)
u32.ReleaseDC(hwnd, hdc)
u32.DestroyWindow(hwnd)
time.sleep(2)
v2, d2, n2 = counts()
print(json.dumps({"mode": mode, "draws": draws, "size": size, "secs": round(dt, 1), "frames": frames, "fps": round(frames / dt), "peak_via5_over_base": peak, "via5_after_finish": v1 - via0,
                  "waits": waits, "wait_ms_per_frame": round(waitns * 1e-6 / max(frames, 1), 4), "aborted": aborted, "via5_after_destroy": v2 - via0, "dxpd_after_destroy": d2 - dxpd0}), flush=True)
