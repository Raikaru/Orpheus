#!/usr/bin/env python3
"""dt_scan.py [--files GLOB...] [--csv]: finds the per-update quantities of the Persona 3 decomp that a 60 Hz update mode has to convert (docs/p3/FRAMERATE.md "per-update quantities").

Persona 3 counts everything in updates (one kwlnUpdate = one flip = 1/30 s): a task's frame counters, delays, waits, the animation step, the camera and movement steps, the random generator.
This lists, per source file of the decomp, the lines that look like one of those:

  frame      a field named *frame / *timer / *count / *elapsed / *delay / *wait / *duration / *step / *tick / *age that is incremented or decremented by 1 (`x->f++`, `--x->f`, `x->f += 1`)
  stepf      a float field advanced by a constant or a step (`x->f += 1.0f`, `x->t += step`, `x->f = x->f + c`) in a function that is a task update or draw
  time       gFrameDuration, gFrameCount, gFrameCount2, 1.0f / 30.0f, 0.0333, 33.3, /30, *30, the T0 count
  random     RpRandom / RpRandomMT / datCalcRand / effMiscRand
  speedc     a speed or step constant read per update (names with Speed / Step / Rate / Scale in gFld*, gFldPad*)
  task       kwlnTaskCreate / kwlnTaskInit calls (the task roster candidates)

It is a heuristic census (lines to read, not a proof); `--csv` prints one row per (file, kind, line). The converted ones are listed in config/mirror_fixes.txt as `[60 Hz mode]` rows."""
import re, sys, glob, os, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'decomp', 'src')
FIELDS = r'(frame|frames|timer|count|counter|elapsed|delay|wait|duration|step|steps|tick|ticks|age|phase|time)'
PATTERNS = [
    ('frame', re.compile(r'(->|\.)\w*' + FIELDS + r'\w*\s*(\+\+|--)|(\+\+|--)\s*\w+(->|\.)\w*' + FIELDS + r'|(->|\.)\w*' + FIELDS + r'\w*\s*(\+=|-=)\s*1\s*;', re.I)),
    ('stepf', re.compile(r'(->|\.)\w*' + FIELDS + r'\w*\s*(\+=|-=)\s*(1\.0f|\w*[Ss]tep\w*|\w*[Dd]uration\w*)\s*;', re.I)),
    ('time', re.compile(r'gFrameDuration|gFrameCount2?\b|1\.0f\s*/\s*30|0\.0333|\b33\.3|\bT0_?COUNT|gT0CountVal')),
    ('random', re.compile(r'\bRpRandom\w*\(|\bdatCalcRand\w*\(|\beffMiscRand\w*\(')),
    ('speedc', re.compile(r'\bgFld\w*(Speed|Step|Rate|Scale)\w*|\bgFldPad\w+')),
    ('task', re.compile(r'\bkwlnTask(Create\w*|Init\w*)\s*\(')),
]

def scan(path):
    out = []
    try:
        lines = open(path, encoding='utf-8', errors='replace').read().split('\n')
    except OSError:
        return out
    for n, line in enumerate(lines, 1):
        s = line.strip()
        if not s or s.startswith('//') or s.startswith('*') or s.startswith('/*'):
            continue
        for kind, rx in PATTERNS:
            if rx.search(s):
                out.append((kind, n, s[:150]))
    return out

def main():
    args = sys.argv[1:]
    csv = '--csv' in args
    args = [a for a in args if a != '--csv']
    pats = args or ['Kosaka/**/*.c', 'Kosaka/*.c', 'Graphics/Model/*.c', 'Scene/*.c', 'Kernel/Kwln/*.c', 'Event/*.c', 'h_*.c', 'datCalendar.c', 'Yajima/*.c']
    files = []
    for p in pats:
        files += glob.glob(os.path.join(ROOT, p), recursive=True)
    files = sorted(set(files))
    total = collections.Counter()
    rows = []
    for f in files:
        hits = scan(f)
        rel = os.path.relpath(f, ROOT).replace('\\', '/')
        c = collections.Counter(k for k, _, _ in hits)
        total.update(c)
        for k, n, s in hits:
            rows.append((rel, k, n, s))
        if not csv and hits:
            print('%-44s %s' % (rel, ' '.join('%s=%d' % (k, c[k]) for k in ('frame', 'stepf', 'time', 'random', 'speedc', 'task') if c[k])))
    if csv:
        for r in rows:
            print('%s\t%s\t%d\t%s' % r)
    else:
        print('--- %d files; %s' % (len(files), ' '.join('%s=%d' % (k, total[k]) for k in ('frame', 'stepf', 'time', 'random', 'speedc', 'task'))))

if __name__ == '__main__':
    main()
