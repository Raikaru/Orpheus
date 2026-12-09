# Diagnostics and bug reports

[Platform index](../platform.md) · [Performance and profiling](performance.md) · [Audio](../audio.md) · [Packaging](packaging.md)

What a player can send us, and what the game writes so that a report can be answered without a second round of questions. Everything here
is for a player run (no test, capture or headless switch); a test or a gate sees none of it unless it sets `P4PC_DIAG=1`. `P4PC_DIAG=0` turns it off.

## Where the logs are

| | Folder | Files |
|---|---|---|
| Windows | `%APPDATA%\Orpheus\Persona3FES\` | `orpheus.log`, `orpheus.prev.log`, `orpheus.unclean.log`, `orpheus.ini` |
| Linux | `~/.local/share/Orpheus/Persona3FES/` | the same, and `p4pc-crash.log` |
| macOS | `~/Library/Application Support/Orpheus/Persona3FES/` | the same, and `p4pc-crash.log` |
| Android | the app's private files folder, reached by **Export logs** (below) | `boot.log`, `boot.prev.log`, `boot.unclean.log`, `p4pc-crash.log` |

- `orpheus.log` (Android: `boot.log`) is the current or last run. It is **not** truncated by the next start any more: the run before it is kept as
  `orpheus.prev.log`, and a run that did not end with the `p4diag: clean exit` line (a crash, a kill, a power cut) is also copied to
  `orpheus.unclean.log`, which the next clean run does not replace. A crash followed by a restart therefore does not lose the crash's log.
- A native crash report is in `p4pc-crash.log` on Linux, macOS and Android; on Windows the report is in `orpheus.log` (the last lines before the end).
  Every report starts with the `p4pc: context:` line: the build, the area and the time of the run it is from.
- The logs never include a path of yours in the lines the game adds for diagnostics (the profile folder and the user name are replaced). Lines
  from before (such as the one naming the settings file) can still hold your user name: look before you post a log in public.

**Windows, Linux, macOS:** open the folder (Windows: press Win+R, paste `%APPDATA%\Orpheus\Persona3FES\`), and attach `orpheus.log`, and
`orpheus.prev.log` or `orpheus.unclean.log` or `p4pc-crash.log` if the problem was in an earlier run. `p4pc --help` prints the folder.

**Android:** open the app (the first screen) and tap **Export logs (for a bug report)**. The system's file dialog asks where to save one zip
(for example Downloads); attach that zip. After a crash the app offers it directly. The zip holds the logs, the settings without any path, and
`device.txt` (app version, device, SoC, Android version, screen, memory, battery saver and thermal state at that moment). It never holds saves,
the disc image or game files. Without the export, the only way to read the logs is `adb logcat -d -s p4pc` (the game also prints to logcat).

## The log header

The first lines of every log (`p4diag:` prefix), written before the game starts:

- `build:` the package's `VERSION.txt` (name, commit, build date), found beside the program or up to four folders above it; on Android
  the app's version name and code; otherwise "unknown" and the next line, `program:`, names the file, its size and date.
- `os:`, `cpu:` (model, logical cores, memory), the highest clock of every core when the system allows reading it (a phone's big and little
  cores), and on Android `device:` (maker, model, SoC, platform).
- `settings:` and `video policy:` the effective video, audio and input settings (the environment wins over the file; `(default)` is a
  setting that is not set), `mods:` the enabled mods, load order and packs, `environment:` any `P4PC_*` switches that are set.
- `disc:` the size of the disc image and the executable read from it, and the result of the disc check (`SLUS_217.82` in the image's root:
  Persona 4 USA). Never the path of either.
- `display:` (once, at the first frame) the video driver, the window in pixels, the display and its refresh rate, the swap interval.
- The graphics card is the `p4gl:` line (GL version and driver, renderer, vendor) and the audio output the `p4snd: output` line (below).
  The `p4gl: optional features:` line after it says which optional graphics-driver features exist (persistent buffers, framebuffer fetch, parallel shader
  compile, timer queries, multi-draw, base-vertex draws, program binaries, framebuffer invalidation, ASTC and ETC2); the game runs without any of them.

## Performance lines

One line per ten seconds of play, and one when the area changes (at least 30 frames in it), tagged with the area:

```
p4diag: perf t=212s area="f12:r3 ev 176.1.0" fps=29.8 n=298 avg=33.5ms p50=34 p95=34 p99=51 max=84ms slow=2 hitch=0 cad=0/296/2/0 busy=18.2ms(54%) core=7@2400MHz(80%)
```

- `area` is the field and room (`f12:r3`), the running event's three ids when a cutscene or event task is running (`ev 176.1.0`) and
  `battle` during a battle. `no-scene` is the title or a load.
- `n` flips took `avg`; `p50`, `p95`, `p99` are the flip time that share of flips did not exceed (to the millisecond); `max`.
  A 30 Hz game flips every 33 ms: `slow` counts flips of 42 ms or more (a missed tick), `hitch` 100 ms or more; `cad` counts flips of
  1, 2, 3 and 4 or more 60 Hz ticks.
- `busy` is the game thread's CPU time per flip and its share of the flip. **A share near 100% means the CPU is the limit** (the game
  is running as fast as that core goes); a low share means the thread waited (the display, the GPU, a file).
  `core` (Linux and Android) is the core the game thread was on and how often, with that core's highest clock: a phone running the
  game on a little core shows it here.
- A flip of 200 ms or more also gets its own `hitch` line (at most one a second, a hundred a run) with the CPU time in it.
- Flips of five seconds or more (the app in the background, the machine asleep) are not frames; they are counted in
  `background-gaps` in the summary.

At exit, `summary run=…` has the same figures for the whole run and `summary area "…"` lines give the eight worst areas (by p95, at
least 120 flips). The log ends with `p4diag: clean exit`.

The cost is one clock read and a few additions per flip, an area sample every 15 flips and one line every ten seconds; at most 3000
perf lines a run. Nothing is written per frame.

## Audio

`p4snd: output "<device>" via <driver>: device 48000 Hz, 2 ch, SDL_AUDIO_F32LE, buffer 1024 frames (21.3 ms)` names the output when it opens, and `p4snd: audio.latency=<mode>: the platform's low-latency path requested|not requested` says which path was asked for (the setting
`audio.latency`, [settings](settings.md); the driver and the buffer are on the line before). The settings echo in the header lists `audio.latency`.
The mixer renders into the device's callback; its own timing is counted there (`src/platform/sound/p4snd_mixer.c`, `P4SndDiag`) and the game
thread prints it:

- `audio underrun? …`: a device callback came more than 1.75 buffer periods after the last one, so the device probably ran dry; the
  line gives the gap, the buffer, the time and the area. (SDL does not report underruns; this is how they are seen.)
- `audio slow render …`: a callback took 80% or more of the time of the audio it made: no margin left.
- `audio lock wait …`: the callback waited 1 ms or more for the mixer lock, which the game thread held.
- `audio stream gap …`: a sound stream (a voice line, music, a movie's sound) ran dry in the middle and then had data again, so the output had that much silence in it: a click or a
  drop-out, and the producer (the game's decoder, the disc read) was late whatever the device did. A stream that ends is not counted. The `audio t=…` lines carry `stream-gaps` and `stream-gap-max`.
- One `audio t=…` line with each perf line: callbacks, late callbacks, slow renders, lock waits, **clipped samples** (output beyond ±1
  before it is cut, which sounds like crackle) and the loudest sample, render time (mean, max) and the largest gap since the last line.
  At most 60 event lines a run; the counters keep counting.
- With `P4PC_LATENCY_TRACE` set, a `latency (ms, mean/p50/p95/max) window ...` line follows each perf line and a `run` line the summary: the
  stages from the pad read to the blank that shows the frame, and the pad-read throttle ([Input-to-screen latency](latency.md)).

## Crash reports

When a run does not end by itself (a crash, a kill, a power cut) the next start offers a crash report. It is a notice in the settings, never a window:
nothing opens while you play, and nothing is sent anywhere.

| | Where the notice is | Where the zip goes |
|---|---|---|
| Windows, Linux, macOS | the in-game **Config** has a **SUPPORT** row that reads **NEW** while a crash report is waiting (and while a newer release exists); the log's first lines say so too | `crash-reports/` inside the profile folder in the table above, e.g. `%APPDATA%\Orpheus\Persona3FES\crash-reports\` |
| Android | a banner at the top of the launcher (not a dialog): **Save crash report** / **Dismiss**; it appears after a native crash (`p4pc-crash.log`) | wherever you choose in the system file dialog (Downloads, for example); **Export logs** is the same zip at any time |

On the desktop open **Config > SUPPORT**: **Save crash report** writes `orpheus-report-YYYYMMDD-HHMMSS.zip`, the page then names the file, **Open report folder** shows the
folder in your file manager, and **Dismiss crash notice** hides the mark until the next crash. Saving a report also clears the notice. Attach the zip to a new issue
at <https://github.com/Raikaru/Izanagi/issues> and say what you were doing.

The zip holds (the same as Android's **Export logs**, with the desktop's own logs):

- `report.txt`: when it was made, the release version and build id, and the facts from the log's header, so nobody has to open a log: the operating system, the CPU,
  the graphics card, its driver and the GL version, the display, the effective settings.
- `orpheus.log`, `orpheus.prev.log`, `orpheus.unclean.log` and, on Linux and macOS, `p4pc-crash.log` (Android: `boot.log`, `boot.prev.log`, `boot.unclean.log`, `p4pc-crash.log`
  and `device.txt`), the end of each (at most 2 MiB; a note says when the start is left out). Your home folder and user name are replaced by `~` and `<user>`.
- `orpheus.ini`, the settings, without the value of any key that names a path (the disc image, folders) and without the private Golden key (`hca_key`).
- `mods.txt`: the names of the installed mods and packs (names only; which are enabled is in `orpheus.ini`).
- `dumps/*.dmp`, any crash dump found in the profile folder. The game writes none today: the native report is the text in `p4pc-crash.log` (Linux, macOS, Android) or
  at the end of `orpheus.log` (Windows).

It **never** holds the disc image, the game executable or extracted game files. **Saves** are left out unless you turn on **Include my saves** (the page's toggle,
off every time you start the game); then the memory card files are added under `saves/`, and `report.txt` says so.

How the notice works: a run that does not end with the `p4diag: clean exit` line leaves `orpheus.unclean.log` (the previous section); the newest crash file's time is
compared with the one saved in `orpheus.report.ack` (written when you save or dismiss). A newer crash makes the notice appear again. The code is
`src/platform/diag/p4report.c` (the zip, the redaction, the notice), `src/platform/config/support_page.c` (the page) and, for Android, `P4Launcher.java` with `LogExport.java`.

## Update check

The game can tell you when a newer release is out; there is no store that would. It is **opt-in: off by default**, and while it is off the game never connects.

- **Turn it on:** the **Check for updates** toggle in **Config > SUPPORT**, or `[updates] check = 1` in `orpheus.ini`, or `P4PC_UPDATE_CHECK=1`. (An `orpheus.ini` written by an
  earlier build that says `check = 1` keeps checking; set it to `0` to stop.)
- **What it does once on:** one HTTPS request to `https://api.github.com/repos/Raikaru/Orpheus/releases/latest`, at most once a day (an attempt that got no answer, such
  as being offline, is tried again after three hours). The newest release tag is compared with this build's release (`p4_build_version`: the newest `vX.Y.Z` tag below the
  build's commit). A newer one shows as **v0.1.x is available** with the release address; nothing is downloaded or installed. A prerelease or a draft is never offered. A
  build with no release number (a build made outside git) never asks.
- **Where it shows:** **Config > SUPPORT** (the root row reads **NEW**), with **Open release page**, **Check for updates now** and the **Check for updates** toggle. The last answer is
  remembered in `orpheus.update`, and with no network nothing is shown and nothing is reported.
- **Check for updates now** is yours to press whatever the setting says; it is the only request a player who left the check off ever makes, and only when pressed.
- **How:** it never blocks the game: a background thread, cancelled when the game exits. Windows asks through WinHTTP (loaded from the system folder when the check runs, so the
  program links no network library); Linux starts the system `curl` (a fixed command line, no shell; with no `curl` the check is silently skipped). Only a player run of the game
  checks: the tests, gates and captures never connect.

## Privacy

- **No telemetry.** The game and the launcher send nothing about you, your machine, your settings, your saves or how you play, ever. A crash report is a file you save and
  you decide whether to attach it to an issue.
- **The only network request** is the opt-in update check above: a `GET` to `api.github.com` carrying a fixed `User-Agent` (`Orpheus-update-check`), the GitHub API's version and
  accept headers, and what any HTTPS request shows a server, your network address, which GitHub sees for every visitor. No cookie (the Windows request disables them), no
  identifier, no build or version of yours, no settings. The answer is read and kept as three lines (time, whether it answered, the release tag).
- **Local files** (all in the profile folder): `orpheus.log` and its siblings (with your user name and home folder already replaced in the lines the game adds, see above),
  `orpheus.report.ack` (the time of the crash you have dealt with), `orpheus.update` (the last answer) and `crash-reports/` (the zips you saved). Delete any of them whenever you like.

## Reporting a problem

The GitHub issue form asks for the package or app version (the `build:` line, or `report.txt`), the platform, what happened, where and when,
the settings that matter (Resolution, in particular), and the files above or the crash-report zip. Do not attach the disc image, the game executable, extracted
game files, or save/memory-card files (unless a maintainer asks and you chose **Include my saves**).

## Tests

`p4diag` (frame statistics, the area tag over a fake game memory, the redaction, a whole run's log: header, perf, summary, the clean-exit
line), `p4iso` (the log rotation: previous and unclean logs), `mixer_diag` (a slow callback is counted and reported with the device's
buffer, on SDL's dummy driver), `crash_log` (the context line in the native crash report) and `android_pad_layout` (the Export-logs zip:
its entries, the settings without paths or the Golden key, a long log cut to its end, on a host JDK), `p4report` (the crash notice and its acknowledgement, the zip's
entries and CRCs, the redaction, no disc image, no saves unless asked, no path or key), `p4update` (versions, the release JSON, the once-a-day schedule and cache, the opt-out,
a fake transport: an answer, being offline, a cancel), `support_page` (the Config page driven through its provider callbacks with the real writer and check) and, on a host
JDK, `UpdateCheckTest` (the launcher's check with a fake transport; run by `android_pad_layout`).
