# Bring your own ISO

Orpheus contains no game data and never downloads any. The port runs recompiled game code and reads the game's executable and assets from a disc image
you make from your own copy of the game.

## Which disc

**Shin Megami Tensei: Persona 3 FES**, PlayStation 2, **USA (NTSC-U), `SLUS-21621`**. Other regions (Japan, Europe), the original *Persona 3* and the
re-releases are different executables and are not supported.

## 1. Make an ISO from your disc

Copy the whole DVD to a single `.iso` file with any tool that reads data DVDs sector by sector, for example:

- **Windows:** ImgBurn, *Create image file from disc*, output format ISO.
- **Linux:** `dd if=/dev/sr0 of=persona3fes.iso bs=2048 status=progress` (replace `/dev/sr0` with your drive).

Only plain `.iso` images (2048-byte sectors) are read. Convert `.bin/.cue`, `.chd`, `.cso` or `.mdf` images to `.iso` first. The USA disc image is
4,594,302,976 bytes.

## 2. Check it (optional)

The image must be an ISO 9660 disc with `SLUS_216.21` in its root, a stripped MIPS ELF of 9,096,860 bytes with SHA-1
`3929cd7c02be944f25ec6b924e5f1eab9bc5e9cb`. To check it, extract the one file and hash it:

```sh
# Linux / macOS (bsdtar reads ISO 9660)
bsdtar -xf persona3fes.iso SLUS_216.21 && sha1sum SLUS_216.21
```

```bat
:: Windows (7-Zip)
7z e persona3fes.iso SLUS_216.21
certutil -hashfile SLUS_216.21 SHA1
```

A different hash means a different release or a damaged dump.

## 3. First launch

Start `p3pc` with no arguments. It looks for the disc image in this order:

1. the `P4PC_ISO` environment variable,
2. `iso` under `[game]` in `orpheus.ini`,
3. a file picker.

A file that is not the USA disc shows an error and asks again; cancelling quits. Once accepted, the path is saved in `orpheus.ini` and the executable is extracted
once beside it. **Keep the ISO where it is**: the port reads game files from it on every run.

`orpheus.ini`, the extracted executable, saves (`save/`) and logs (`orpheus.log`) live in the per-user data folder:

| Platform | Folder |
|---|---|
| Windows | `%APPDATA%\Orpheus\Persona3FES\` |
| Linux | `~/.local/share/Orpheus/Persona3FES/` |

## Existing PS2 saves

Saves from a PS2 memory card or an emulator can be imported; see [docs/p3/SAVE-IMPORT.md](p3/SAVE-IMPORT.md) and [saves](platform/saves_memcard.md#importing-ps2-saves).

## For developers

Building does not need the executable: the build reads the game's function-pointer words from `config/retail_fnptr_words.txt` ([BUILDING.md](../BUILDING.md)). Pass your
extracted `SLUS_216.21` as `-DP4_RETAIL` to check that table against it. Keep retail files, saves and captures outside the checkout and never attach them to
issues or pull requests.
