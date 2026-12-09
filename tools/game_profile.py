"""Build-time identity of the game this tree ports (the tools' side of include/p4pc/game_profile.h).

Orpheus ports Persona 3 FES (PS2, NTSC-U, SLUS_216.21). The profile is the one place the build tools read the
game's executable layout from: the generator (tools/gen_port.py) and the tests take their constants here instead of
spelling them. Izanagi's tree had them inline for Persona 4 (SLUS_217.82, gp 0x007690F0); that profile is kept as
`P4` so a P4 build of the tooling stays expressible, but nothing in this repository builds it.
"""

P3 = {
    "id": "p3",
    "title": "Shin Megami Tensei: Persona 3 FES",
    "short_title": "Persona 3 FES",
    "serial": "SLUS-21621",
    "elf_name": "SLUS_216.21",
    # The executable is one RWX LOAD at 0x100000 (0x8ACC80 bytes: text, data and the BSS the crt clears) plus an empty
    # `heap` LOAD at 0x9ACC80 (decomp config/slus21621.yaml).
    "gp": 0x007D2CF0,
    "image_lo": 0x00100000,
    "image_hi": 0x009ACC80,
    "bss_lo": 0x007CDE80,
    "bss_hi": 0x009ACC80,
    # code1 0x100000..0x5A2000 (game, RenderWare, CRI, libc), data1 0x5A2000..0x77F710, code2 0x77F710..0x781000 (the SDK
    # blob: crt tail, VU micro code), data2 0x781000..BSS.
    "code_ranges": [(0x00100000, 0x005A2000), (0x0077F710, 0x00781000)],
    "data_ranges": [(0x005A2000, 0x0077F710), (0x00781000, 0x007CDE80)],
    # The kwln mount list (at 0x578818 in the retail image) names three containers.
    "cvms": ("DATA", "BGM", "BTL"),
    "save_prefixes": ("BASLUS-21621Save", "BASLUS-21621SaveG"),
    "save_dir_format": "BASLUS-21621Save%d",
    "retail_sha256": "d1b163eb20cb72d8764d2b94a8751abfc9e82fce7ae9e692dfaf97d64e3957bc",
    "retail_sha1": "3929cd7c02be944f25ec6b924e5f1eab9bc5e9cb",
}

P4 = {
    "id": "p4",
    "title": "Shin Megami Tensei: Persona 4",
    "short_title": "Persona 4",
    "serial": "SLUS-21782",
    "elf_name": "SLUS_217.82",
    "gp": 0x007690F0,
    "image_lo": 0x00100000,
    "image_hi": 0x00938A00,
    "bss_lo": 0x00764280,
    "bss_hi": 0x00938A00,
    "code_ranges": [(0x00100000, 0x0052DA00), (0x0070C850, 0x0070E140)],
    "data_ranges": [(0x0052DA00, 0x0070C850), (0x0070E140, 0x00764280)],
    "cvms": ("DATA", "BTL", "BGM", "ENV"),
    "save_prefixes": ("BASLUS-21782Save",),
    "save_dir_format": "BASLUS-21782Save%d",
    "retail_sha256": "f90675b8",
    "retail_sha1": "4eeec036",
}

PROFILES = {"p3": P3, "p4": P4}
ACTIVE = P3
