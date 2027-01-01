#!/usr/bin/env python3
"""android_run.py: install the Orpheus debug APK on a phone and run a scripted route in it, then bring the log, the captures and the audio hash back.

    python tools/p3/android_run.py --serial S install  orpheus-debug.apk
    python tools/p3/android_run.py --serial S push-iso /path/to/Persona3FES-USA.iso
    python tools/p3/android_run.py --serial S run --route newgame-4-18-exit.route [--save-in FIXTURE.save.tar] --out DIR [--tag T] [--timeout SECS] [--env NAME=VALUE ...]
    python tools/p3/android_run.py --serial S live --script FILE --out DIR [--iso-uri] [--real-audio] [--env NAME=VALUE ...]
    python tools/p3/android_run.py --serial S stop

Everything the game reads or writes goes through the app's own media directory, /sdcard/Android/media/<package>/files (the one place adb and the app both reach without a storage
permission on Android 11+): the disc image, the flattened route, the memory-card fixture, the log, the captures. Only the debug application (io.github.raikaru.orpheus.debug) is used: the
player's release is never installed, stopped or touched. `run` does what tools/p3/remote/rrun.sh does for the desktop builds: the same environment (P4PC_TURBO=2, P4PC_INPUT_STATE_LOG=1,
P4PC_INPUT_SCRIPT=<route flattened by tools/p3/routes/flatten.py>, P4PC_AUDIO_HASH, SDL's dummy audio driver, P4PC_TRAP_CONTINUE=1, P4PC_DIAG=1), so `tools/p3/routes/compare.py A.out B.out`
compares an Android run with a desktop one.

The phone is the maintainers' lab phone (shared with Izanagi, docs: its tools/phone_game_runner.py): every command here holds its lock file (ORPHEUS_PHONE_LOCK) through Izanagi's own `Session` (the live lock, the lock file, the
durable stay-awake receipt that restores the setting even after a crash), and gives the phone back when another user of the phone files a priority request (tools/phone_priority.py;
exit 3: nothing is lost, run the command again later). Only the debug application is touched; nothing under /data/local/tmp/p4pc (Izanagi's workspace) is.

The phone's screen has to be on while the game runs (the activity pauses the game with the screen); `run` keeps it awake with `svc power stayon usb` and puts the setting back at the end.
The runs are bracketed by a thermal and battery reading (dumpsys) so that a long route's heat is on record.
"""
import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
LOCK = os.environ.get("ORPHEUS_PHONE_LOCK", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "phone.lock"))
MAX_BATTERY_C = float(os.environ.get("ORPHEUS_PHONE_MAX_C", "42.5"))   # a run stops when the battery reads this (the S20+ throttles from about 43)
BUSY = 3
PKG = os.environ.get("ORPHEUS_APP_ID", "io.github.raikaru.orpheus.debug")   # the debug application unless a release APK is under test (ORPHEUS_APP_ID=io.github.raikaru.orpheus)
# The app is started under the launcher's tools' alias: a release takes the env, iso and elf extras only from that name, which asks for
# DUMP (adb's shell has it). An APK from before the alias has only the launcher, which takes them from anyone: am_start() falls back to it.
TOOLS = PKG + "/io.github.raikaru.orpheus.OrpheusTools"   # (the classes keep the namespace, the debug build only has another application id)
LAUNCHER = PKG + "/io.github.raikaru.orpheus.OrpheusLauncher"
MEDIA = "/sdcard/Android/media/%s/files" % PKG
ISO_NAME = "p3fes-usa.iso"


class Phone:
    def __init__(self, serial, adb="adb"):
        self.serial, self.adb = serial, adb

    def raw(self, *args, check=True, timeout=None, text=True):
        cmd = [self.adb] + (["-s", self.serial] if self.serial else []) + list(args)
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        out = p.stdout.decode("utf-8", errors="replace") if text else p.stdout
        if check and p.returncode != 0:
            raise SystemExit("adb %s failed (rc=%d): %s" % (" ".join(args[:3]), p.returncode, out[-400:] if text else ""))
        return out

    def sh(self, command, check=False, timeout=None):
        """`adb shell` with the output as text; CRLF from a pty is normalised."""
        return self.raw("shell", command, check=check, timeout=timeout).replace("\r\n", "\n")

    def size(self, path):
        out = self.sh("stat -c %%s '%s' 2>/dev/null || echo -1" % path).strip().splitlines()
        try:
            return int(out[-1]) if out else -1
        except ValueError:
            return -1


def am_start(ph, extras=()):
    """start the app and wait (am's -W); extras are am's own arguments. Returns what am printed."""
    for name in (TOOLS, LAUNCHER):
        out = ph.sh(" ".join(["am", "start", "-W", "-n", name] + list(extras)))
        if "Error: Activity class" not in out:   # "... does not exist": this APK has no alias
            break
    return out


def cmd_install(ph, a):
    out = ph.raw("install", "-r", "-d", a.apk)
    print(out.strip())
    ph.sh("mkdir -p '%s'" % MEDIA)
    ph.sh("pm grant %s android.permission.POST_NOTIFICATIONS 2>/dev/null" % PKG)


def cmd_push_iso(ph, a):
    iso = Path(a.iso)
    want = iso.stat().st_size
    dest = "%s/%s" % (MEDIA, ISO_NAME)
    ph.sh("mkdir -p '%s'" % MEDIA)
    if ph.size(dest) == want and not a.force:
        print("push-iso: %s is already there (%d bytes)" % (dest, want))
        return
    t0 = time.time()
    ph.raw("push", str(iso), dest, timeout=3600)
    print("push-iso: %d bytes in %.0fs" % (want, time.time() - t0))
    if ph.size(dest) != want:
        raise SystemExit("push-iso: the size on the phone is %d, not %d" % (ph.size(dest), want))


def thermal(ph):
    t = ph.sh("dumpsys thermalservice | grep -E 'Thermal Status|mValue|Temperature' | head -12")
    b = ph.sh("dumpsys battery | grep -E 'level|temperature|status|powered'")
    return (t + b).strip()


def battery_c(ph):
    m = re.search(r"temperature: (\d+)", ph.sh("dumpsys battery"))
    return int(m.group(1)) / 10.0 if m else None


def priority_waiting():
    """True when another user of the phone has asked for it: finish the step in hand, give it back, exit 3."""
    import phone_priority
    return bool(phone_priority.pending(LOCK))


def cmd_pull(ph, a):
    """pull a file or directory of the app's media directory (RELATIVE to /sdcard/Android/media/<package>/files) to OUT: the RAM dumps of a run (P4PC_DUMP_RAM) and the like"""
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    print(ph.raw("pull", "%s/%s" % (MEDIA, a.remote), str(out)).strip().splitlines()[-1])


def cmd_stop(ph, a):
    ph.sh("am force-stop %s" % PKG)


def flatten(route, params):
    env = dict(os.environ)
    if params:
        env["ROUTE_PARAMS"] = params
    p = subprocess.run([sys.executable, str(ROOT / "tools/p3/routes/flatten.py"), str(route)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    if p.returncode != 0:
        raise SystemExit("flatten.py failed: %s" % p.stderr.decode(errors="replace"))
    return p.stdout


def cmd_live(ph, a):
    """A real-time session of the app (no input script, no turbo: what a player runs) driven by a script of lines, one per step:
        launch                      start the launcher with the disc image (a path, or with --iso-uri a file:// URI, which the activity opens as the descriptor "fd:N" the picker's URIs become)
        wait SECONDS
        shot NAME                   the screen as it is (adb screencap) -> OUT/<NAME>.png
        tap X Y [MS]                a stationary press of MS milliseconds (default 180: `adb shell input tap` can miss the 30 Hz poll)
        swipe X1 Y1 X2 Y2 MS
        key KEYCODE                 for example KEYCODE_HOME, KEYCODE_BACK
        resume                      bring the app back to the front (the launcher's task)
        log PATTERN                 print the lines of the game's log that match, since the start
        mark TEXT                   a line in the transcript
    The game's log, logcat, the audio state (dumpsys audio / media.audio_flinger) and the thermal readings are saved at the end."""
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tag = a.tag or "live"
    run = "%s/run-%s" % (MEDIA, tag)
    iso = "%s/%s" % (MEDIA, ISO_NAME)
    ph.sh("am force-stop %s; rm -rf '%s'; mkdir -p '%s/save'" % (PKG, run, run))
    env = {"P4PC_TRAP_CONTINUE": "1", "P4PC_DIAG": "1", "P4PC_SAVE_DIR": run + "/save", "P4PC_LOG_FILE": run + "/p4pc.log", "P4PC_LOGCAT": "1", "P4PC_AUDIO_HASH": run + "/audio.hash"}
    if not a.real_audio:
        env["SDL_AUDIODRIVER"] = "dummy"
        env["P4PC_UNATTENDED"] = "1"   # not a player's run: no settings file is written
    for kv in a.env or []:
        k, _, v = kv.partition("=")
        env[k] = v
    prev = ph.sh("settings get global stay_on_while_plugged_in").strip()
    ph.sh("svc power stayon true; input keyevent KEYCODE_WAKEUP; wm dismiss-keyguard")
    ph.sh("logcat -c")
    before = thermal(ph)
    transcript = []

    def launch():
        args = ["--es", "iso", ("file://" + iso) if a.iso_uri else iso]
        for i, (k, v) in enumerate(env.items()):
            args += ["--es", "env%d" % i, "'%s=%s'" % (k, v)]
        return am_start(ph, args).strip().splitlines()[-1:]

    try:
        for line in Path(a.script).read_text().splitlines():
            w = line.split("#")[0].split()
            if not w:
                continue
            if priority_waiting():
                transcript.append("stopped: the phone was asked for")
                break
            op = w[0]
            transcript.append(line.strip())
            if op == "launch":
                transcript.append(" -> %s" % launch())
            elif op == "wait":
                end = time.time() + float(w[1])
                while time.time() < end:
                    time.sleep(min(5, max(0.0, end - time.time())))
                    t = battery_c(ph)
                    if t is not None and t >= MAX_BATTERY_C:
                        transcript.append("stopped: battery %.1f C" % t)
                        raise SystemExit(1)
            elif op == "shot":
                data = ph.raw("exec-out", "screencap", "-p", text=False)
                (out / (w[1] + ".png")).write_bytes(data)
            elif op == "tap":
                x, y, ms = w[1], w[2], (w[3] if len(w) > 3 else "180")
                ph.sh("input swipe %s %s %s %s %s" % (x, y, x, y, ms))
            elif op == "swipe":
                ph.sh("input swipe %s" % " ".join(w[1:6]))
            elif op == "key":
                ph.sh("input keyevent %s" % w[1])
            elif op == "resume":
                transcript.append(" -> %s" % am_start(ph).strip().splitlines()[-1:])
            elif op == "log":
                got = ph.sh("grep -a -E '%s' '%s/p4pc.log' | tail -n 20" % (w[1], run))
                transcript.append(got.rstrip())
            elif op == "mark":
                transcript.append(" ".join(w[1:]))
            else:
                raise SystemExit("live: unknown step %r" % line)
    finally:
        after = thermal(ph)
        audio = ph.sh("dumpsys audio | grep -iE 'orpheus|raikaru|AAudio|stream.*(music|game)' | head -20") + ph.sh("dumpsys media.audio_flinger | grep -iE -B1 -A6 'raikaru|AAudio' | head -60")
        ph.sh("am force-stop %s" % PKG)
        ph.raw("pull", run + "/p4pc.log", str(out / (tag + ".out")), check=False)
        ph.raw("pull", run + "/audio.hash", str(out / (tag + ".audio.hash")), check=False)
        (out / (tag + ".logcat")).write_text(ph.sh("logcat -b all -d -v threadtime"), encoding="utf-8")
        (out / (tag + ".audio-state")).write_text(audio, encoding="utf-8")
        (out / (tag + ".thermal")).write_text("before\n%s\nafter\n%s\n" % (before, after), encoding="utf-8")
        (out / (tag + ".transcript")).write_text("\n".join(transcript) + "\n", encoding="utf-8")
        if prev and prev != "null":
            ph.sh("settings put global stay_on_while_plugged_in %s" % prev)
        else:
            ph.sh("settings delete global stay_on_while_plugged_in")
    print("\n".join(transcript))


def cmd_run(ph, a):
    tag = a.tag or Path(a.route).stem
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    run = "%s/run-%s" % (MEDIA, tag)
    iso = "%s/%s" % (MEDIA, ISO_NAME)
    if ph.size(iso) < 0:
        raise SystemExit("run: no disc image on the phone (push-iso first)")
    route = Path(a.route)
    if not route.exists():
        route = ROOT / "tools/p3/routes" / a.route
    ph.sh("am force-stop %s; rm -rf '%s'; mkdir -p '%s/save'" % (PKG, run, run))
    script = out / (tag + ".script")
    if a.wrap_exit:   # a route that ends with DONE and plays on: the matrix runs `include ROUTE` + `exit 0` (matrix-routes.tsv, wrap = exit); the include counts in the step labels (`home@5`)
        wrapper = out / (tag + ".wrapper.route")
        wrapper.write_text("include %s\nexit 0\n" % Path(route).resolve().as_posix(), encoding="utf-8", newline="\n")
        route = wrapper
    text = flatten(route, a.params)
    script.write_bytes(text)
    ph.raw("push", str(script), run + "/input.script")
    if a.save_in:
        ph.raw("push", a.save_in, run + "/save.tar")
        ph.sh("cd '%s/save' && tar -xf ../save.tar && rm ../save.tar" % run, check=True)
    env = {
        "P4PC_TURBO": "2", "P4PC_INPUT_STATE_LOG": "1", "P4PC_INPUT_SCRIPT": run + "/input.script", "P4PC_TRAP_CONTINUE": "1", "P4PC_DIAG": "1",
        "P4PC_SAVE_DIR": run + "/save", "P4PC_LOG_FILE": run + "/p4pc.log", "P4PC_LOGCAT": "0", "P4PC_CAPTURE_PNG": run + "/shot_%d.png",
        "P4PC_AUDIO_HASH": run + "/audio.hash", "P4PC_CONFIG": "none",
    }
    if not a.real_audio:
        env["SDL_AUDIODRIVER"] = "dummy"
    if a.realtime:   # the route at the game's own pace, every frame drawn: what a player's phone does (the perf lines of the log are the measurement)
        del env["P4PC_TURBO"]
    if a.params:
        env["ROUTE_PARAMS"] = a.params
    for kv in a.env or []:
        k, _, v = kv.partition("=")
        env[k] = v
    # screen on, awake; the previous stay-on value is put back at the end
    prev = ph.sh("settings get global stay_on_while_plugged_in").strip()
    ph.sh("svc power stayon true; input keyevent KEYCODE_WAKEUP; wm dismiss-keyguard")   # (the Session's receipt restores the setting at the end, whatever happens)
    ph.sh("logcat -c")
    before = thermal(ph)
    args = ["--es", "iso", iso]
    for i, (k, v) in enumerate(env.items()):
        args += ["--es", "env%d" % i, "'%s=%s'" % (k, v)]
    t0 = time.time()
    print(am_start(ph, args).strip().splitlines()[-1:])
    status, tail = None, ""
    log = run + "/p4pc.log"
    temps = []
    last_temp = 0.0
    while time.time() - t0 < a.timeout:
        time.sleep(a.poll)
        if time.time() - last_temp > 30:
            last_temp = time.time()
            t = battery_c(ph)
            temps.append((round(time.time() - t0), t))
            if t is not None and t >= MAX_BATTERY_C:
                status = "stopped: battery %.1f C" % t
                break
        if priority_waiting():
            status = "stopped: the phone was asked for"
            break
        tail = ph.sh("tail -c 3000 '%s' 2>/dev/null" % log)
        m = re.findall(r"orpheus: exited with status (-?\d+)", tail)
        if m:
            status = int(m[-1])
            break
        alive = ph.sh("pidof %s" % PKG).strip()
        if not alive and time.time() - t0 > 20:
            status = "process-gone"
            break
    wall = time.time() - t0
    after = thermal(ph)
    ph.sh("am force-stop %s" % PKG)
    for name in ("p4pc.log", "audio.hash"):
        ph.raw("pull", "%s/%s" % (run, name), str(out / (tag + "." + ("out" if name == "p4pc.log" else name))), check=False)
    shots = ph.sh("ls '%s' | grep '^shot_'" % run).split()
    for s in shots:
        ph.raw("pull", "%s/%s" % (run, s), str(out / ("%s_%s" % (tag, s))), check=False)
    (out / (tag + ".logcat")).write_text(ph.sh("logcat -b all -d -v threadtime"), encoding="utf-8")   # everything since `logcat -c` at the start: a tombstone, an lmkd kill
    (out / (tag + ".thermal")).write_text("before\n%s\nafter\n%s\nbattery C by second: %s\n" % (before, after, temps), encoding="utf-8")
    if prev and prev != "null":
        ph.sh("settings put global stay_on_while_plugged_in %s" % prev)
    else:
        ph.sh("settings delete global stay_on_while_plugged_in")
    if a.keep_run is False:
        ph.sh("rm -rf '%s'" % run)
    print("run %s: status %s after %.0fs, %d captures -> %s" % (tag, status, wall, len(shots), out))
    if isinstance(status, str) and status.startswith("stopped: the phone"):
        sys.exit(BUSY)
    sys.exit(0 if status == a.expect else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial", default=os.environ.get("ANDROID_SERIAL", ""))
    ap.add_argument("--adb", default=os.environ.get("ANDROID_ADB", "adb"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("install"); p.add_argument("apk")
    p = sub.add_parser("push-iso"); p.add_argument("iso"); p.add_argument("--force", action="store_true")
    sub.add_parser("stop")
    p = sub.add_parser("pull")
    p.add_argument("--remote", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("live")
    p.add_argument("--script", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--tag")
    p.add_argument("--iso-uri", action="store_true", help="give the activity file://<disc image> (the descriptor path the document picker's URIs take) instead of the path")
    p.add_argument("--real-audio", action="store_true")
    p.add_argument("--env", action="append")
    p = sub.add_parser("run")
    p.add_argument("--route", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--tag")
    p.add_argument("--save-in", help="a memory-card fixture tar (<saves>/<name>.save.tar)")
    p.add_argument("--params", help="ROUTE_PARAMS")
    p.add_argument("--timeout", type=int, default=900)
    p.add_argument("--poll", type=float, default=5.0)
    p.add_argument("--expect", type=int, default=0, help="the exit status the route must end with")
    p.add_argument("--env", action="append")
    p.add_argument("--real-audio", action="store_true", help="leave SDL's audio driver alone (AAudio) instead of the dummy one")
    p.add_argument("--keep-run", action="store_true")
    p.add_argument("--realtime", action="store_true", help="no P4PC_TURBO: the route runs at the game's pace with every frame drawn")
    p.add_argument("--wrap-exit", action="store_true", help="append `exit 0` to the flattened route (matrix-routes.tsv `wrap = exit`)")
    a = ap.parse_args()
    if a.cmd == "run" and a.keep_run is False:
        a.keep_run = False
    from phone_game_runner import Session, Unavailable
    from phone_stage import Phone as StagePhone
    stage = StagePhone.preferred(a.serial) if a.serial else StagePhone.preferred("R5CN205LHRV")
    try:
        with Session(stage, LOCK):
            if priority_waiting():
                print("android_run: a land check waits for the phone; not starting (exit 3)")
                sys.exit(BUSY)
            ph = Phone(stage.serial, a.adb)
            {"install": cmd_install, "push-iso": cmd_push_iso, "stop": cmd_stop, "run": cmd_run, "live": cmd_live, "pull": cmd_pull}[a.cmd](ph, a)
    except Unavailable as exc:
        print("android_run: the phone is not available (%s); try again later" % exc)
        sys.exit(BUSY)


if __name__ == "__main__":
    main()
