#!/usr/bin/env python3
"""saveimport.py: community PS2 save containers -> Orpheus memory-card fixture tars (Persona 3 FES, BASLUS-21621).

  saveimport.py info FILE...                 list the saves inside each container and check what the game checks
  saveimport.py convert FILE... -o OUTDIR    write one fixture tar per save: OUTDIR/<tag>.save.tar
  saveimport.py selftest                     encode -> decode round trips of every container (no game data needed)

A fixture is the tar `./mc0/BASLUS-21621Save0/{BASLUS-21621Save0,icon.sys,icon.ico}` that rrun.sh / lrun.sh --save-in take
(<saves>/README.txt; tools/p3/oracle/runhook.py stages the same tar as a PCSX2 folder card). Fixtures and the
downloaded saves are game data: they stay under <saves> and <<<<community-saves>>>>, never in a repo.

Containers (detected by content, not by name; zips, folders, fixture tars and a stack of them are unwrapped):
  .psv  PS3 / Apollo PS2 export          .psu  uLaunchELF / mymc EMS export      .max  Action Replay MAX (LZARI)
  .cbs  CodeBreaker (RC4 + zlib)         .sps .xps  SharkPort / X-Port          .ps2 .vm2 .bin  8 MiB card image, with or without ECC
  .vme  PS3 "PS2 Classics" card (SCEVMC0.VME: AES-128-CBC over a card image with ECC + a 16 KiB hash tail): needs the VMC key
        (--vme-key HEX or P3_VME_KEY or P3_VME_KEY_FILE): it is a console key, so it is NOT in this repo (apollo-ps3 source/ps2classic.c
        names it ps2_key_cex_vmc; the cipher is stock AES, python `cryptography` or the openssl CLI does it).

What is checked (the game's own checks, decomp src/Main/g_data_2.c datBuildSaveImage writer / datVerifySaveImage verify, src/mc.c):
  * the file starts with the u32 save type (3), then the 0x34-byte slot header whose u16 at +0x32 is the byte sum of the first 0x32 bytes
    (the LOAD GAME list zeroes a record whose sum is wrong: h_memcard.c H_Memcard_StepSlotScan),
  * then (id u32, size u32, data) records up to id 0x2000 (1 byte: the byte sum of everything between the header and that record), then id -1,
  * size >= 0x1000 + 4.
Pure standard library except the optional AES for .vme. Format sources (all re-implemented here, small):
  PSU/MAX/CBS/SPS/XPS/card framing: Ross Ridge's mymc ps2save.py / ps2mc docs (public domain, github.com/ps2dev/mymc), the CBS RC4 state table
  (a file-format constant, not a password) and the LZARI decoder of Haruhiko Okumura (1989, public domain; the same ports as
  engine/src/platform/memcard/import_max.c, import_cbs.c, import_parse.c, import_card.c in this repo), PSV: psdevwiki.com/ps3/PS2_Savedata and
  bucanero/psv-save-converter (the PS3 signature is not checked: a PSV is plain PS2 data).
"""
import hashlib
import io
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import zipfile
import zlib

GAME = "BASLUS-21621"
SAVE_TYPE = 3
MAX_BYTES = 8 << 20


class SaveError(Exception):
    pass


# ----------------------------------------------------------------------------------------------------------------------
# The archive model: one PS2 save directory
# ----------------------------------------------------------------------------------------------------------------------
class Archive:
    """One save directory: its name, files [(name, bytes)] in order, and where it came from."""

    def __init__(self, name, files, origin="", created=None, modified=None):
        self.name = name
        self.files = list(files)
        self.origin = origin
        self.created = created
        self.modified = modified

    def get(self, name):
        for n, d in self.files:
            if n == name:
                return d
        return None

    def __repr__(self):
        return "Archive(%r, %s)" % (self.name, [(n, len(d)) for n, d in self.files])


def u16(b, o=0):
    return struct.unpack_from("<H", b, o)[0]


def u32(b, o=0):
    return struct.unpack_from("<I", b, o)[0]


def cstr(b):
    i = b.find(b"\0")
    return (b if i < 0 else b[:i]).decode("latin-1")


def _safe_name(n):
    if not n or n in (".", "..") or n[-1] in ". " or len(n) > 32:
        raise SaveError("bad file name %r" % n)
    if any(ord(c) < 32 or ord(c) > 126 or c in '<>:"/\\|?*' for c in n):
        raise SaveError("bad file name %r" % n)
    return n


def _mkarchive(name, entries, origin, created=None, modified=None):
    names = set()
    files = []
    total = 0
    for n, d in entries:
        _safe_name(n)
        if n.lower() in names:
            raise SaveError("duplicate file name %r" % n)
        names.add(n.lower())
        total += len(d)
        if total > MAX_BYTES:
            raise SaveError("save is over 8 MiB")
        files.append((n, bytes(d)))
    return Archive(_safe_name(name), files, origin, created, modified)


# ----------------------------------------------------------------------------------------------------------------------
# PSV (PS3 PS2 export)
# ----------------------------------------------------------------------------------------------------------------------
def decode_psv(b, origin=""):
    if len(b) < 160 or b[:4] != b"\0VSP" or u32(b, 4) != 0 or u32(b, 0x38) != 0x2C or u32(b, 0x3C) != 2:
        raise SaveError("not a PS2 PSV (header)")
    count = u32(b, 0x64)
    table = 0x80 + 0x20 + count * 0x3C  # 0xA0 + count * 60
    if not 0 < count <= 64 or table > len(b) or (u32(b, 0x7C) & 0x30) != 0x20:
        raise SaveError("bad PSV directory table")
    dname = cstr(b[0x80:0xA0])
    entries = []
    for i in range(count):
        p = 0xA0 + i * 60
        size, mode, name, off = u32(b, p + 16), u32(b, p + 20), cstr(b[p + 24:p + 56]), u32(b, p + 56)
        if (mode & 0x30) != 0x10 or off < table or off + size > len(b):
            raise SaveError("bad PSV file extent %r" % name)
        entries.append((name, b[off:off + size]))
    return [_mkarchive(dname, entries, origin, b[0x68:0x70], b[0x70:0x78])]


def encode_psv(arc):
    """Unsigned PSV (the signature at 0x08/0x1C is zero: Apollo or the PS3 resign it; this tool only needs it for the self test)."""
    count = len(arc.files)
    table = 0xA0 + count * 60
    off = table
    body = b""
    ent = b""
    for n, d in arc.files:
        ent += bytes(16) + struct.pack("<II", len(d), 0x8497) + n.encode().ljust(32, b"\0") + struct.pack("<I", off)
        off += len(d)
        body += d
    h = bytearray(0xA0)
    h[0:4] = b"\0VSP"
    struct.pack_into("<II", h, 0x38, 0x2C, 2)
    struct.pack_into("<I", h, 0x64, count)
    struct.pack_into("<II", h, 0x7C - 4, 0, 0x8427)  # +0x78: unknown, +0x7C: directory mode
    h[0x80:0xA0] = arc.name.encode().ljust(32, b"\0")
    return bytes(h) + ent + body


# ----------------------------------------------------------------------------------------------------------------------
# PSU (EMS / uLaunchELF / mymc export)
# ----------------------------------------------------------------------------------------------------------------------
def decode_psu(b, origin=""):
    if len(b) < 1536 or (u32(b, 0) & 0x30) != 0x20 or (u32(b, 512) & 0x30) != 0x20 or (u32(b, 1024) & 0x30) != 0x20 \
            or b[576:578] != b".\0" or b[1088:1091] != b"..\0":
        raise SaveError("not a PSU")
    count = u32(b, 4)
    if not 3 <= count <= 66:
        raise SaveError("bad PSU entry count")
    off = 1536
    entries = []
    for _ in range(count - 2):
        if off + 512 > len(b):
            raise SaveError("truncated PSU header")
        p = b[off:off + 512]
        size = u32(p, 4)
        off += 512
        padded = (size + 1023) & ~1023
        if (u32(p, 0) & 0x30) != 0x10 or off + padded > len(b):
            raise SaveError("truncated PSU file")
        entries.append((cstr(p[64:96]), b[off:off + size]))
        off += padded
    if off != len(b):
        raise SaveError("trailing PSU data")
    return [_mkarchive(cstr(b[64:96]), entries, origin, b[8:16], b[24:32])]


def _tod(t=0):
    return struct.pack("<BBBBBBH", 0, 0, 0, 12, 1, 1, 2009)


def _psu_header(mode, size, name):
    return struct.pack("<II", mode, size) + _tod() + struct.pack("<II", 0, 0) + _tod() + bytes(32) + name.encode().ljust(448, b"\0")


def encode_psu(arc):
    out = _psu_header(0x8427, len(arc.files) + 2, arc.name) + _psu_header(0x8427, 0, ".") + _psu_header(0x8427, 0, "..")
    for n, d in arc.files:
        out += _psu_header(0x8497, len(d), n) + d + bytes(-len(d) % 1024)
    return out


# ----------------------------------------------------------------------------------------------------------------------
# CBS (CodeBreaker)
# ----------------------------------------------------------------------------------------------------------------------
_CBS_S = bytes([
    0x5f, 0x1f, 0x85, 0x6f, 0x31, 0xaa, 0x3b, 0x18, 0x21, 0xb9, 0xce, 0x1c, 0x07, 0x4c, 0x9c, 0xb4,
    0x81, 0xb8, 0xef, 0x98, 0x59, 0xae, 0xf9, 0x26, 0xe3, 0x80, 0xa3, 0x29, 0x2d, 0x73, 0x51, 0x62,
    0x7c, 0x64, 0x46, 0xf4, 0x34, 0x1a, 0xf6, 0xe1, 0xba, 0x3a, 0x0d, 0x82, 0x79, 0x0a, 0x5c, 0x16,
    0x71, 0x49, 0x8e, 0xac, 0x8c, 0x9f, 0x35, 0x19, 0x45, 0x94, 0x3f, 0x56, 0x0c, 0x91, 0x00, 0x0b,
    0xd7, 0xb0, 0xdd, 0x39, 0x66, 0xa1, 0x76, 0x52, 0x13, 0x57, 0xf3, 0xbb, 0x4e, 0xe5, 0xdc, 0xf0,
    0x65, 0x84, 0xb2, 0xd6, 0xdf, 0x15, 0x3c, 0x63, 0x1d, 0x89, 0x14, 0xbd, 0xd2, 0x36, 0xfe, 0xb1,
    0xca, 0x8b, 0xa4, 0xc6, 0x9e, 0x67, 0x47, 0x37, 0x42, 0x6d, 0x6a, 0x03, 0x92, 0x70, 0x05, 0x7d,
    0x96, 0x2f, 0x40, 0x90, 0xc4, 0xf1, 0x3e, 0x3d, 0x01, 0xf7, 0x68, 0x1e, 0xc3, 0xfc, 0x72, 0xb5,
    0x54, 0xcf, 0xe7, 0x41, 0xe4, 0x4d, 0x83, 0x55, 0x12, 0x22, 0x09, 0x78, 0xfa, 0xde, 0xa7, 0x06,
    0x08, 0x23, 0xbf, 0x0f, 0xcc, 0xc1, 0x97, 0x61, 0xc5, 0x4a, 0xe6, 0xa0, 0x11, 0xc2, 0xea, 0x74,
    0x02, 0x87, 0xd5, 0xd1, 0x9d, 0xb7, 0x7e, 0x38, 0x60, 0x53, 0x95, 0x8d, 0x25, 0x77, 0x10, 0x5e,
    0x9b, 0x7f, 0xd8, 0x6e, 0xda, 0xa2, 0x2e, 0x20, 0x4f, 0xcd, 0x8f, 0xcb, 0xbe, 0x5a, 0xe0, 0xed,
    0x2c, 0x9a, 0xd4, 0xe2, 0xaf, 0xd0, 0xa9, 0xe8, 0xad, 0x7a, 0xbc, 0xa8, 0xf2, 0xee, 0xeb, 0xf5,
    0xa6, 0x99, 0x28, 0x24, 0x6c, 0x2b, 0x75, 0x5d, 0xf8, 0xd3, 0x86, 0x17, 0xfb, 0xc0, 0x7b, 0xb3,
    0x58, 0xdb, 0xc7, 0x4b, 0xff, 0x04, 0x50, 0xe9, 0x88, 0x69, 0xc9, 0x2a, 0xab, 0xfd, 0x5b, 0x1b,
    0x8a, 0xd9, 0xec, 0x27, 0x44, 0x0e, 0x33, 0xc8, 0x6b, 0x93, 0x32, 0x48, 0xb6, 0x30, 0x43, 0xa5,
])
assert len(_CBS_S) == 256 and len(set(_CBS_S)) == 256


def _cbs_crypt(data):
    """The CodeBreaker stream cipher: RC4's output stage over a fixed initial permutation (an involution)."""
    s = bytearray(_CBS_S)
    i = j = 0
    out = bytearray(data)
    for n in range(len(out)):
        i = (i + 1) & 255
        j = (j + s[i]) & 255
        s[i], s[j] = s[j], s[i]
        out[n] ^= s[(s[i] + s[j]) & 255]
    return bytes(out)


def decode_cbs(b, origin=""):
    if len(b) < 124 or b[:4] != b"CFU\0":
        raise SaveError("not a CBS")
    hdr, expanded, comp = u32(b, 8), u32(b, 12), u32(b, 16)
    if hdr < 124 or hdr > len(b) or comp not in (len(b) - hdr, len(b)):
        raise SaveError("bad CBS sizes")
    try:
        body = zlib.decompress(_cbs_crypt(b[hdr:]))
    except zlib.error as e:
        raise SaveError("CBS zlib: %s" % e)
    if len(body) != expanded:
        raise SaveError("CBS size mismatch")
    entries = []
    pos = 0
    while pos < len(body):
        if len(body) - pos < 64:
            raise SaveError("truncated CBS record")
        size, mode = u32(body, pos + 16), u16(body, pos + 20)
        if (mode & 0x30) != 0x10 or size > len(body) - pos - 64:
            raise SaveError("bad CBS record")
        entries.append((cstr(body[pos + 32:pos + 64]), body[pos + 64:pos + 64 + size]))
        pos += 64 + size
    return [_mkarchive(cstr(b[20:52]), entries, origin, b[52:60], b[60:68])]


def encode_cbs(arc):
    body = b"".join(bytes(16) + struct.pack("<IH", len(d), 0x8497) + bytes(10) + n.encode().ljust(32, b"\0") + d for n, d in arc.files)
    comp = _cbs_crypt(zlib.compress(body))
    h = bytearray(0x128)
    h[0:4] = b"CFU\0"
    struct.pack_into("<III", h, 8, len(h), len(body), len(comp) + len(h))
    h[20:52] = arc.name.encode().ljust(32, b"\0")
    return bytes(h) + comp


# ----------------------------------------------------------------------------------------------------------------------
# MAX (Action Replay MAX Drive): CRC32 (with the CRC field zeroed) + LZARI
# ----------------------------------------------------------------------------------------------------------------------
def _max_crc(b):
    c = zlib.crc32(b[:12])
    c = zlib.crc32(b"\0\0\0\0", c)
    return zlib.crc32(b[16:], c) & 0xFFFFFFFF


class _Lzari:
    """Okumura's LZARI decoder (public domain, 1989): N=4096 ring, F=60 lookahead, THRESHOLD=2, 314 symbols."""
    N, F, CHARS = 4096, 60, 314
    Q1, Q2, Q3, Q4 = 1 << 15, 1 << 16, 3 << 15, 1 << 17

    def __init__(self, data):
        self.data, self.pos, self.mask, self.byte, self.tail = data, 0, 0, 0, 0
        n, c = self.N, self.CHARS
        self.sym_freq = [0] * (c + 1)
        self.sym_cum = [0] * (c + 2)
        self.sym_to_char = [0] * (c + 1)
        self.position_cum = [0] * (n + 2)
        for i in range(c, 0, -1):
            self.sym_to_char[i] = i - 1
            self.sym_freq[i] = 1
            self.sym_cum[i - 1] = self.sym_cum[i] + 1
        self.sym_freq[0] = 0
        for i in range(n, 0, -1):
            self.position_cum[i - 1] = self.position_cum[i] + 10000 // (i + 200)
        self.low, self.high, self.value = 0, self.Q4, 0
        for _ in range(17):
            self.value = self.value * 2 + self.bit()

    def bit(self):
        if self.mask == 0:
            if self.pos == len(self.data):
                self.tail += 1
                if self.tail > 16:
                    raise SaveError("MAX: LZARI stream ends early")
                return 0
            self.byte = self.data[self.pos]
            self.pos += 1
            self.mask = 128
        r = 1 if self.byte & self.mask else 0
        self.mask >>= 1
        return r

    def _update(self, sym):
        f, cum, s2c = self.sym_freq, self.sym_cum, self.sym_to_char
        if cum[0] >= self.Q1 - 1:
            s = 0
            for i in range(self.CHARS, 0, -1):
                cum[i] = s
                f[i] = (f[i] + 1) // 2
                s += f[i]
            cum[0] = s
        i = sym
        while f[i] == f[i - 1]:
            i -= 1
        if i < sym:
            s2c[i], s2c[sym] = s2c[sym], s2c[i]
        f[i] += 1
        while i > 0:
            i -= 1
            cum[i] += 1

    def _interval(self, cum, count):
        rng = self.high - self.low
        if not self.low <= self.value < self.high:
            raise SaveError("MAX: LZARI arithmetic state")
        scaled = ((self.value - self.low + 1) * cum[0] - 1) // rng
        lo, hi = 1, count
        while lo < hi:
            mid = (lo + hi) // 2
            if cum[mid] > scaled:
                lo = mid + 1
            else:
                hi = mid
        self.high = self.low + rng * cum[lo - 1] // cum[0]
        self.low += rng * cum[lo] // cum[0]
        while True:
            if self.low >= self.Q2:
                self.value -= self.Q2
                self.low -= self.Q2
                self.high -= self.Q2
            elif self.low >= self.Q1 and self.high <= self.Q3:
                self.value -= self.Q1
                self.low -= self.Q1
                self.high -= self.Q1
            elif self.high > self.Q2:
                break
            self.low *= 2
            self.high *= 2
            self.value = self.value * 2 + self.bit()
        return lo

    def decode(self, length):
        n = self.N
        out = bytearray()
        text = bytearray(b" " * (n - self.F)) + bytearray(self.F)
        r = n - self.F
        while len(out) < length:
            sym = self._interval(self.sym_cum, self.CHARS)
            ch = self.sym_to_char[sym]
            self._update(sym)
            if ch < 256:
                out.append(ch)
                text[r] = ch
                r = (r + 1) & (n - 1)
            else:
                pos = self._interval(self.position_cum, n) - 1
                run = ch - 255 + 2
                if run > length - len(out):
                    raise SaveError("MAX: LZARI run past the end")
                i = (r - pos - 1) & (n - 1)
                for k in range(run):
                    c = text[(i + k) & (n - 1)]
                    out.append(c)
                    text[r] = c
                    r = (r + 1) & (n - 1)
        return bytes(out)


def decode_max(b, origin=""):
    if len(b) < 92 or b[:12] != b"Ps2PowerSave":
        raise SaveError("not a MAX")
    count, comp, length = u32(b, 84), u32(b, 80), u32(b, 88)
    if not 0 < count <= 64 or not 0 < length <= MAX_BYTES + count * 64:
        raise SaveError("bad MAX header")
    if comp not in (len(b) - 88, len(b) - 92, length):
        raise SaveError("bad MAX compressed size")
    if _max_crc(b) != u32(b, 12):
        raise SaveError("MAX CRC32 mismatch")
    d = _Lzari(b[92:]).decode(length)
    off = 0
    entries = []
    for i in range(count):
        if length - off < 36:
            raise SaveError("truncated MAX entry")
        size, name = u32(d, off), cstr(d[off + 4:off + 36])
        off += 36
        if size > length - off:
            raise SaveError("MAX entry past the end")
        entries.append((name, d[off:off + size]))
        off += size
        pad = (16 - ((off + 8) & 15)) & 15
        if pad > length - off:
            if i + 1 != count or off != length:
                raise SaveError("bad MAX padding")
        else:
            off += pad
    if off != length:
        raise SaveError("MAX trailing data")
    return [_mkarchive(cstr(b[16:48]), entries, origin)]


# ----------------------------------------------------------------------------------------------------------------------
# SharkPort / X-Port
# ----------------------------------------------------------------------------------------------------------------------
def _shark_sum(b):
    h = 0
    for i, c in enumerate(b):
        h = (h + (c << (h % 24))) & 0xFFFFFFFF
    return h


def decode_xps(b, origin=""):
    if len(b) < 25 or b[:17] != b"\x0d\0\0\0SharkPortSave" or u32(b, 17) != 0:
        raise SaveError("not a SharkPort/X-Port save")
    off = 21
    for _ in range(3):  # title, date, comment: u32 length + text
        n = u32(b, off)
        off += 4 + n
    body_len = u32(b, off)
    off += 4
    body = off
    if body + body_len + 4 != len(b) or _shark_sum(b[body:body + body_len]) != u32(b, len(b) - 4):
        raise SaveError("SharkPort checksum or length mismatch")
    count, hdr = u32(b, off + 66), u16(b, off)
    if not 3 <= count <= 66 or hdr < 98 or (b[off + 79] & 0x30) != 0x20:
        raise SaveError("bad SharkPort directory")
    dname = cstr(b[off + 2:off + 66])
    created, modified = b[off + 82:off + 90], b[off + 90:off + 98]
    off += hdr
    entries = []
    for _ in range(count - 2):
        p = b[off:off + 98]
        h, size = u16(p, 0), u32(p, 66)
        if h < 98 or (p[79] & 0x30) != 0x10:
            raise SaveError("bad SharkPort file header")
        name = cstr(p[2:66])
        off += h
        if off + size > len(b) - 4:
            raise SaveError("truncated SharkPort file")
        entries.append((name, b[off:off + size]))
        off += size
    if off != len(b) - 4:
        raise SaveError("trailing SharkPort data")
    return [_mkarchive(dname, entries, origin, created, modified)]


def encode_xps(arc):
    def hdr(mode, size, name, count=0):
        h = bytearray(98)
        struct.pack_into("<H", h, 0, 98)
        h[2:66] = name.encode().ljust(64, b"\0")
        struct.pack_into("<I", h, 66, size if not count else count)
        h[79] = mode
        return bytes(h)

    body = hdr(0x27, 0, arc.name, len(arc.files) + 2)  # the "." and ".." entries are counted but not stored
    for n, d in arc.files:
        body += hdr(0x97, len(d), n) + d
    pre = b"\x0d\0\0\0SharkPortSave" + struct.pack("<I", 0)
    for t in (b"title", b"2009", b""):
        pre += struct.pack("<I", len(t)) + t
    return pre + struct.pack("<I", len(body)) + body + struct.pack("<I", _shark_sum(body))


# ----------------------------------------------------------------------------------------------------------------------
# PS2 memory card images (.ps2 / .vm2 / .bin, 8 MiB with or without the 16-byte ECC spare) and PS3 .VME
# ----------------------------------------------------------------------------------------------------------------------
def _parity(x):
    x ^= x >> 4
    x ^= x >> 2
    x ^= x >> 1
    return x & 1


def _ecc3(chunk):
    cp, l0, l1 = 0x77, 127, 127
    masks = (0x55, 0x33, 0x0F, 0, 0xAA, 0xCC, 0xF0)
    for i, c in enumerate(chunk):
        for j, m in enumerate(masks):
            cp ^= _parity(c & m) << j
        if _parity(c):
            l0 ^= ~i & 0xFFFFFFFF
            l1 ^= i
    return bytes((cp, l0 & 127, l1 & 127))


def card_strip_ecc(b, check=True):
    """528-byte pages (512 + 12 ECC + 4 pad) -> 512-byte pages; erased (all 0xFF) pages are accepted as they are. The ECC is checked from the first allocatable page on:
    the superblock area before it holds cluster-sized bookkeeping (PCSX2 writes its own words into page 1) whose spare bytes are not an ECC; a damaged FAT shows as a bad chain."""
    if len(b) == 8 << 20:
        return bytes(b)
    if len(b) not in (8650752, 8650752 + 16384):
        raise SaveError("not an 8 MiB card image (%d bytes)" % len(b))
    first_checked = 2 * u32(b, 0x34) if b[:28] == b"Sony PS2 Memory Card Format " else 0
    out = bytearray()
    for i in range(16384):
        p = b[i * 528:(i + 1) * 528]
        if check and i >= first_checked and p != b"\xff" * 528:
            for j in range(4):
                if _ecc3(p[j * 128:(j + 1) * 128]) != p[512 + j * 3:512 + j * 3 + 3]:
                    raise SaveError("card page %d ECC mismatch" % i)
        out += p[:512]
    return bytes(out)


def card_add_ecc(raw):
    """512-byte pages -> 528-byte pages with the 3-byte Hamming code of each 128-byte quarter (12 bytes) and 4 bytes of zero."""
    out = bytearray()
    for i in range(len(raw) // 512):
        p = raw[i * 512:(i + 1) * 512]
        out += p + b"".join(_ecc3(p[j * 128:(j + 1) * 128]) for j in range(4)) + bytes(4)
    return bytes(out)


def decode_card(b, origin="", prefix=None, check_ecc=True):
    raw = card_strip_ecc(b, check_ecc)
    if raw[:28] != b"Sony PS2 Memory Card Format " or u16(raw, 0x28) != 512 or u16(raw, 0x2A) != 2 or u32(raw, 0x30) != 8192:
        raise SaveError("bad card geometry")
    alloc, end, root = u32(raw, 0x34), u32(raw, 0x38), u32(raw, 0x3C)
    ifc = [u32(raw, 0x50 + 4 * i) for i in range(32)]
    if alloc >= 8192 or end > 8192 - alloc or not end:
        raise SaveError("bad card allocation range")

    def cl(n):
        if n >= 8192:
            raise SaveError("cluster %d out of range" % n)
        return raw[n * 1024:(n + 1) * 1024]

    def fat(n):
        ind = cl(ifc[(n // 256) // 256])
        tab = cl(u32(ind, ((n // 256) % 256) * 4))
        return u32(tab, (n % 256) * 4)

    def chain(start):
        out, seen, n = bytearray(), set(), start
        while True:
            if n >= end or n in seen:
                raise SaveError("bad FAT chain")
            seen.add(n)
            nxt = fat(n)
            if not nxt & 0x80000000:
                raise SaveError("free cluster in a FAT chain")
            out += cl(alloc + n)
            if nxt == 0xFFFFFFFF:
                return bytes(out)
            n = nxt & 0x7FFFFFFF

    rootdir = chain(root)
    arcs = []
    seen_dirs = set()
    for i in range(u32(rootdir, 4)):
        d = rootdir[i * 512:(i + 1) * 512]
        if (u32(d, 0) & 0x8020) != 0x8020:
            continue
        name = cstr(d[64:96])
        if name in (".", "..") or (prefix and not name.startswith(prefix)):
            continue
        if (name, u32(d, 16)) in seen_dirs:  # the PS3 .VME writer lists some entries twice (same name, same first cluster)
            continue
        seen_dirs.add((name, u32(d, 16)))
        sub = chain(u32(d, 16))
        entries = []
        seen_files = set()
        for j in range(u32(d, 4)):
            p = sub[j * 512:(j + 1) * 512]
            if not u32(p, 0) & 0x8000 or cstr(p[64:96]) in (".", ".."):
                continue
            if (u32(p, 0) & 0x30) != 0x10:
                raise SaveError("card entry %r is not a file" % cstr(p[64:96]))
            if (cstr(p[64:96]), u32(p, 16), u32(p, 4)) in seen_files:
                continue
            seen_files.add((cstr(p[64:96]), u32(p, 16), u32(p, 4)))
            size = u32(p, 4)
            data = chain(u32(p, 16))[:size] if size else b""
            if len(data) != size:
                raise SaveError("short FAT chain")
            entries.append((cstr(p[64:96]), data))
        arcs.append(_mkarchive(name, entries, origin, d[8:16], d[24:32]))
    return arcs


def vme_key(arg=None):
    k = arg or os.environ.get("P3_VME_KEY")
    if not k and os.environ.get("P3_VME_KEY_FILE"):
        k = open(os.environ["P3_VME_KEY_FILE"]).read()
    if not k:
        raise SaveError("a .VME card is AES-encrypted: give the 16-byte PS2 Classics VMC key as --vme-key HEX / P3_VME_KEY / P3_VME_KEY_FILE "
                        "(a console key: not kept in this repo)")
    k = re.sub(r"[^0-9a-fA-F]", "", k)
    if len(k) != 32:
        raise SaveError("the VME key is 16 bytes (32 hex digits)")
    return bytes.fromhex(k)


def _aes_ecb_decrypt(key, data):
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        d = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
        return d.update(data) + d.finalize()
    except ImportError:
        pass
    exe = shutil.which("openssl")
    if not exe:
        raise SaveError("AES needs python 'cryptography' or the openssl CLI")
    r = subprocess.run([exe, "enc", "-d", "-aes-128-ecb", "-K", key.hex(), "-nopad"], input=data, capture_output=True)
    if r.returncode:
        raise SaveError("openssl: %s" % r.stderr.decode(errors="replace"))
    return r.stdout


VME_SEGMENT = 0x4000


def _vme_decrypt(key, data):
    """AES-128-CBC with IV 0, restarted for every 0x4000-byte segment (apollo-ps3 ps2_crypt_vmc: the IV is re-copied per call, so a whole-file CBC
    chain garbles the first 16 bytes of every segment). CBC decrypt = ECB decrypt xor the previous ciphertext block (zero at a segment start)."""
    if len(data) % VME_SEGMENT:
        raise SaveError("VME size is not a multiple of 0x4000")
    ecb = _aes_ecb_decrypt(key, data)
    prev = bytearray(len(data))
    prev[16:] = data[:-16]
    for o in range(0, len(data), VME_SEGMENT):
        prev[o:o + 16] = bytes(16)
    n = len(data)
    return (int.from_bytes(ecb, "big") ^ int.from_bytes(prev, "big")).to_bytes(n, "big")


def decode_vme(b, origin="", key=None):
    if len(b) != 8650752 + 16384:
        raise SaveError("not a PS2 Classics VME (%d bytes)" % len(b))
    plain = _vme_decrypt(vme_key(key), b)
    if plain[:28] != b"Sony PS2 Memory Card Format ":
        raise SaveError("VME did not decrypt to a memory card (wrong key?)")
    return decode_card(plain[:8650752], origin)  # the last 0x4000 bytes are the PS3's hash segment


# ----------------------------------------------------------------------------------------------------------------------
# One entry point: bytes / path -> [Archive]
# ----------------------------------------------------------------------------------------------------------------------
def decode(b, origin="", vme_key_hex=None):
    """Detect the container by content and return its save directories. Zips and tars are unwrapped (their members are decoded in turn)."""
    if b[:4] == b"\0VSP":
        return decode_psv(b, origin)
    if b[:12] == b"Ps2PowerSave":
        return decode_max(b, origin)
    if b[:4] == b"CFU\0":
        return decode_cbs(b, origin)
    if b[:17] == b"\x0d\0\0\0SharkPortSave":
        return decode_xps(b, origin)
    if b[:28] == b"Sony PS2 Memory Card Format ":
        return decode_card(b, origin)
    if len(b) in (8650752, 8650752 + 16384) and b[:28] != b"Sony PS2 Memory Card Format ":
        if len(b) == 8650752 + 16384:
            return decode_vme(b, origin, vme_key_hex)  # a PS2 Classics card: everything is encrypted
        return decode_card(b, origin)
    if b[:2] == b"PK":
        out = []
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            for i in z.infolist():
                if i.is_dir() or "__MACOSX" in i.filename or os.path.basename(i.filename) in (".DS_Store", "ICON0.PNG", "PARAM.SFO"):
                    continue
                if i.filename.upper().endswith("SCEVMC1.VME"):
                    continue  # the second card of a PS2 Classics title: slot 2 of the user's card, empty or a copy
                out += decode(z.read(i), origin + "!" + i.filename, vme_key_hex)
        return out
    if len(b) > 512 and b[257:262] == b"ustar":
        return decode_tar(b, origin)
    return decode_psu(b, origin)


def decode_tar(b, origin=""):
    """An Orpheus fixture tar: ./mc0/<dir>/<files> -> one Archive per directory."""
    dirs = {}
    with tarfile.open(fileobj=io.BytesIO(b)) as t:
        for m in t.getmembers():
            p = m.name.lstrip("./").split("/")
            if m.isfile() and len(p) == 3 and p[0] == "mc0":
                dirs.setdefault(p[1], []).append((p[2], t.extractfile(m).read()))
    return [_mkarchive(n, f, origin) for n, f in sorted(dirs.items())]


def decode_path(path, vme_key_hex=None):
    if os.path.isdir(path):
        out = []
        for root, dnames, fnames in os.walk(path):
            if any(f for f in fnames if not f.startswith(".")) and re.match(r"^[A-Z]{4,6}-\d{5}", os.path.basename(root)):
                out.append(_mkarchive(os.path.basename(root), [(f, open(os.path.join(root, f), "rb").read()) for f in sorted(fnames)
                                                              if not f.startswith(("_pcsx2", ".p4"))], root))
        return out
    return decode(open(path, "rb").read(), path, vme_key_hex)


# ----------------------------------------------------------------------------------------------------------------------
# The Persona 3 save image
# ----------------------------------------------------------------------------------------------------------------------
class P3Image:
    """A BASLUS-21621 save image: u32 type, 0x34 slot header, records (id, size, data) ... 0x2000 checksum, -1."""

    def __init__(self, data):
        self.data = data
        self.errors = []
        self.records = []
        self.type = u32(data, 0) if len(data) >= 4 else None
        self.days = self.time = self.play_frames = self.level = self.mode = self.persona = 0
        self.firstName = self.secondName = ""
        self.fld_major = self.fld_minor = 0
        self.parse()

    def parse(self):
        d, e = self.data, self.errors
        if len(d) < 0x38 + 8:
            e.append("too short (%d bytes)" % len(d))
            return
        if self.type not in (1, 2, 3):
            e.append("save type word %s" % self.type)
        h = d[4:0x38]
        self.days, self.time = struct.unpack_from("<hh", h, 0)
        self.play_frames, = struct.unpack_from("<I", h, 4)
        self.level, self.mode, self.persona = h[8], h[9], h[10]
        self.firstName, self.secondName = cstr(h[0x0C:0x1E]), cstr(h[0x1E:0x30])
        self.fld_major, self.fld_minor = h[0x30], h[0x31]
        self.header_sum_stored = u16(h, 0x32)
        self.header_sum = sum(h[:0x32]) & 255
        if self.header_sum_stored != self.header_sum:
            e.append("slot header checksum %#x != %#x" % (self.header_sum_stored, self.header_sum))
        off = 0x38
        csum = 0
        self.body_ok = False
        while off + 4 <= len(d):
            rid = u32(d, off)
            if rid == 0xFFFFFFFF:
                break
            if off + 8 > len(d):
                e.append("truncated record header at %#x" % off)
                return
            size = u32(d, off + 4)
            if rid == 0x2000:
                if size == 1 and off + 9 <= len(d):
                    self.body_sum_stored = d[off + 8]
                    self.body_sum = csum & 255
                    self.body_ok = self.body_sum_stored == self.body_sum
                    if not self.body_ok:
                        e.append("body checksum %#x != %#x" % (self.body_sum_stored, self.body_sum))
                else:
                    e.append("bad checksum record")
                off += 8 + size
                continue
            if size == 0 or off + 8 + size > len(d):
                e.append("bad record %#x size %d at %#x" % (rid, size, off))
                return
            self.records.append((rid, off + 8, size))
            csum += sum(d[off:off + 8 + size])
            off += 8 + size
        else:
            e.append("no end marker")
        if not self.body_ok and not any("body checksum" in x or "bad checksum" in x for x in e):
            e.append("no 0x2000 checksum record")
        if len(d) - 4 < 0x1000:
            e.append("smaller than the game's 0x1000 minimum")

    @property
    def ok(self):
        return not self.errors

    def record(self, rid):
        for r, o, s in self.records:
            if r == rid:
                return self.data[o:o + s]
        return None

    def fix(self):
        """Rewrite both checksums (for a hand-edited image; never done to a community save by convert unless --fix)."""
        d = bytearray(self.data)
        d[0x36:0x38] = struct.pack("<H", sum(d[4:0x36]) & 255)
        off, csum = 0x38, 0
        while off + 8 <= len(d):
            rid, size = u32(d, off), u32(d, off + 4)
            if rid == 0xFFFFFFFF:
                break
            if rid == 0x2000:
                d[off + 8] = csum & 255
                break
            csum += sum(d[off:off + 8 + size])
            off += 8 + size
        return bytes(d)

    # --- the summary the LOAD GAME list shows ---
    DATE0 = (2009, 4, 5)

    def date(self):
        import datetime
        dt = datetime.date(*self.DATE0) + datetime.timedelta(days=self.days)
        return dt

    PC_NAMES = {1: "protagonist", 2: "Yukari", 3: "Aigis", 4: "Mitsuru", 5: "Junpei", 6: "Fuuka", 7: "Akihiko", 8: "Ken", 9: "Shinjiro/Metis", 10: "Koromaru"}

    def party(self):
        """The followers of the dungeon party (record 0x13, s16[4], decomp pcId.h names), empty when saved outside Tartarus."""
        r = self.record(0x13)
        if r is None or len(r) < 8:
            return []
        return [self.PC_NAMES.get(v, str(v)) for v in struct.unpack_from("<4h", r) if v]

    def summary(self):
        dt = self.date()
        # datGetTime() (docs/p3/INPUT-SCRIPTS.md): 1 early morning, 2 morning, 3 lunch, 4 afternoon, 5 after school, 6 evening, 7 late night, 8 dark hour;
        # 0 is what a New Game+ writes at its first morning
        tods = {0: "early morning", 1: "early morning", 2: "morning", 3: "lunch", 4: "afternoon", 5: "after school", 6: "evening", 7: "late night", 8: "dark hour"}
        mode = {0: "diff 0 (Normal)", 1: "diff 1", 2: "diff 2 (Hard)"}.get(self.mode, "mode %d" % self.mode)
        secs = self.play_frames // 30
        return "%s %d/%d (%s) t=%d %s  Lv %d  %s  play %dh%02dm  f%03d_%03d" % (
            dt.strftime("%a"), dt.month, dt.day, dt.year, self.time, tods.get(self.time, "?"), self.level, mode, secs // 3600, secs // 60 % 60,
            self.fld_major, self.fld_minor)


def classify(arc):
    """(kind, 'Save'|'SaveG', slot) of a save directory, kind: 'fes' (BASLUS-21621), 'eu' (BESLES-55354, PAL FES: same image layout), 'p3' (the original
    Persona 3: BASLUS-21569 / BESLES-55018, the same layout minus record 0x24), 'other' (any other PS2 save); None when the name is not a save slot."""
    m = re.match(r"^([A-Z]{4,6}-\d{5})(SaveG|Save)(\d+)$", arc.name)
    if not m:
        return None
    kind = {"BASLUS-21621": "fes", "BESLES-55354": "eu", "BASLUS-21569": "p3", "BESLES-55018": "p3"}.get(m.group(1), "other")
    return kind, m.group(2), int(m.group(3))


def p3_to_fes(img, scenario=0):
    """An original Persona 3 save image -> the FES layout: the records are the same ids and sizes, FES adds record 0x24 (u32 scenarioIndex: 0 The
    Journey, 1 The Answer) between 0x23 and the party records 0x100.., and both checksums are rewritten. NOT an authentic FES save: the story flags are
    the original game's (the Journey of FES is the same story, flags added later in the table are 0 here). Every use says so (fixture names p3v-*)."""
    p = P3Image(img)
    if not p.ok:
        raise SaveError("original save image is not valid: " + "; ".join(p.errors))
    if p.record(0x24) is not None:
        return img
    at = next((o - 8 for r, o, s in p.records if r >= 0x100), None)
    if at is None:
        raise SaveError("no party records")
    out = bytearray(img[:at] + struct.pack("<III", 0x24, 4, scenario) + img[at:])
    # FES loads a save made in a dungeon (record 0x17 savedDungeonFloor != 0) through auxData[0x35], which its sign-in/menu code sets to the floor
    # (datCalendar.c clndScrCmdStartSaveWindow, and the load at datCalendar.c ~2366); the original game never wrote it, so such a save would load field 0/0
    # (F000_000.PAC missing). The saved floor is the same number (both are K_FldDungeon_GetCurrentFloor()).
    floor = u32(p.record(0x17), 0) if p.record(0x17) else 0
    aux = next((o for r, o, s in p.records if r == 0x19 and s >= 4 * 54), None)
    if floor and aux is not None:
        struct.pack_into("<I", out, aux + 4 * 0x35, floor)
    q = P3Image(bytes(out))
    out = q.fix()
    q = P3Image(out)
    assert q.ok, q.errors
    return out


def main_file(arc):
    return arc.get(arc.name)


# ----------------------------------------------------------------------------------------------------------------------
# Fixture tars
# ----------------------------------------------------------------------------------------------------------------------
def fixture_name(mode, slot):
    return "%s%s%d" % (GAME, "SaveG" if mode == "SaveG" else "Save", slot)


def build_fixture(saves, mtime=0):
    """saves: [(dirname, [(file, bytes)])] -> tar bytes in the layout of <saves> (./mc0/<dir>/<file>)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as t:
        def add(name, data=None):
            ti = tarfile.TarInfo(name)
            ti.mtime = mtime
            ti.uid = ti.gid = 0
            ti.uname = ti.gname = ""
            if data is None:
                ti.type = tarfile.DIRTYPE
                ti.mode = 0o755
                t.addfile(ti)
            else:
                ti.size = len(data)
                ti.mode = 0o644
                t.addfile(ti, io.BytesIO(data))

        add("./")
        add("./mc0/")
        for d, files in saves:
            add("./mc0/%s/" % d)
            for n, data in files:
                add("./mc0/%s/%s" % (d, n), data)
    return buf.getvalue()


def retarget(arc, slot=0, mode=None):
    """The files of `arc` under the name the NTSC-U FES card scan looks for: BASLUS-21621Save<slot> (SaveG for The Answer)."""
    img = main_file(arc)
    if img is None:
        raise SaveError("%s has no data file named like the directory" % arc.name)
    if mode is None:
        c = classify(arc)
        mode = c[1] if c else "Save"
    new = fixture_name(mode, slot)
    files = [(new if n == arc.name else n, d) for n, d in arc.files]
    return new, files


# ----------------------------------------------------------------------------------------------------------------------
# Commands
# ----------------------------------------------------------------------------------------------------------------------
def describe(arc):
    c = classify(arc)
    img = main_file(arc)
    lines = []
    tag = "%-26s" % arc.name
    names = " ".join("%s(%d)" % (n, len(d)) for n, d in arc.files)
    lines.append("%s %-4s %s" % (tag, c[0] if c else "??", names))
    if img is not None:
        p = P3Image(img)
        lines.append("    type %s  %s  %s%s" % (p.type, "checksums OK" if p.ok else "BAD: " + "; ".join(p.errors), p.summary(),
                                              ("  party: " + ", ".join(p.party())) if p.party() else ""))
    return "\n".join(lines)


def cmd_info(args):
    rc = 0
    for f in args.files:
        try:
            arcs = decode_path(f, args.vme_key)
        except (SaveError, zlib.error, struct.error, OSError, tarfile.TarError, zipfile.BadZipFile) as e:
            print("%s: %s" % (f, e))
            rc = 1
            continue
        print("%s: %d save dir(s)" % (f, len(arcs)))
        for a in arcs:
            print("  " + describe(a).replace("\n", "\n  "))
    return rc


def prepare(a, c, p, args, slot):
    """(directory name, files, note) of one save for a fixture slot: retargeted to BASLUS-21621Save<slot> (SaveG for The Answer), an original Persona 3
    image transplanted (--p3 fes) or kept under its own game id (--p3 raw), --fix applied."""
    mode = c[1]
    if args.answer is not None:
        mode = "SaveG" if args.answer else "Save"
    img = p.fix() if (args.fix and not p.ok) else a.get(a.name)
    if c[0] == "p3" and args.p3 == "raw":
        name = "BASLUS-21569Save%d" % slot
        return name, [(name if n == a.name else n, img if n == a.name else d) for n, d in a.files], ""
    note = ""
    if c[0] == "p3":
        img = p3_to_fes(img)
        note = " (original Persona 3 save transplanted into the FES layout)"
    name, files = retarget(a, slot, mode)
    return name, [(n, img if n == name else d) for n, d in files], note


def cmd_convert(args):
    os.makedirs(args.out, exist_ok=True)
    n = 0
    seen_images = {}
    for f in args.files:
        try:
            arcs = decode_path(f, args.vme_key)
        except (SaveError, zlib.error, struct.error, OSError, tarfile.TarError, zipfile.BadZipFile) as e:
            print("%s: SKIPPED: %s" % (f, e))
            continue
        base = args.tag or re.sub(r"[^A-Za-z0-9_.-]+", "_", os.path.splitext(os.path.basename(f))[0])
        group = []
        for a in arcs:
            c = classify(a)
            img = main_file(a)
            if c is None or img is None:
                print("%s: %s: not a Persona 3 save directory, skipped" % (f, a.name))
                continue
            if c[0] == "other":
                print("%s: %s: not Persona 3 FES / Persona 3 data (the data file is not a P3 image), skipped" % (f, a.name))
                continue
            if c[0] == "p3" and args.p3 == "skip":
                print("%s: %s: an original Persona 3 save: FES reads it only for New Game+ (--p3 fes transplants it into the FES layout, --p3 raw keeps it as BASLUS-21569)" % (f, a.name))
                continue
            p = P3Image(img)
            if not p.ok and not args.fix:
                print("%s: %s: %s: NOT CONVERTED (%s; --fix rewrites the checksums)" % (f, a.name, p.summary(), "; ".join(p.errors)))
                continue
            group.append((a, c, p))
        for a, c, p in group:
            name, files, note = prepare(a, c, p, args, 0)
            key = hashlib.sha1(dict(files)[name]).hexdigest()
            if args.dedupe and key in seen_images:
                print("%s: %s: the same image as %s, skipped" % (f, a.name, seen_images[key]))
                continue
            dt = p.date()
            tag = "%s%s-%s-%d-%d" % (args.prefix or "", base, re.sub(r"^[A-Z]{4,6}-\d{5}", "", a.name), dt.month, dt.day)
            path = os.path.join(args.out, tag + ".save.tar")
            open(path, "wb").write(build_fixture([(name, files)]))
            seen_images[key] = os.path.basename(path)
            print("%s -> %s   [%s]%s %s" % (a.name, path, c[0], note, p.summary()))
            n += 1
        if args.card and len(group) > 1:
            saves = [prepare(a, c, p, args, i)[:2] for i, (a, c, p) in enumerate(group)]
            path = os.path.join(args.out, (args.prefix or "") + base + "-all.save.tar")
            open(path, "wb").write(build_fixture(saves))
            print("all %d slots of %s -> %s" % (len(saves), f, path))
    print("%d fixture(s)" % n)
    return 0 if n else 1


def cmd_selftest(args):
    import tempfile
    # a synthetic checksum-valid image
    def image():
        d = bytearray(struct.pack("<I", SAVE_TYPE))
        h = bytearray(0x34)
        struct.pack_into("<hhI", h, 0, 16, 5, 30 * 3600 * 2)
        h[8], h[9] = 12, 0
        h[0x30], h[0x31] = 6, 2
        h[0x32:0x34] = struct.pack("<H", sum(h[:0x32]) & 255)
        d += h
        body = b""
        for rid, size in ((1, 0x24), (2, 0x50), (3, 0x508), (0x10, 0x3400), (0x11, 0x2C0)):
            body += struct.pack("<II", rid, size) + bytes((rid + i) & 255 for i in range(size))
        d += body
        d += struct.pack("<II", 0x2000, 1) + bytes([sum(body) & 255]) + struct.pack("<I", 0xFFFFFFFF)
        return bytes(d)

    img = image()
    p = P3Image(img)
    assert p.ok, p.errors
    bad = bytearray(img)
    bad[0x40] ^= 1
    assert not P3Image(bytes(bad)).ok and P3Image(P3Image(bytes(bad)).fix()).ok
    arc = Archive(GAME + "Save3", [(GAME + "Save3", img), ("icon.sys", b"PS2D" + bytes(960)), ("icon.ico", bytes(range(256)) * 20)])
    for name, enc in (("psv", encode_psv), ("psu", encode_psu), ("cbs", encode_cbs), ("xps", encode_xps)):
        out = decode(enc(arc))
        assert len(out) == 1 and out[0].name == arc.name and out[0].files == arc.files, name
        print("selftest %s: ok" % name)
    # fixture tar round trip
    nm, files = retarget(arc, 0, "SaveG")
    t = build_fixture([(nm, files)])
    back = decode(t)
    assert back[0].name == GAME + "SaveG0" and [n for n, _ in back[0].files] == [GAME + "SaveG0", "icon.sys", "icon.ico"]
    print("selftest tar: ok")
    # an original-Persona-3 image -> the FES layout: record 0x24 added, auxData[0x35] = the saved dungeon floor, checksums valid, and back again
    def p3_image(floor):
        d = bytearray(struct.pack("<I", SAVE_TYPE))
        h = bytearray(0x34)
        struct.pack_into("<hhI", h, 0, 301, 8, 30 * 3600)
        h[0x30], h[0x31] = 32, 2
        h[0x32:0x34] = struct.pack("<H", sum(h[:0x32]) & 255)
        d += h
        body = b""
        for rid, data in ((1, bytes(0x24)), (0x10, bytes(0x3400)), (0x17, struct.pack("<I", floor)), (0x19, bytes(0x200)), (0x23, bytes(4)), (0x100, bytes(4)), (0x1000, bytes(0x190))):
            body += struct.pack("<II", rid, len(data)) + data
        d += body
        d += struct.pack("<II", 0x2000, 1) + bytes([sum(body) & 255]) + struct.pack("<I", 0xFFFFFFFF)
        return bytes(d)

    orig = p3_image(1)
    assert P3Image(orig).record(0x24) is None
    fes = p3_to_fes(orig)
    q = P3Image(fes)
    assert q.ok and struct.unpack("<I", q.record(0x24))[0] == 0 and struct.unpack_from("<I", q.record(0x19), 4 * 0x35)[0] == 1, q.errors
    assert p3_to_fes(fes) == fes and P3Image(p3_to_fes(p3_image(0))).record(0x19)[4 * 0x35:4 * 0x35 + 4] == bytes(4)
    print("selftest p3 -> fes transplant: ok")
    # a card image built by tools/ps2save.py (when importable) round-trips through decode_card: raw, and with our ECC
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(here, ".."))
    try:
        import ps2save
        raw = ps2save.build_card([(arc.name, arc.files)], ecc=False)
        for label, card in (("raw", raw), ("ecc", card_add_ecc(raw))):
            out = decode(card)
            assert out and out[0].name == arc.name and out[0].files == arc.files, "card " + label
            print("selftest card %s: ok" % label)
        # a PS3 .VME: the ECC card + a 0x4000 hash segment, AES-128-CBC with IV 0 restarted at every 0x4000 bytes (a throw-away key: not the console's)
        try:
            from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
            key = bytes(range(16))
            plain = card_add_ecc(raw) + bytes(VME_SEGMENT)
            enc = b"".join((lambda e: e.update(plain[o:o + VME_SEGMENT]) + e.finalize())(Cipher(algorithms.AES(key), modes.CBC(bytes(16))).encryptor())
                           for o in range(0, len(plain), VME_SEGMENT))
            out = decode(enc, "", key.hex())
            assert out and out[0].files == arc.files, "vme"
            try:
                decode(enc)
                os.environ.get("P3_VME_KEY") or os.environ.get("P3_VME_KEY_FILE") or (_ for _ in ()).throw(AssertionError("a VME decoded without a key"))
            except SaveError:
                pass
            print("selftest vme (segment-wise CBC): ok")
        except ImportError:
            print("selftest vme: skipped (no python 'cryptography')")
        bad = bytearray(card_add_ecc(raw))
        bad[(2 * u32(raw, 0x34) + 1) * 528 + 100] ^= 1       # a data page behind the superblock area: the ECC must catch it
        try:
            decode(bytes(bad))
            raise AssertionError("a flipped bit passed the ECC")
        except SaveError:
            print("selftest card ecc mismatch detected: ok")
    except ImportError as e:  # tools/ps2save.py is a developer helper with its own dependencies
        print("selftest card: skipped (%s)" % e)
    print("selftest: all ok")
    return 0


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pi = sub.add_parser("info", help="list and check the saves of containers")
    pi.add_argument("files", nargs="+")
    pi.add_argument("--vme-key")
    pc = sub.add_parser("convert", help="write fixture tars")
    pc.add_argument("files", nargs="+")
    pc.add_argument("-o", "--out", default=os.environ.get("ORPHEUS_SAVES", os.path.join(os.environ.get("ORPHEUS_WORK", os.path.expanduser("~/orpheus-work")), "orpheus-saves")))
    pc.add_argument("--tag", help="fixture name stem (default: the input file name); the save directory and its date (month-day) are appended")
    pc.add_argument("--prefix", help="prepended to every fixture name")
    pc.add_argument("--card", action="store_true", help="also write one tar with all saves of the container as slots 1..N")
    pc.add_argument("--answer", type=lambda s: s.lower() in ("1", "y", "yes", "true"), default=None,
                    help="force the directory kind: yes = SaveG (The Answer), no = Save (default: the container's own)")
    pc.add_argument("--dedupe", action="store_true", help="skip a save whose image is byte-identical to one already written by this command")
    pc.add_argument("--fix", action="store_true", help="repair bad checksums instead of skipping the save")
    pc.add_argument("--p3", choices=("skip", "fes", "raw"), default="skip",
                    help="original Persona 3 saves (BASLUS-21569): skip them (default), transplant into the FES layout (fes), or keep as a BASLUS-21569Save0 slot (raw)")
    pc.add_argument("--vme-key")
    sub.add_parser("selftest")
    a = ap.parse_args(argv)
    return {"info": cmd_info, "convert": cmd_convert, "selftest": cmd_selftest}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
