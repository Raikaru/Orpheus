#!/usr/bin/env python3
"""conc.py: K concurrent hidden Orpheus games on the PC's one GPU, under a watchdog (Windows). The test of an earlier batch / docs/p3/LOCAL-RUN.md "Concurrent games".

Why: Izanagi's PoolFix frame-sync ring wedged the GPU scheduler when several render-thread processes ran at once (main without it is clean at 4); this runs the same shape on Orpheus and
records, for each configuration, whether every process kept drawing frames, what the kernel's live Via5 count did (poolcount.py: system-wide, so the foreign GPU processes are listed), and
whether every process left by itself when asked.

    python conc.py --exe <path>/p3pc.exe --k 4 --secs 40 --tag c1 [--ring 2|0|-] [--turbo 1|2|0] [--rt 1|0] [--route ROUTE] [--save-in TAR] [--out DIR]
                   [--env KEY=VALUE]... [--via5-limit 100000] [--np-limit-gb 8] [--stall 10] [--idle-wait 120]

    --ring N    P4PC_FRAMES_IN_FLIGHT=N for every game (`-`: leave it unset: the binary's default)
    --env       extra game environment, repeatable (P4PC_RESOLUTION=scale:4 makes the games GPU-bound: the case in which a ring has to wait)
    --turbo     P4PC_TURBO (0 = real time, paced by the game's clock)
    --rt        P4PC_RENDER_THREAD (1 = forced on, 0 = off, default 1); P4PC_GLFINISH is never set (it would switch the render thread off)
Watchdog (checked every 0.25 s): a game that has been up for 30 s whose output file has not grown for --stall seconds (the route prints a line every few frames; a perf line alone comes only
every 10 s), the live Via5 count more than
--via5-limit over the level before the start, or non-paged pool above --np-limit-gb: every game gets the close request (softstop.py: exit(0) finishes the GPU work and destroys the context),
15 s to leave, and only then is a survivor forced (taskkill /F /T: the leak the whole lane is about: `forced` in the result). At --secs the same stop runs and is the normal end.
Refuses to start while another game process (p3pc*, p4pc*, pcsx2*, p4hook*) is running (waits --idle-wait seconds): a foreign game's backlog would be read as ours.
Take the single local game slot first (tools/p3/local/conc.sh does). Output: DIR/conc-TAG.json (one result per line, appended), DIR/conc-TAG.csv (every sample), DIR/conc-TAG-<i>.out
(each game's output); one summary line on stdout. Exit status 0 = clean (nobody stalled, nobody forced, no limit hit), 1 = tripped or forced, 3 = could not start.
"""
import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import tarfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import poolcount  # noqa: E402

ISO = os.environ.get("ORPHEUS_ISO", "D:\\Shin Megami Tensei - Persona 3 FES (USA)\\Shin Megami Tensei - Persona 3 FES (USA).iso")
FLATTEN = os.path.join(HERE, "..", "routes", "flatten.py")
DEFAULT_ROUTE = os.path.join(HERE, "..", "routes", "grind-6-6-chunk.route")
DEFAULT_SAVE = os.path.join(os.environ.get("ORPHEUS_SAVES", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "orpheus-saves")), "tartarus-entrance-6-6.save.tar")
BELOW_NORMAL = 0x4000
NO_WINDOW = 0x08000000
GAME_IMAGE = re.compile(r"^(p3pc|p4pc|pcsx2|p4hook)", re.I)


def game_processes():
    """[(pid, image)] of the processes that look like a game (tasklist)"""
    out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout
    found = []
    for ln in out.splitlines():
        parts = [x.strip('"') for x in ln.split('","')]
        if len(parts) >= 2 and GAME_IMAGE.match(parts[0]):
            found.append((int(parts[1]), parts[0]))
    return found


def read_tail(path, n=16384):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - n))
            return size, f.read().decode("latin1")
    except OSError:
        return 0, ""


def last_stamp(text):
    ts = re.findall(r"p4diag: perf t=(\d+)s", text)
    return int(ts[-1]) if ts else -1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--k", type=int, default=1)
    ap.add_argument("--secs", type=float, default=40)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--ring", default="-")
    ap.add_argument("--turbo", default="1")
    ap.add_argument("--rt", default="1")
    ap.add_argument("--route", default=DEFAULT_ROUTE)
    ap.add_argument("--save-in", default=DEFAULT_SAVE)
    ap.add_argument("--out", default=os.environ.get("ORPHEUS_SHOTS", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "orpheus-shots")))
    ap.add_argument("--via5-limit", type=int, default=100000)
    ap.add_argument("--np-limit-gb", type=float, default=8.0)
    ap.add_argument("--stall", type=float, default=10.0)
    ap.add_argument("--idle-wait", type=float, default=120.0)
    ap.add_argument("--env", action="append", default=[], help="KEY=VALUE for every game (e.g. P4PC_RESOLUTION=scale:4: a GPU-bound load)")
    a = ap.parse_args()
    exe = os.path.abspath(a.exe)
    os.makedirs(a.out, exist_ok=True)
    work = os.path.join(a.out, "conc-" + a.tag + "-run")
    os.makedirs(work, exist_ok=True)

    # nobody else's game on the GPU
    t0 = time.time()
    while game_processes():
        if time.time() - t0 > a.idle_wait:
            print("conc: another game is running (%s): not starting" % game_processes(), flush=True)
            return 3
        time.sleep(3)

    flat = os.path.join(work, "input.script")
    for attempt in range(8):  # a starved PC fails a process start now and then (0xC0000142): try again
        if subprocess.run([sys.executable, FLATTEN, os.path.abspath(a.route), flat]).returncode == 0:
            break
        time.sleep(5)
    else:
        print("conc: cannot flatten %s" % a.route, flush=True)
        return 3
    base_env = {k: v for k, v in os.environ.items() if not k.startswith("P4PC_")}
    games = []
    for i in range(a.k):
        d = os.path.join(work, "g%d" % i)
        save = os.path.join(d, "save")
        os.makedirs(save, exist_ok=True)
        if a.save_in and os.path.exists(a.save_in):
            with tarfile.open(a.save_in) as t:
                t.extractall(save)
        env = dict(base_env)
        env.update({
            "P4PC_ISO": ISO, "P4PC_HIDDEN_WINDOW": "1", "SDL_AUDIODRIVER": "dummy", "SDL_AUDIO_DRIVER": "dummy", "P4PC_CONFIG": "none", "P4PC_TRAP_CONTINUE": "1",
            "P4PC_DIAG": "1", "P4PC_LOG_FILE": os.path.join(d, "p4pc.log"), "P4PC_SAVE_DIR": save, "P4PC_INPUT_SCRIPT": flat, "P4PC_TURBO": a.turbo, "P4PC_RENDER_THREAD": a.rt,
        })
        env.update(kv.split("=", 1) for kv in a.env)
        if a.ring != "-":
            env["P4PC_FRAMES_IN_FLIGHT"] = a.ring
        games.append({"i": i, "dir": d, "env": env, "out": os.path.join(a.out, "conc-%s-%d.out" % (a.tag, i))})

    before = poolcount.floor(24)
    base_via5 = sorted(poolcount.sample()["via5"] for _ in range(8))[0]
    csv = open(os.path.join(a.out, "conc-%s.csv" % a.tag), "w")
    csv.write("t,dxpd,via5,floor,nonpaged_bytes\n")
    start = time.time()
    for g in games:
        f = open(g["out"], "wb")
        g["p"] = subprocess.Popen([exe], env=g["env"], cwd=os.path.dirname(exe), stdout=f, stderr=subprocess.STDOUT, creationflags=BELOW_NORMAL | NO_WINDOW)
        g["t_start"] = time.time()
        g["stamp"], g["stamp_at"], g["size"] = -1, time.time(), 0
    print("conc %s: K=%d ring=%s turbo=%s rt=%s secs=%g pids %s; Via5 base %d, DxPd floor before %d" % (a.tag, a.k, a.ring, a.turbo, a.rt, a.secs, [g["p"].pid for g in games], base_via5, before["floor"]), flush=True)

    samples = []
    reason = ""
    last_check = 0.0
    foreign = {}
    while True:
        now = time.time()
        s = poolcount.sample()
        samples.append((now - start, s["via5"], s["nonpaged_bytes"]))
        csv.write("%.2f,%d,%d,%d,%d\n" % (s["t"], s["dxpd"], s["via5"], s["floor"], s["nonpaged_bytes"]))
        csv.flush()
        if now - last_check >= 1.0:
            last_check = now
            for k, v in poolcount.foreign("p3pc*").items():
                foreign[k] = max(foreign.get(k, 0), v)
            for g in games:
                if g["p"].poll() is not None:
                    continue
                size, text = read_tail(g["out"])
                st = last_stamp(text)
                if size != g["size"] or st != g["stamp"]:
                    g["stamp_at"] = now
                g["stamp"], g["size"] = st, size
                up = now - g["t_start"]
                if up > 30 and now - g["stamp_at"] > a.stall and not reason:
                    reason = "STALL: game %d (pid %d): its output has not grown for %.0f s (last perf stamp t=%ds, %d bytes), up %.0f s" % (g["i"], g["p"].pid, now - g["stamp_at"], g["stamp"], size, up)
        if not reason and s["via5"] - base_via5 > a.via5_limit:
            reason = "VIA5: %d live (base %d) over the limit %d" % (s["via5"], base_via5, a.via5_limit)
        if not reason and s["nonpaged_bytes"] > a.np_limit_gb * 2**30:
            reason = "NONPAGED: %.2f GB over the limit %.1f" % (s["nonpaged_bytes"] / 2**30, a.np_limit_gb)
        if not reason:
            # a route that ends (exit 0, or 6: the grind route's 150,000-flip guard) is a normal end; anything else is a crash
            dead = [g for g in games if g["p"].poll() not in (None, 0, 6)]
            if dead:
                reason = "EXIT: game %d ended by itself after %.0f s with code %s" % (dead[0]["i"], now - start, dead[0]["p"].returncode)
        if reason or now - start >= a.secs or all(g["p"].poll() is not None for g in games):
            break
        time.sleep(0.25)

    ended = time.time() - start
    t_stop = time.time()
    for g in games:
        if g["p"].poll() is None:
            subprocess.run([sys.executable, os.path.join(HERE, "softstop.py"), "--post", str(g["p"].pid)], capture_output=True)
    forced = []
    while time.time() - t_stop < 15 and any(g["p"].poll() is None for g in games):
        s = poolcount.sample()
        samples.append((time.time() - start, s["via5"], s["nonpaged_bytes"]))
        csv.write("%.2f,%d,%d,%d,%d\n" % (s["t"], s["dxpd"], s["via5"], s["floor"], s["nonpaged_bytes"]))
        time.sleep(0.25)
    left_after = time.time() - t_stop
    for g in games:
        if g["p"].poll() is None:
            forced.append(g["p"].pid)
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(g["p"].pid)], capture_output=True)
    for g in games:
        try:
            g["p"].wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
    csv.close()
    time.sleep(12)
    after = poolcount.floor(24)

    procs = []
    for g in games:
        size, text = read_tail(g["out"], 200000)
        fence = re.search(r"p4gl: GPU frames in flight bounded to \d+: (\d+) frames fenced.*?still held the frame \d+ back at (\d+) of them, the longest wait ([\d.]+) ms", text)
        summ = re.search(r"p4diag: summary run=(\d+)s n=(\d+) avg=([\d.]+)ms", text)
        procs.append({"i": g["i"], "rc": g["p"].returncode, "forced": g["p"].pid in forced, "last_stamp": last_stamp(text),
                      "frames": int(summ.group(2)) if summ else None, "run_s": int(summ.group(1)) if summ else None, "avg_ms": float(summ.group(3)) if summ else None,
                      "ring": {"fenced": int(fence.group(1)), "stalls": int(fence.group(2)), "longest_ms": float(fence.group(3))} if fence else None,
                      "clean_exit": "p4diag: clean exit" in text})
    via = [v for _, v, _ in samples]
    res = {"tag": a.tag, "k": a.k, "ring": a.ring, "turbo": a.turbo, "rt": a.rt, "exe": os.path.basename(exe), "secs": round(ended, 1), "tripped": reason, "forced": forced,
           "left_s_after_close": round(left_after, 1), "via5_base": base_via5, "via5_median": int(statistics.median(via)), "via5_max": max(via), "np_max_gb": round(max(n for _, _, n in samples) / 2**30, 2),
           "floor_before": before["floor"], "floor_after": after["floor"], "foreign_gpu_processes": foreign, "procs": procs}
    with open(os.path.join(a.out, "conc-%s.json" % a.tag), "a") as f:
        f.write(json.dumps(res) + "\n")
    frames = [p["frames"] or 0 for p in procs]
    print("RESULT %s: K=%d ring=%s turbo=%s rt=%s: %s; ran %.0f s, forced %d, all left %.1f s after the close request; Via5 base %d median %d max %d, non-paged max %.2f GB; DxPd floor %d -> %d (%+d); "
          "frames per game %s, avg ms %s; ring stalls %s; foreign GPU processes: %s" % (
              a.tag, a.k, a.ring, a.turbo, a.rt, reason or "no trip", ended, len(forced), left_after, base_via5, res["via5_median"], res["via5_max"], res["np_max_gb"],
              before["floor"], after["floor"], after["floor"] - before["floor"], frames, [p["avg_ms"] for p in procs], [p["ring"] and "%d/%d@%.0fms" % (p["ring"]["stalls"], p["ring"]["fenced"], p["ring"]["longest_ms"]) for p in procs],
              foreign or "none"), flush=True)
    return 1 if reason or forced else 0


if __name__ == "__main__":
    sys.exit(main())
