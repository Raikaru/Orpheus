"""p2s.py: EE RAM and the P3 game state out of a PCSX2 savestate (zip, zstd members; needs the zstd CLI) or an Orpheus RAM dump (P4PC_DUMP_RAM).

    python p2s.py STATE.p2s|DUMP.bin ...      one summary line per image: frame counter, calendar day/time, scene, task count

Addresses and offsets come from fields.json (gen_fields.py: the decomp headers), never from numbers typed here.
"""
import struct, subprocess, zipfile, zlib, sys, os, json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oracle_cfg
from oraclefields import Fields

EE = 0x02000000
F = Fields()


def read_member(path, name):
    with zipfile.ZipFile(path) as zf:
        info = zf.getinfo(name)
    with open(path, "rb") as fh:
        fh.seek(info.header_offset)
        h = fh.read(30)
        n, e = struct.unpack("<HH", h[26:30])
        fh.seek(info.header_offset + 30 + n + e)
        raw = fh.read(info.compress_size)
    if info.compress_type == 0:
        return raw
    if info.compress_type == 8:
        return zlib.decompress(raw, -15)
    p = subprocess.run([oracle_cfg.get("zstd"), "-d", "-c", "-q"], input=raw, capture_output=True)
    assert p.returncode == 0, p.stderr
    assert len(p.stdout) == info.file_size
    return p.stdout


class Ram:
    """guest RAM view with the PS2 address base (0x00000000..0x02000000)"""
    def __init__(self, data):
        assert len(data) == EE
        self.d = data

    @classmethod
    def from_state(cls, path):
        return cls(read_member(path, "eeMemory.bin"))

    @classmethod
    def from_dump(cls, path):
        """an Orpheus guest RAM dump (P4PC_DUMP_RAM_AT): 0x00100000..0x02000000 (31 MiB)"""
        with open(path, "rb") as f:
            d = f.read()
        if len(d) == EE - 0x100000:
            d = b"\0" * 0x100000 + d
        return cls(d)

    @classmethod
    def load(cls, path):
        return cls.from_state(path) if path.endswith(".p2s") else cls.from_dump(path)

    def u8(self, a): return self.d[a]
    def u16(self, a): return struct.unpack_from("<H", self.d, a)[0]
    def s16(self, a): return struct.unpack_from("<h", self.d, a)[0]
    def u32(self, a): return struct.unpack_from("<I", self.d, a)[0]
    def s32(self, a): return struct.unpack_from("<i", self.d, a)[0]
    def bytes(self, a, n): return self.d[a:a + n]

    def cstr(self, a, n=0x18):
        b = self.d[a:a + n]
        return b.split(b"\0")[0].decode("latin1")


def tasks(r):
    """names of the kwln tasks in the running and the staged list (KwlnTask.name / .next)"""
    name_off = F.field("KwlnTask", "name")
    nxt = F.field("KwlnTask", "next")["off"]
    out = []
    for head in ("sRunningTaskHead", "sStagedTaskHead"):
        t = r.u32(F.sym(head))
        g = 0
        while t and g < 4096 and 0x100000 <= t < EE:
            out.append(r.cstr(t + name_off["off"], name_off["size"]))
            t = r.u32(t + nxt)
            g += 1
    return out


def summary(r):
    g = F.sym("gGlobalWork")
    d_off, _ = F.locate("DatGlobal", "calendarWork.daysSinceApr5")
    t_off, _ = F.locate("DatGlobal", "calendarWork.time")
    sc = r.u32(F.sym("gMtScene"))   # the pointer: NULL while a scene is torn down (gMtSceneData is the instance it points at)
    scene = None
    if sc:
        scene = (r.u32(sc + F.field("MtScene", "fldMajorId")["off"]) & 0xffff, r.u32(sc + F.field("MtScene", "fldMinorId")["off"]) & 0xffff)
    return {"frame": r.u32(F.sym("gFrameCount")), "days": r.s16(g + d_off), "time": r.u8(g + t_off), "scene": scene, "ntasks": len(tasks(r))}


def model_lists(r):
    """{ModelType: [model ids, newest first]} from sMdlListTails (mdlManager.c: the tail of each type's list, walked by Model.prev): which models the engine holds. A weapon model (type 7) or an
    NPC model that one side has loaded and the other has not shows here."""
    tails = F.sym("sMdlListTails")
    off_type, off_id, off_prev = F.field("Model", "type")["off"], F.field("Model", "id")["off"], F.field("Model", "prev")["off"]
    out = {}
    for t in range(F.const("MODEL_TYPE_MAX")):
        m, ids, g = r.u32(tails + 4 * t), [], 0
        while 0x100000 <= m < EE - 0x400 and g < 512:
            ids.append(r.u16(m + off_id))
            m = r.u32(m + off_prev)
            g += 1
        if ids:
            out[t] = ids
    return out


def heropos(r):
    """(x, y, z, address of the position floats) of the protagonist: gFldUnitsPc[0].mdl -> Model.mat -> RwMatrix.pos; None while no model is loaded"""
    unit = F.sym("gFldUnitsPc")
    mdl = r.u32(unit + F.field("FldUnit", "mdl")["off"])
    if not (0x100000 <= mdl < EE - F.rec("Model")["size"]):
        return None
    a = mdl + F.field("Model", "mat")["off"] + F.field("RwMatrix", "pos")["off"]
    return struct.unpack_from("<fff", r.d, a) + (a,)


def f32bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


if __name__ == "__main__":
    for p in sys.argv[1:]:
        r = Ram.load(p)
        hp = heropos(r)
        print(os.path.basename(p), json.dumps(summary(r)), "hero=(%.1f, %.1f, %.1f) @0x%08x" % hp if hp else "hero=none")
