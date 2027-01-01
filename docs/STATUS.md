# Status in detail

What was tested and how, the known gaps, the experimental modes, the exact requirements and the settings. The short version is in the [README](../README.md).

## Status

**Early and incomplete: this is a work in progress, not a finished port.** The releases are full GitHub releases so that launchers can install them; that says nothing about how finished the port is.

What works, from the milestone reports ([M1](p3/M1-REPORT.md), [M2](p3/M2-REPORT.md), [M3](p3/M3-REPORT.md)):

- The game boots from your disc image, plays the title, New Game, name entry and the opening, saves and loads (the memory card is a host folder;
  PlayStation 2 saves from cards, emulators and common save formats can be imported, [docs/p3/SAVE-IMPORT.md](p3/SAVE-IMPORT.md)).
- Field scenes, the dorm, school, the Velvet Room, Tartarus, and battles (Attack, Skill, Item, Persona, Shuffle Time, results and level-ups) run. Music,
  voices, sound effects and movie audio play, and the movies play.
- Driven by scripted input (the routes in [tools/p3/routes](../tools/p3/routes)), the game has been played continuously from New Game to the evening
  of 6/9: the first Tartarus visits, the 5/9 monorail operation (the High Priestess) and the 6/8 operation (the Emperor and Empress).
- Later parts of the game have been played from imported saves ([docs/p3/SAVE-IMPORT.md](p3/SAVE-IMPORT.md)): day loops in August,
  October and December, Social Link rank-ups, the Kyoto school trip, New Year's Day, Tartarus up to 59F (Terminal Point warps, the Reaper), the
  ending on 3/5 through the staff roll back to the title, and *The Answer* (its camp and several Abyss blocks).
- All routes run on Linux i386, Linux x86-64, Windows i386 and Windows x64 with identical game state (the proof matrix: 103 routes on the four targets, 410 runs, the same steps, flips, state lines and audio; two exceptions are explained in [docs/platform/linux.md](platform/linux.md)), and the 64-bit builds keep the game's memory in a
  64-bit model.
- **Android (arm64)** is the same game in that 64-bit model: the 32 routes of the proof matrix's story set (New Game to 4/18 with the first battle, the Tartarus visits, the dorm and school
  days, the fights, the floors with their saves: 11,271 scripted steps, about 1.1 million frames) ran headless on a Galaxy S20+ and **every one is identical to the desktop run** (the steps, the
  flip of every step, every state line, the end, no `TRAP` line, the audio's PCM hash). In real time on the phone the logo, the opening movie with its sound and the title run at 30 frames a second, and the touch pad draws and edits.
  A phone has not played further than that, and there is no controller test, thermal soak or second device ([docs/platform/android.md](platform/android.md)).
- **Extras** (v0.4.0): eight optional changes inspired by popular mods (direct commands, quick travel, choosing inherited skills and more), in CONFIG → EXTRAS;
  all are off until you turn them on ([docs/EXTRAS.md](EXTRAS.md)).
- **Controller vibration** (v0.4.0) where the PlayStation 2 version vibrates; the game's own CONFIG row "Vibration" turns it off.
- **An experimental 60 Hz field mode** (off by default, below) lowers the lag between a stick press and the hero moving from about 56 ms to about 15 ms in the field.
- **An in-game settings menu** (v0.3.0): the PC options are extra rows of the game's own System > Config and of the title's CONFIG, with the game's frame, cursor and fonts (read from your disc), opened with Esc, F1 or Select + Start.
  The default game is unchanged: the proof matrix (95 routes on Linux, Windows i386 and Windows x64) ends identically with the menu in the build.
- **Mods** (v0.3.5): Persona 3 FES mods built by Aemulus Package Manager, the mods you manage in Reloaded-II and HD texture packs made for PCSX2 (P3HD), whole game files only,
  all through one gate with a safe mode; nothing is read unless you select it ([docs/MODS.md](MODS.md), [Your first mod](FIRST-MOD.md)). The Windows package includes `pcsx2-orpheus.exe` for Aemulus's PCSX2.exe Path (v0.3.6), and `p3pc --texture-dump` now saves interface pictures (menus and the party panel) too.
- **An experimental 16:9 widescreen** (v0.3.0, off by default, below): the game laid out for a 16:9 picture the way the community PCSX2 widescreen patch does it, compared with the patched PCSX2 in a dozen scenes.

Known gaps, stated plainly:

- **Not everything has been played.** No single run goes from New Game to the ending. Many story events, most Social Link scenes, Elizabeth's requests and the later full-moon bosses
  have not been played. Expect crashes and logged "trap" lines where code the port has not translated is reached.
- **RenderWare.** The decompilation has no clean bodies for the RenderWare graphics library. The working build takes them from two build inputs that are
  not in this repository (the Persona 4 decompilation's RenderWare units and a pinned Izanagi checkout; the release packages are built with them, [BUILDING.md](../BUILDING.md)). 32 library
  functions have no Persona 3 twin and stay logged traps, and about 140 more were never translated (they stay traps too).
- **Fidelity against the original has been checked mostly by game state and audio, and against retail frames on a few scenes**; the effect system's
  output and the higher resolutions were not compared systematically ([docs/platform/performance.md](platform/performance.md)). **Widescreen** was compared with the patched PCSX2 in the field, the camp, the Velvet Room, the title and the opening movie only
  (see "Experimental: 16:9 widescreen").
- **Frame rate.** The game runs at its native 30 frames per second. The **60 Hz field mode is experimental and off by default**, and it covers the free roam only: menus, events and battles stay at 30 (see "Experimental: 60 Hz in the field").
- **Platforms.** Linux (x86-64 and i386 builds), Windows (64-bit) and Android (arm64-v8a, one phone). There is no macOS, iOS, 32-bit ARM or Android x86 build. The Linux x86-64 build has been run on Debian 13 containers (X11 and headless) and not on a desktop with a GPU, a Steam Deck or the other distributions.
- Most testing was done in "turbo" mode (the game's own frame limiter off) and headless; real-time play on desktop GPUs has had little testing.
- **Windows and GPUs:** a Windows kernel bug (`dxgkrnl`) leaks memory when a process dies with its GL context alive; see
  [docs/p3/LOCAL-RUN.md](p3/LOCAL-RUN.md) before running the game unattended or in loops.

## Android

Copy `Orpheus-vX.Y.Z-android-arm64.apk` to the phone and open it (the phone asks once to allow "install unknown apps" for the app you opened it from; or `adb install` it). Put the `.iso` of your own disc anywhere the phone's file picker
reaches (internal storage, an SD card, a USB drive), start **Orpheus** and pick it: the game reads it where it is and nothing is copied. Play with the on-screen pad (its **LAYOUT** button moves and resizes the buttons) or a controller. Saves and settings are in the
app's private folder; the app asks you for no permission (it declares VIBRATE, so that a controller can vibrate). It needs Android 7.0 (API 24) or newer and a 64-bit ARM phone (arm64-v8a). **It has run on one phone only** (a Galaxy S20+, Snapdragon 865, Android 13): other GPUs and Android versions are untested.
[docs/platform/android.md](platform/android.md) has the details.

## Experimental: 60 Hz in the field

Persona 3 counts everything in updates and runs 30 a second, and it reads your stick once per update, so the hero answers a push about 56 ms later on average (the wait for the next read, one more update because the hero's step is applied
the update after it is decided, and the pipeline to the screen; measured on a Windows x64 PC with a 240 Hz display). With **`P4PC_FRAMERATE=60`**, or `framerate = 60` under `[video]` in `orpheus.ini`, the game's update loop runs at 60 Hz **while
the hero is free in the field** (walking and running in the lounge, the dorm, the school, the town and the Tartarus floors): the pad is read live every 16.7 ms and the hero's step is applied in the update that decides it, which brings the mean lag to about
**15 ms** (an estimate from the measured parts, not a photon measurement). Menus, events, message windows, battles and anything the mode does not know stay the plain 30 Hz game, exactly as without the option; the mode turns itself off there and on again in the field.
Nothing is interpolated: the second update of each 1/30 s is a real update of the hero, the camera, the walkers' steps, the animations and the HUD, with the live pad. It needs the display's vsync (`video.vsync` auto or on).

**What it is not:** only the hero's input lag shrinks. The field's hit boxes, doors and talk prompts, enemy and follower decisions and the particle effects still run on the 30 Hz tick, so a thin trigger box is as easy to step over as before (the hero reaches it a half to one step earlier);
footstep sounds can shift by about a tick; the HUD is assumed to hold no per-update counter in a steady free roam, which was audited in the lounge, the dorm entrance and the Tartarus floors and found right after one fix, but a scene nobody audited can still show a glitch. Rates above 60 are not supported.
At the default of 30 the game is **byte-identical** to a build without the option: the proof matrix (95 routes on Linux, Windows i386 and Windows x64) ends identically to the control. With the mode on, 84 of the 94 routes of the informational matrix still end as at 30; the other 10
are scripts tuned to the 30 Hz tick phase (a fixed hold into a door, a fight that goes the other way because the hero arrived at another tick). [docs/p3/FRAMERATE.md](p3/FRAMERATE.md) has the measurements, the design and the known limits; it has not been tried on Android.

## Experimental: 16:9 widescreen

Set **Picture shape** to 16:9 in the in-game Config (it takes effect after a restart; or `aspect = 16:9` under `[video]` in `orpheus.ini`, or `P4PC_ASPECT=16:9`) to play with the game laid out for a 16:9 picture. It follows the community **PCSX2 widescreen patch** for the US disc
(by nemesis2000, devina, CeruleansBlue, Arapapa, The Calculator and Alexankitty; the patch is read as a specification only: Orpheus contains none of its code and does not ship it, [THIRD_PARTY.md](../THIRD_PARTY.md)): the 3D view is wider and the interface layers that the patch
treats are re-placed, the others are stretched as in the patched PCSX2. It is **experimental**: it was compared with the patched PCSX2 in the field (the lounge, the Tartarus entrance), the camp menu with its pages, the Velvet Room, the title and the opening movie, and **not** in battle,
on the Tartarus floor select, the Shuffle Time panels and the Dark Hour clock, so some of those may look wrong. `4:3` is the default and is unchanged. `auto` ("Match the window") takes 16:9 or 4:3, whichever leaves smaller black bars for the window the game starts in (for your whole screen, turn Fullscreen on), and centres it: 16:9 on 16:10, 21:9 and 32:9 screens, 4:3 on 3:2 and 5:4. Changing the window's shape while playing changes only the bars
([docs/p3/WIDESCREEN.md](p3/WIDESCREEN.md): the method, the proof, the known gaps).

## Requirements

- Your own disc image of **Persona 3 FES (USA), `SLUS-21621`**, as a plain 2048-byte-sector `.iso` (4,594,302,976 bytes), made from your own disc. Other regions
  and the PS2 Classics releases are not supported. The loader checks that `SLUS_216.21` is in the image's root.
- **Windows:** 64-bit Windows 10 or 11 and a graphics driver with OpenGL ES 3.0 or OpenGL 3.3 (any current NVIDIA, AMD or Intel driver). About 200 MB of memory.
- **Linux (the `linux-x64` package):** a 64-bit distribution with glibc 2.38 or newer, an X11 or Wayland desktop and a graphics driver with OpenGL ES 3.0 or OpenGL 3.3 (Mesa or NVIDIA's); no 32-bit libraries. SDL3 and FFmpeg are in the package; what the system provides is listed per distribution (Debian, Ubuntu, Fedora, Arch, SteamOS) in [docs/QUICKSTART.txt](QUICKSTART.txt).
  The `linux-i386` package needs a 32-bit userland instead: the 32-bit SDL3, FFmpeg and Mesa libraries (QUICKSTART.txt names the Debian packages).
- **Android:** Android 7.0 (API 24) or newer on a 64-bit ARM phone with OpenGL ES 3.0; about 5 GB free somewhere the file picker reaches for the disc image (it is read in place).

## Configuration

Settings come from `orpheus.ini` (in `~/.local/share/Orpheus/Persona3FES/` on Linux, `%APPDATA%\Orpheus\Persona3FES\` on Windows) and from environment
variables, which win over the file. [docs/platform/settings.md](platform/settings.md) and
[docs/platform/video_presentation.md](platform/video_presentation.md) list every key; the ones a player needs:

| Setting | Meaning |
|---|---|
| `P4PC_ISO` / `[game] iso` | the disc image (asked once and remembered when neither is set) |
| `P4PC_SAVE_DIR` | the memory-card folder (`mc0` under it) |
| `P4PC_CONFIG` | another `orpheus.ini`; `none` reads and writes no file |
| `video.fullscreen`, `video.width`, `video.height`, `video.vsync` / `P4PC_FULLSCREEN`, `P4PC_WINDOW_W`, `P4PC_WINDOW_H`, `P4PC_VSYNC` | window and presentation |
| `video.resolution` / `P4PC_RESOLUTION` | render resolution: `native`, `native:N`, `scale:N` or `WxH` (**experimental** above the native 640x448) |
| `video.framerate` / `P4PC_FRAMERATE` | `30` (default, the game's own rate); `60` is the **experimental** field mode above |
| `video.aspect` / `P4PC_ASPECT` | `4:3` (default); `16:9` is the **experimental** widescreen layout after the community PCSX2 patch (above; needs a restart); `auto` takes 16:9 or 4:3, whichever leaves smaller bars in the window the game starts in, and is experimental too; a ratio such as `21:9` takes one of the two the same way, by its own shape (the game has no other layout) |
| `audio.volume`, `audio.latency` / `P4PC_VOLUME`, `P4PC_AUDIO_LATENCY` | sound |
| `input.deadzone`, `input.kb.<button>` | pad dead zone and keyboard bindings |
| `[updates] check` / `P4PC_UPDATE_CHECK` | `0` (default): the game never connects. `1` turns on the opt-in update check: at most one request a day to the project's GitHub releases page to see whether a newer release exists ([docs/platform/diagnostics.md](platform/diagnostics.md)) |
| `P4PC_HEAP_ZERO` | `1` (default): the game's heaps start zero-filled, so reads of memory the game never wrote behave the same on every target; `0` is the old behaviour (a diagnostic, not a supported way to play) |
| `P4PC_GPU_SKIN`, `P4PC_STREAM_RING`, `P4PC_NEARPLANE`, `P4PC_SKIN_SIMD` | renderer paths, all on by default; `=0` turns one off (for diagnosing a picture) |
| `P4PC_TURBO`, `P4PC_INPUT_SCRIPT`, `P4PC_INPUT_STATE_LOG` | **testing only**: run without the frame limiter, drive the game from a script ([docs/p3/INPUT-SCRIPTS.md](p3/INPUT-SCRIPTS.md)), log game state |

## Documentation

[docs/p3/](p3) is the documentation of this port: the milestone reports, the bug classes found, the RenderWare layer, the retail oracle, the input scripts,
the remote build and run tools and the audio, Windows and save-import notes. [docs/platform/](platform) is the platform layer's documentation, written for
Izanagi; where a page names Persona 4 or Golden mode, it describes Izanagi and not Orpheus (Orpheus's own mods: [docs/MODS.md](MODS.md)). [docs/publication-audit.md](publication-audit.md) says
where every file of this repository came from.
