#!/usr/bin/env python3
"""Machine load beside a measurement: once a second `time_iso,cpu_percent,game_procs,other_cpu_top,gpu_util,gpu_mem_mb`.

    loadmon.py OUT.csv [seconds]

`cpu_percent` is the whole machine; `game_procs` counts running p3pc*.exe processes (this run and other users'); `gpu_util` and `gpu_mem_mb` are nvidia-smi's (the 3D engine
utilisation of the whole GPU, other programs included). A run's frame-time distribution is only as good as the machine was idle: read these beside it.
"""
import csv
import subprocess
import sys
import threading
import time

import psutil


def main():
    out = sys.argv[1]
    limit = float(sys.argv[2]) if len(sys.argv) > 2 else 1e9
    gpu = {"u": "", "m": ""}
    stop = False
    try:
        p = subprocess.Popen(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits", "-l", "1"],
                             stdout=subprocess.PIPE, text=True)
    except OSError:
        p = None

    def reader():
        if p is None:
            return
        for line in p.stdout:
            a = line.strip().split(",")
            if len(a) == 2:
                gpu["u"], gpu["m"] = a[0].strip(), a[1].strip()
            if stop:
                break

    if p is not None:
        threading.Thread(target=reader, daemon=True).start()
    t0 = time.time()
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time_iso", "cpu_percent", "game_procs", "top_other", "gpu_util", "gpu_mem_mb"])
        psutil.cpu_percent(None)
        while time.time() - t0 < limit:
            time.sleep(1.0)
            cpu = psutil.cpu_percent(None)
            games = 0
            top = ("", 0.0)
            for pr in psutil.process_iter(["name"]):
                try:
                    n = (pr.info["name"] or "").lower()
                    if n.startswith("p3pc"):
                        games += 1
                except Exception:
                    pass
            w.writerow([time.strftime("%H:%M:%S"), f"{cpu:.0f}", games, "", gpu["u"], gpu["m"]])
            f.flush()
    stop = True
    if p is not None:
        p.terminate()


if __name__ == "__main__":
    main()
