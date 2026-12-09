"""oracle_cfg.py: paths of the retail oracle tools. Nothing game-owned lives in the repository: the ISO, the BIOS, the savestates and the RAM dumps are found through here.

Every setting has three sources, first match wins: the environment variable ORACLE_<NAME> (upper case), the JSON file named by ORACLE_CONFIG (default: oracle.json beside this
file, untracked), then the default below (a layout under ORPHEUS_WORK).

    hook    Izanagi's p4hook (the PCSX2 core with hooks, headless; built from Izanagi's PCSX2 hook, which this repository does not contain)
    work    the working directory: bios/, states/ (retail savestates, 8-10 MB each), out/ (run outputs), dumps/ (Orpheus RAM dumps); all private
    bios    the PS2 BIOS (scph10000.bin)
    iso     the Persona 3 FES disc image (USA)
    decomp  a checkout of the decomp (gen_fields.py reads its headers; default: <repo>/decomp when populated)
    saves   the Orpheus memory-card fixtures (dorm-4-21-evening.save.tar ...)
    zstd    the zstd command (PCSX2 savestates are zip files with zstd members)
    shots   where the Orpheus lrun.sh / rrun.sh put their outputs
"""
import json, os

_WORK = os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work"))

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

DEFAULTS = {
    "hook": r"C:\p4pc-work\pcsx2hook\bin\p4hook.exe",
    "work": os.path.join(_WORK, "lockstep"),
    "bios": None,
    "iso": r"D:\Shin Megami Tensei - Persona 3 FES (USA)\Shin Megami Tensei - Persona 3 FES (USA).iso",
    "decomp": None,
    "saves": os.path.join(_WORK, "orpheus-saves"),
    "zstd": "zstd",
    "shots": os.path.join(_WORK, "orpheus-shots"),
}


def _file_cfg():
    p = os.environ.get("ORACLE_CONFIG") or os.path.join(HERE, "oracle.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def get(name):
    v = os.environ.get("ORACLE_" + name.upper())
    if v:
        return v
    v = _file_cfg().get(name)
    if v:
        return v
    if name == "bios":
        return os.path.join(get("work"), "bios", "scph10000.bin")
    if name == "decomp":
        d = os.path.join(REPO, "decomp")
        if os.path.exists(os.path.join(d, "include", "Main", "g_data.h")):
            return d
        raise SystemExit("decomp checkout not found: %s is empty (git submodule update --init decomp), or set ORACLE_DECOMP" % d)
    return DEFAULTS[name]


def work(*parts):
    """a path under the working directory"""
    return os.path.join(get("work"), *parts)
