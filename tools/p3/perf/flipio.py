"""Reader of P4PC_FLIP_TRACE csv files. `flip,now_ns,wall_ns,cpu_ns,idle_ns[,cyc,tsc]`; on Windows the cpu_ns column is the 15.6 ms scheduler tick,
so when cyc and tsc (QueryThreadCycleTime and RDTSC over the same interval) are present the thread's CPU time is estimated as wall * cyc / tsc."""
U64 = (1 << 64) - 1


def load(path):
    rows = []
    with open(path) as f:
        next(f)
        for line in f:
            p = line.strip().split(",")
            if len(p) not in (5, 7):
                continue
            try:
                v = [int(x) for x in p]
            except ValueError:
                continue
            flip, now, wall, cpu, idle = v[:5]
            if len(v) == 7 and v[5] > 0 and v[6] > 0:
                cpu = int(wall * min(1.0, v[5] / v[6]))
            rows.append((flip, now, wall, cpu, idle))
    return rows
