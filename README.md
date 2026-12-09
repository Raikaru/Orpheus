# Orpheus

Orpheus is an unofficial native port of **Shin Megami Tensei: Persona 3 FES** (PlayStation 2, USA, `SLUS-21621`). It runs the game's own code, recompiled
from the matching decompilation, [Megami-Decomps/p3fes-decomp](https://github.com/Megami-Decomps/p3fes-decomp), on a native platform layer: a loader, a
kernel and thread layer, a file layer for the disc's containers, pad input, sound (including CRI ADX), a movie player and an OpenGL renderer that stands
in for the PlayStation 2's graphics. It is not an emulator.

Orpheus builds on [Izanagi](https://github.com/Raikaru/Izanagi), the same kind of port for Persona 4. It began as a copy of that tree
([UPSTREAM.md](UPSTREAM.md) records what was taken from it and when), and most of the platform layer is still Izanagi's code, used under its MIT licence
([THIRD_PARTY.md](THIRD_PARTY.md)).

> [!IMPORTANT]
> **No game data is included or downloaded.** You need your own, legally obtained copy of the game: the port reads the executable, models, textures,
> music and text from a disc image that you make from your own disc ([docs/bring_your_own_iso.md](docs/bring_your_own_iso.md)). Never commit or share
> disc images, the game's executable, saves or captures. This project is not affiliated with or endorsed by Atlus or SEGA; Persona and Shin Megami Tensei
> are trademarks of their respective owners.

## Download and play

**Download a release from the [Releases page](https://github.com/Raikaru/Orpheus/releases). You do not have to build anything.** Pick the file for your system (`<version>` is the release, such as `v0.1.0`):

| File | For |
|---|---|
| `Orpheus-<version>-windows-x64.zip` | Windows 10 or 11, 64-bit: the main target, use this one |
| `Orpheus-<version>-windows-i386.zip` | 32-bit Windows (also runs on 64-bit Windows) |
| `Orpheus-<version>-linux-i386.zip` | Linux with the 32-bit libraries installed (the zip's `QUICKSTART.txt` lists them) |
| `SHA256SUMS.txt` | checksums of the files above |

1. **Unzip** the file anywhere. It holds the program and the libraries it loads, and none of the game.
2. **Run `p3pc.exe`** (Linux: `./p3pc`). The first time it asks for your disc image, a plain `.iso` of your own Persona 3 FES (USA) disc, checks it and remembers where it is
   ([docs/bring_your_own_iso.md](docs/bring_your_own_iso.md) says how to make one). Keep the `.iso` where it is: the game reads its files from it on every run.
3. **Play.** Keyboard: arrow keys or WASD, `Z` `X` `C` `V` for Cross, Circle, Triangle and Square, `Enter` for Start; a game controller works as well; `F11` toggles fullscreen.

[docs/QUICKSTART.txt](docs/QUICKSTART.txt) (it is in the zip as `QUICKSTART.txt`) says more: where your saves are, how to import a PlayStation 2 save, the settings file and its main options, and how to report a bug.
Releases are marked **pre-release** while the status below says early and incomplete.

## Status

**Early and incomplete: this is a work in progress, not a finished port.** The first releases are pre-releases.

What works, from the milestone reports ([M1](docs/p3/M1-REPORT.md), [M2](docs/p3/M2-REPORT.md), [M3](docs/p3/M3-REPORT.md)):

- The game boots from your disc image, plays the title, New Game, name entry and the opening, saves and loads (the memory card is a host folder;
  PlayStation 2 saves from cards, emulators and common save formats can be imported, [docs/p3/SAVE-IMPORT.md](docs/p3/SAVE-IMPORT.md)).
- Field scenes, the dorm, school, the Velvet Room, Tartarus, and battles (Attack, Skill, Item, Persona, Shuffle Time, results and level-ups) run. Music,
  voices, sound effects and movie audio play, and the movies play.
- Driven by scripted input (the routes in [tools/p3/routes](tools/p3/routes)), the game has been played continuously from New Game to the evening
  of 6/9: the first Tartarus visits, the 5/9 monorail operation (the High Priestess) and the 6/8 operation (the Emperor and Empress).
- Later parts of the game have been played from imported saves ([docs/p3/SAVE-IMPORT.md](docs/p3/SAVE-IMPORT.md)): day loops in August,
  October and December, Social Link rank-ups, the Kyoto school trip, New Year's Day, Tartarus up to 59F (Terminal Point warps, the Reaper), the
  ending on 3/5 through the staff roll back to the title, and *The Answer* (its camp and several Abyss blocks).
- All routes run on Linux i386, Windows i386 and Windows x64 with identical game state, and the Windows 64-bit build keeps the game's memory in a
  64-bit model.

Known gaps, stated plainly:

- **Not everything has been played.** No single run goes from New Game to the ending. Many story events, most Social Link scenes, Elizabeth's requests and the later full-moon bosses
  have not been played. Expect crashes and logged "trap" lines where code the port has not translated is reached.
- **RenderWare.** The decompilation has no clean bodies for the RenderWare graphics library. The working build takes them from two build inputs that are
  not in this repository (the Persona 4 decompilation's RenderWare units and a pinned Izanagi checkout; the release packages are built with them, [BUILDING.md](BUILDING.md)). 32 library
  functions have no Persona 3 twin and stay logged traps, and about 140 more were never translated (they stay traps too).
- **Fidelity against the original has been checked mostly by game state and audio, and against retail frames on a few scenes**; the effect system's
  output, widescreen and the higher resolutions were not compared systematically ([docs/platform/performance.md](docs/platform/performance.md)).
- **Frame rate.** The game runs at its native 30 frames per second. A 60 fps mode is planned as an experimental option and is not there yet.
- **Platforms.** Linux (i386 build) and Windows (i386 and x64, cross-built) only. There is no macOS, Android or iOS build.
- Most testing was done in "turbo" mode (the game's own frame limiter off) and headless; real-time play on desktop GPUs has had little testing.
- **Windows and GPUs:** a Windows kernel bug (`dxgkrnl`) leaks memory when a process dies with its GL context alive; see
  [docs/p3/LOCAL-RUN.md](docs/p3/LOCAL-RUN.md) before running the game unattended or in loops.

## Requirements

- Your own disc image of **Persona 3 FES (USA), `SLUS-21621`**, as a plain 2048-byte-sector `.iso` (4,594,302,976 bytes), made from your own disc. Other regions
  and the PS2 Classics releases are not supported. The loader checks that `SLUS_216.21` is in the image's root.
- **Windows:** Windows 10 or 11 and a graphics driver with OpenGL ES 3.0 or OpenGL 3.3 (any current NVIDIA, AMD or Intel driver). About 200 MB of memory.
- **Linux:** a 32-bit userland: the 32-bit SDL3, FFmpeg and Mesa libraries ([docs/QUICKSTART.txt](docs/QUICKSTART.txt) names the Debian packages).

## Building from source

Players do not need this; it is for contributors. [BUILDING.md](BUILDING.md) has the instructions (clang 19, CMake, Ninja, Python 3.11+, the 32-bit libraries for the Linux build or llvm-mingw for the
Windows builds, and the two public build inputs that supply the RenderWare library). Building needs no game files. [docs/RELEASING.md](docs/RELEASING.md) says how the release packages are made.

## Configuration

Settings come from `orpheus.ini` (in `~/.local/share/Orpheus/Persona3FES/` on Linux, `%APPDATA%\Orpheus\Persona3FES\` on Windows) and from environment
variables, which win over the file. [docs/platform/settings.md](docs/platform/settings.md) and
[docs/platform/video_presentation.md](docs/platform/video_presentation.md) list every key; the ones a player needs:

| Setting | Meaning |
|---|---|
| `P4PC_ISO` / `[game] iso` | the disc image (asked once and remembered when neither is set) |
| `P4PC_SAVE_DIR` | the memory-card folder (`mc0` under it) |
| `P4PC_CONFIG` | another `orpheus.ini`; `none` reads and writes no file |
| `video.fullscreen`, `video.width`, `video.height`, `video.vsync` / `P4PC_FULLSCREEN`, `P4PC_WINDOW_W`, `P4PC_WINDOW_H`, `P4PC_VSYNC` | window and presentation |
| `video.resolution` / `P4PC_RESOLUTION` | render resolution: `native`, `native:N`, `scale:N` or `WxH` (**experimental** above the native 640x448) |
| `video.aspect` / `P4PC_ASPECT` | `4:3` (default); `16:9` and `auto` are **experimental** (the interface layouts were made for Persona 4 and not checked for this game) |
| `audio.volume`, `audio.latency` / `P4PC_VOLUME`, `P4PC_AUDIO_LATENCY` | sound |
| `input.deadzone`, `input.kb.<button>` | pad dead zone and keyboard bindings |
| `[updates] check` / `P4PC_UPDATE_CHECK` | `0` (default): the game never connects. `1` turns on the opt-in update check: at most one request a day to the project's GitHub releases page to see whether a newer release exists ([docs/platform/diagnostics.md](docs/platform/diagnostics.md)) |
| `P4PC_HEAP_ZERO` | `1` (default): the game's heaps start zero-filled, so reads of memory the game never wrote behave the same on every target; `0` is the old behaviour (a diagnostic, not a supported way to play) |
| `P4PC_GPU_SKIN`, `P4PC_STREAM_RING`, `P4PC_NEARPLANE`, `P4PC_SKIN_SIMD` | renderer paths, all on by default; `=0` turns one off (for diagnosing a picture) |
| `P4PC_TURBO`, `P4PC_INPUT_SCRIPT`, `P4PC_INPUT_STATE_LOG` | **testing only**: run without the frame limiter, drive the game from a script ([docs/p3/INPUT-SCRIPTS.md](docs/p3/INPUT-SCRIPTS.md)), log game state |

## Documentation

[docs/p3/](docs/p3) is the documentation of this port: the milestone reports, the bug classes found, the RenderWare layer, the retail oracle, the input scripts,
the remote build and run tools and the audio, Windows and save-import notes. [docs/platform/](docs/platform) is the platform layer's documentation, written for
Izanagi; where a page names Persona 4, Golden mode or mods, it describes Izanagi and not Orpheus. [docs/publication-audit.md](docs/publication-audit.md) says
where every file of this repository came from.

## Credits

- **[Izanagi](https://github.com/Raikaru/Izanagi) / Persona4-Decompilation** (MIT, Izanagi contributors): the platform layer this port started from, its
  RenderWare math layer (`src/rwclean`, `config/rwclean`, MIT) and the Persona 4 decompilation's RenderWare library used as a build input.
- **[Megami-Decomps/p3fes-decomp](https://github.com/Megami-Decomps/p3fes-decomp)**: the Persona 3 FES decompilation that this port compiles, and the
  community whose tooling conventions it follows.
- **[sky2hook](https://github.com/tge-was-taken/sky2hook)** (tge-was-taken): parts of the renderer follow its RenderWare-to-OpenGL work, reused with the author's permission.
- **[recvx-decomp](https://github.com/AshfordFamily/recvx-decomp)** (AshfordFamily, MIT): the CRI headers the decomp provides.
- Public save-file research and tools for PlayStation 2 containers (the mymc format notes by Ross Ridge, the PSV, PSU, CBS, MAX and SPS formats) informed
  [the save importer](docs/p3/SAVE-IMPORT.md); no code was copied.
- SDL3, FFmpeg, miniz, fdlibm, newlib and the others listed in [THIRD_PARTY.md](THIRD_PARTY.md).

## Licence

Orpheus's own code is under the [MIT licence](LICENSE) (Copyright (c) 2026 Raikaru). Code inherited from Izanagi is MIT as well and keeps its own notice
([LICENSES/MIT-Izanagi.txt](LICENSES/MIT-Izanagi.txt), Copyright (c) 2026 Izanagi contributors); third-party components keep their licences; and code reconstructed from
the retail game (`overrides/`, `src/cri/` and a few files under `src/platform/`) is not licensed by this project. [NOTICE](NOTICE) and [THIRD_PARTY.md](THIRD_PARTY.md) say which
file is which. See [CONTRIBUTING.md](CONTRIBUTING.md) before sending changes.
