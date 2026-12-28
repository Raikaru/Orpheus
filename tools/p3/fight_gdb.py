"""fight_gdb.py OUT ENC [PARTY] [BAG] [FLAGS] [STATUS] [FAR] [MARK] [RECOVER] : writes a gdb script that turns the next fight of a tape into another one, through the game's own creators, the way
CALL_BATTLE does it. For the direct-*.route tapes (docs/EXTRAS.md, Direct commands). An argument left out or "" = as the save has it.
  ENC      encounter id (GameIds/encountIds.h; 0: keep the field's own)
  PARTY    friends, pc ids with commas (their portraits are asked for too)
  BAG      id:count,... (all other items 0)
  FLAGS    n,-n,... set / clear
  STATUS   wheel:pc:bits;... a bad status at the opening of the Nth wheel
  FAR      pc,... too far away at the start; can be called for help
  MARK     pc,... on Direct commands from the first wheel on, as the Tactics menu sets it
  RECOVER  pc,... Regenerate 3 and Invigorate 3 in the last two skill slots, HP 100 and SP 50 at the first wheel; HP and SP are logged at every wheel
The memory in use is logged at every wheel. A swapped party costs about 2 MB (the save's own friends stay loaded): with three heavy ones a story boss can run out of it, with the switch off too.
Linux, 64-bit program built with its symbols: gdb -x OUT --args p3pc ..."""
import sys
out,enc=sys.argv[1],int(sys.argv[2],0); party=[int(x) for x in sys.argv[3].split(',')] if len(sys.argv)>3 and sys.argv[3] else []
bag=[tuple(int(y) for y in x.split(':')) for x in sys.argv[4].split(',')] if len(sys.argv)>4 and sys.argv[4] else []
flg=[int(x) for x in sys.argv[5].split(',')] if len(sys.argv)>5 and sys.argv[5] else []
sta=[tuple(int(y,0) for y in x.split(':')) for x in sys.argv[6].split(';')] if len(sys.argv)>6 and sys.argv[6] else []
mark=[int(x) for x in sys.argv[8].split(',')] if len(sys.argv)>8 and sys.argv[8] else []
reg=[int(x) for x in sys.argv[9].split(',')] if len(sys.argv)>9 and sys.argv[9] else []
far=[int(x) for x in sys.argv[7].split(',')] if len(sys.argv)>7 and sys.argv[7] else []
open(out,'w',newline='\n').write(f'''set pagination off
set breakpoint pending on
python
import gdb,struct
ENC={enc}; PARTY={party}; BAG={bag}; FLG={flg}; STA={sta}; HIT=[0]; FAR={far}; MARK={mark}; REG={reg}
G=0x7ffe00000000
inf=lambda: gdb.selected_inferior()
def ev(s): return int(gdb.parse_and_eval(s)) & 0xffffffff
def on_start():
    p=ev("$rdi"); m=inf()
    def w32(a,v): m.write_memory(G+a,struct.pack("<I",v))
    def w16(a,v): m.write_memory(G+a,struct.pack("<H",v))
    def r16(a): return struct.unpack("<H",bytes(m.read_memory(G+a,2)))[0]
    def r32(a): return struct.unpack("<I",bytes(m.read_memory(G+a,4)))[0]
    print("fight btlStart p=%#x flags=%#x party=%s enc=%#x fld=%d/%d"%(p,r16(p),[hex(r32(p+4+4*i)) for i in range(4)],r32(p+20),r16(p+24),r16(p+26)))
    if PARTY:
        for i in range(3):
            v=ev("((unsigned(*)(unsigned))datUnitCreatePc)(%d)"%PARTY[i]) if i<len(PARTY) else 0
            w32(p+8+4*i,v)
        for i in range(3): w32(p+0x1c+8*i,0)
    if FAR:
        keep=[]; n=0
        for i in range(1,4):
            g=r32(p+4+4*i)
            if not g: continue
            pc=struct.unpack("<H",bytes(m.read_memory(G+r32(g+4)+2,2)))[0]
            if pc in FAR:
                w32(p+0x1c+8*n,g); m.write_memory(G+p+0x20+8*n,struct.pack("<f",2500.0)); w16(g+10,r16(g+10)&~1); n+=1
            else: keep.append(g)
        for i in range(1,4): w32(p+4+4*i,keep[i-1] if i<=len(keep) else 0)
        print("fight far away: %d"%n)
    for i in FLG: ev("((unsigned(*)(int,int))datSetFlag)(%d,%d)"%(abs(i),i>0))
    if BAG:
        for i in range(4001,4223): ev("((unsigned(*)(int,int,int))datSetItemCount)(1,%d,%d)"%(i,dict(BAG).get(i,0)))
    if ENC:
        w32(p+20,ev("((unsigned(*)(unsigned))datUnitCreateEc)(%d)"%ENC))
        t=r32(0x7ce4a8)+ENC*ENCSIZE
        a,b=r16(t+FMAJ),r16(t+FMIN)
        if a or b: w16(p+24,a); w16(p+26,b)
        w16(p,0)
    print("fight now party=%s enc=%#x fld=%d/%d"%([hex(r32(p+4+4*i)) for i in range(4)],r32(p+20),r16(p+24),r16(p+26)))
def on_wheel():
    HIT[0]+=1
    print("fight wheel %d: memory in use %d"%(HIT[0],struct.unpack("<i",bytes(inf().read_memory(G+0x7cdeac,4)))[0]))   # gRwAllocatedBytes
    if HIT[0]==1:
        for pc in MARK:   # as the menu does it: the mark, and Act Freely in the friend's record
            t=ev("((int(*)(int,int))p4direct_chosen)(%d,11)"%pc); ev("((unsigned(*)(int,int))datSetAiTactic)(%d,%d)"%(pc,t)); print("fight mark pc %d -> %d"%(pc,t))
    for pc in REG:
        if HIT[0]==1:
            a=int(gdb.parse_and_eval("((unsigned long(*)(unsigned long))datCalcGetUnitSkills)(((unsigned long(*)(int))datGetUnit)(%d))"%pc))
            print("fight skills of pc %d at %#x: %s"%(pc,a,struct.unpack("<8H",bytes(inf().read_memory(a,16)))))
            inf().write_memory(a+12,struct.pack("<HH",0x225,0x228)); ev("((unsigned(*)(int,int))datSetHp)(%d,100)"%pc); ev("((unsigned(*)(int,int))datSetSp)(%d,50)"%pc)
        print("fight wheel %d: pc %d hp %d sp %d"%(HIT[0],pc,ev("((unsigned(*)(int))datGetHp)(%d)"%pc)&0xffff,ev("((unsigned(*)(int))datGetSp)(%d)"%pc)&0xffff))
    for h,pc,b in STA:
        if h==HIT[0]:
            ev("((unsigned(*)(int,unsigned))datSetBadStatus)(%d,%d)"%(pc,b)); print("fight wheel %d: status %#x on pc %d"%(h,b,pc))
def on_panels():
    if PARTY:
        for i in range(3): ev("((unsigned(*)(int,int))datSetPartyId)(%d,%d)"%(i,PARTY[i] if i<len(PARTY) else 0))
        print("fight the panels' party: %s"%PARTY)
end
break btlStart
commands 1
silent
python on_start()
continue
end
break btlActionInitStateCommand
commands 2
silent
python on_wheel()
continue
end
break bpResRequestPanelArchive
commands 3
silent
python on_panels()
continue
end
run
bt 20
'''.replace('ENCSIZE','28').replace('FMAJ','0x12').replace('FMIN','0x14'))
