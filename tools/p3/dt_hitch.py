"""dt_hitch.py TAG...: blank-to-blank interval statistics of local runs (<shots>/local-TAG.out / .lat.csv) split by the 60 Hz mode on/off (docs/p3/FRAMERATE.md)."""
import os, sys, csv, re
import numpy as np
SHOTS = os.environ.get("ORPHEUS_SHOTS", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "orpheus-shots"))
def load(out, lat):
    tog=[]
    for l in open(out, errors='replace'):
        m=re.match(r'p4pc dt: (on|off) at flip (\d+).*host (\d+) ns', l)
        if m: tog.append((m.group(1), int(m.group(3))))
    rows=list(csv.DictReader(open(lat)))
    blank=np.array([int(r['blank_ns']) for r in rows],dtype=np.int64)
    iv=np.diff(blank)/1e6; t=blank[1:]
    state=np.zeros(len(t),dtype=int); cur=0;k=0
    for i,tt in enumerate(t):
        while k<len(tog) and tog[k][1]<=tt: cur=1 if tog[k][0]=='on' else 0; k+=1
        state[i]=cur
    return iv,state,tog,t
for tag in sys.argv[1:]:
    iv,state,tog,t=load(SHOTS + '/local-%s.out'%tag, SHOTS + '/local-%s.lat.csv'%tag)
    on=iv[state==1]; off=iv[state==0]
    # drop the first 40 s (load) from the off statistics: use frames after the first toggle
    first=np.searchsorted(t, tog[0][1]) if tog else 0
    off2=iv[(state==0)&(np.arange(len(iv))>=first)]
    def c(a,x): return int((a>x).sum())
    print('%s: toggles %d | on-mode intervals %d: >29 ms %d (%.1f%%), >45 %d, >60 %d, max %.1f | off-mode after load %d: >45 %d (%.1f%%), >60 %d, >80 %d, max %.1f' % (
        tag, len(tog), len(on), c(on,29), 100*c(on,29)/max(1,len(on)), c(on,45), c(on,60), on.max() if len(on) else 0, len(off2), c(off2,45), 100*c(off2,45)/max(1,len(off2)), c(off2,60), c(off2,80), off2.max() if len(off2) else 0))
