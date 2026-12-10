"""dt_trans.py OUT LATCSV [WAV]: pacing around the mode's on/off toggles (from the dt log lines of OUT and the latency trace) and, with a WAV, discontinuities near them."""
import sys, re, csv, struct, wave
import numpy as np
out, latcsv = sys.argv[1], sys.argv[2]
wav = sys.argv[3] if len(sys.argv) > 3 else None
tog = []
for l in open(out, errors='replace'):
    m = re.match(r'p4pc dt: (on|off) at flip (\d+).*host (\d+) ns', l)
    if m: tog.append((m.group(1), int(m.group(2)), int(m.group(3))))
rows = list(csv.DictReader(open(latcsv)))
blank = np.array([int(r['blank_ns']) for r in rows], dtype=np.int64)
real = np.array([int(r['real_blank']) for r in rows])
iv = np.diff(blank) / 1e6   # ms between consecutive presented frames' blanks
t = blank[1:]
print('toggles:', len(tog), ' frames:', len(rows))
def stats(a):
    return 'n=%d mean %.2f p50 %.2f p95 %.2f p99 %.2f max %.2f' % (len(a), a.mean(), np.percentile(a,50), np.percentile(a,95), np.percentile(a,99), a.max())
# steady state by phase: frames inside the mode (60) and outside (30): classify each interval by the nearest toggle state
state = np.zeros(len(t), dtype=int)  # 1 = mode on at that time
cur = 0; k = 0
tg = sorted(tog, key=lambda x: x[2])
for i, tt in enumerate(t):
    while k < len(tg) and tg[k][2] <= tt:
        cur = 1 if tg[k][0] == 'on' else 0; k += 1
    state[i] = cur
print('mode on :', stats(iv[state == 1]) if (state == 1).any() else '-')
print('mode off:', stats(iv[state == 0]) if (state == 0).any() else '-')
for kind, flip, ns in tg:
    i = int(np.searchsorted(t, ns))
    lo, hi = max(0, i - 8), min(len(iv), i + 9)
    w = iv[lo:hi]
    print('%-3s at flip %5d: intervals around it (ms): %s   max %.1f' % (kind, flip, ' '.join('%.1f' % x for x in w), w.max()))
if wav:
    w = wave.open(wav, 'rb')
    ch, sr, n = w.getnchannels(), w.getframerate(), w.getnframes()
    d = np.frombuffer(w.readframes(n), dtype='<i2').reshape(-1, ch).astype(np.float64)
    m = d.mean(axis=1)
    print('wav: %d ch %d Hz %.1f s' % (ch, sr, n / sr))
    win = int(sr * 0.005)
    nw = len(m) // win
    mm = m[:nw * win].reshape(nw, win)
    dif = np.abs(np.diff(m[:nw * win + 1]))[:nw * win].reshape(nw, win).max(axis=1)
    rms = np.sqrt((mm ** 2).mean(axis=1))
    med = np.median(dif[dif > 0]) if (dif > 0).any() else 0
    print('5 ms windows: %d, median max|diff| %.0f, p99.9 %.0f, max %.0f' % (nw, med, np.percentile(dif, 99.9), dif.max()))
    # dropouts: a run of >= 3 consecutive windows of exact silence amid signal
    sil = (rms == 0)
    runs = []
    i = 0
    while i < nw:
        if sil[i]:
            j = i
            while j < nw and sil[j]: j += 1
            if j - i >= 3 and i > 0 and j < nw: runs.append((i * 5, (j - i) * 5))
            i = j
        else: i += 1
    print('dropouts (>=15 ms of exact silence inside the signal):', runs[:20], '(%d)' % len(runs))
    top = np.argsort(dif)[-10:][::-1]
    print('top discontinuities (ms into the dump, max|diff|):', [(int(i * 5), int(dif[i])) for i in top])
