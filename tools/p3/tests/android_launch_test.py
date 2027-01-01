#!/usr/bin/env python3
"""The exported launcher hands any app's extras to the game, so a release takes env*, iso and elf only from
a start under the tools' alias, which asks
for android.permission.DUMP (adb's shell holds it, an ordinary app cannot). Needs a JDK (javac and java)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
JAVA = "android/app/src/main/java/io/github/raikaru/orpheus/"
APP = "io.github.raikaru.orpheus"
RUN = """package io.github.raikaru.orpheus;
public final class LaunchRun {
    public static void main(String[] args) {
        System.out.println(String.join(" ", LaunchEnv.closed(args[0].equals("debug"), args[1], java.util.Arrays.asList(args).subList(2, args.length))));
    }
}
"""


def source(rel):
    with open(os.path.join(ROOT, *rel.split("/")), encoding="utf-8") as fh:
        return fh.read()


def jdk(name):
    home = os.environ.get("JAVA_HOME")
    return shutil.which(name) or (shutil.which(name, path=os.path.join(home, "bin")) if home else None)


def check_start(check, alias, launcher):
    """android_run.py against a phone with and without the alias."""
    sys.path.insert(0, os.path.join(ROOT, "tools", "p3"))
    import android_run

    class Phone:
        def __init__(self, has_alias):
            self.has_alias, self.sent = has_alias, []

        def sh(self, command):
            self.sent.append(command)
            if alias in command and not self.has_alias:
                return "Starting: Intent { cmp=x }\nError type 3\nError: Activity class {x} does not exist.\n"
            return "Status: ok\n"

    start = getattr(android_run, "am_start", None)
    for has_alias, names, what in ((True, [alias], "android_run.py starts an APK with the alias under it"),
                                   (False, [alias, launcher], "android_run.py falls back to the launcher for an APK without the alias")):
        phone = Phone(has_alias)
        out = start(phone, ["--es", "iso", "/disc.iso"]) if start else ""
        check(what, "ok" in out and len(phone.sent) == len(names) and all(
            name + " --es iso /disc.iso" in sent and sent.startswith("am start -W -n ") for name, sent in zip(names, phone.sent)))
    tools = source("tools/p3/android_run.py") + ""
    check("the tools start the app only through am_start", tools.count('"am", "start"') == 1 and 'sh("am start' not in tools)


def main():
    javac, java = jdk("javac"), jdk("java")
    if not javac or not java:
        print("FAIL: no JDK (javac and java)")
        return 1
    work = tempfile.mkdtemp(prefix="android-launch-test-")
    run = os.path.join(work, "LaunchRun.java")
    with open(run, "w", encoding="utf-8") as fh:
        fh.write(RUN)
    subprocess.run([javac, "-encoding", "utf-8", "-d", work, os.path.join(ROOT, *(JAVA + "LaunchEnv.java").split("/")), run], check=True)
    launcher, alias = APP + ".OrpheusLauncher", APP + ".OrpheusTools"
    keys, closed = ["env", "env0", "env17", "iso", "elf", "pad", "padedit"], "env env0 env17 iso elf"
    failed = []

    def check(what, ok):
        print("%s %s" % ("ok  " if ok else "FAIL", what))
        failed.extend([] if ok else [what])

    for kind, name, want, what in (("release", launcher, closed, "a release drops env*, iso and elf of a start of the exported launcher"),
                                   ("release", "", closed, "a release drops env*, iso and elf of a start without a name"),
                                   ("release", alias, "", "a release takes them from a start under the tools' alias"),
                                   ("debug", launcher, "", "a debug build takes them from any start")):
        done = subprocess.run([java, "-cp", work, "io.github.raikaru.orpheus.LaunchRun", kind, name] + keys, capture_output=True, text=True)
        check(what, done.returncode == 0 and done.stdout.strip() == want)
    ns = "{http://schemas.android.com/apk/res/android}"
    app = ElementTree.fromstring(source("android/app/src/main/AndroidManifest.xml")).find("application")
    exported = {e.get(ns + "name"): e for e in app if e.get(ns + "exported") == "true"}
    check("the exported components are the launcher and the alias", sorted(exported) == [".OrpheusLauncher", ".OrpheusTools"])
    node = exported.get(".OrpheusTools")
    check("the alias is the launcher behind android.permission.DUMP, with no intent filter",
          node is not None and node.tag == "activity-alias" and node.get(ns + "targetActivity") == ".OrpheusLauncher"
          and node.get(ns + "permission") == "android.permission.DUMP" and len(node) == 0)
    check_start(check, alias, launcher)
    wiring = source(JAVA + "OrpheusLauncher.java")
    first, use = wiring.find("dropClosedExtras(in);"), wiring.find('in.hasExtra("iso")')
    check("the launcher removes them from its intent before it reads any",
          0 <= first < use and "LaunchEnv.closed(debuggable, getComponentName().getClassName()" in wiring and "in.removeExtra(key)" in wiring)
    print("android_launch_test: %s" % ("FAILED" if failed else "ok"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
