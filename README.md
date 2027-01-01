<p align="center">
  <img src="docs/img/orpheus-banner.png" alt="Orpheus: Persona 3 FES, running natively" width="100%">
</p>

<p align="center">
  <b>Play Persona 3 FES on Windows, Linux and Android.</b><br>
  An unofficial native port. No emulator, no PlayStation 2 BIOS. You bring your own disc.
</p>

<p align="center">
  <a href="https://github.com/Raikaru/Orpheus/releases/latest"><b>Download</b></a> &nbsp;·&nbsp;
  <a href="#start-playing">Start playing</a> &nbsp;·&nbsp;
  <a href="docs/EXTRAS.md">Extras</a> &nbsp;·&nbsp;
  <a href="docs/MODS.md">Mods</a> &nbsp;·&nbsp;
  <a href="https://github.com/Raikaru/Orpheus/issues">Report a bug</a>
</p>

> [!IMPORTANT]
> **No game data is included.** You need a disc image (`.iso`) made from your own **Persona 3 FES** disc, the **USA** version. Other regions don't work. [How to make one](docs/bring_your_own_iso.md)

<a name="download-and-play"></a>

## Download

| Your system | File |
|---|---|
| **Windows** 10 or 11, 64-bit | `Orpheus-…-windows-x64.zip` |
| **Linux**, 64-bit | `Orpheus-…-linux-x64.zip` |
| **Android** 7.0 or newer, 64-bit ARM | `Orpheus-…-android-arm64.apk` |
| Linux that can't run 64-bit programs | `Orpheus-…-linux-i386.zip` |

All files are on the [latest release](https://github.com/Raikaru/Orpheus/releases/latest). If you'd like to have it installed and kept up to date for you, use RecompLauncher:

<a href="https://recomplauncher.com"><picture><source media="(prefers-color-scheme: dark)" srcset="https://recomplauncher.com/assets/press/launcher/badge-light.svg"><img alt="Get it on RecompLauncher" src="https://recomplauncher.com/assets/press/launcher/badge-dark.svg" height="44"></picture></a>

## Start playing

1. **Unzip** the download anywhere.
2. **Run `p3pc.exe`** (on Linux `./p3pc`) and choose your `.iso`. It only asks the first time. Leave the file where it is, because the game reads from it while you play.
3. **Press `Esc` or `F1`** for the settings. On a controller, hold Select and Start.

**On Android,** open the `.apk`, start Orpheus and pick your `.iso`. You play with the buttons on the screen or with a controller.

Controllers work right away. On a keyboard:

| Key | Button | Key | Button |
|---|---|---|---|
| Arrows or `W` `A` `S` `D` | Move | `Enter` | Start |
| `Z` | Cross | `Backspace` | Select |
| `X` | Circle | `Q` `E` | L1, R1 |
| `C` | Triangle | `1` `3` | L2, R2 |
| `V` | Square | `F11` | Fullscreen |

Where your saves are, how to bring one over from a PS2 or PCSX2, and more: [Quick start guide](docs/QUICKSTART.txt).

## What you get

- **The original game.** The Journey and The Answer, with the game's own code. Everything below is off until you turn it on.
- **Higher resolutions** and an experimental **16:9 picture**.
- **Faster controls** with an experimental 60 Hz mode for walking around. Fights and menus stay at the original 30.
- **Mods** from Aemulus and Reloaded-II, and HD texture packs made for PCSX2. [What works](docs/MODS.md)
- **Your old saves** from a PS2 memory card or PCSX2. [How to import them](docs/p3/SAVE-IMPORT.md)
- **Eight extras** inspired by popular mods, under CONFIG → EXTRAS:

| Extra | What it does |
|---|---|
| [Direct commands](docs/EXTRAS.md#direct-commands-direct_commands) | You choose what your friends do in a fight |
| [Quick travel](docs/EXTRAS.md#quick-travel-quick_travel) | Go straight to a place from a list |
| [Choose skills](docs/EXTRAS.md#choose-skills-choose_skills) | Pick the skills a fused Persona inherits |
| [Everyone's gear](docs/EXTRAS.md#everyones-gear-equip_all) | Change your friends' equipment from the camp menu |
| [Never tired](docs/EXTRAS.md#never-tired-never_tired) | Nobody gets tired in Tartarus |
| [Shared EXP](docs/EXTRAS.md#shared-exp-shared_exp) | Friends waiting at the entrance get EXP too |
| [Highest floor](docs/EXTRAS.md#highest-floor-highest_floor) | Start Tartarus from the highest floor you reached |
| [Night shops](docs/EXTRAS.md#night-shops-night_shops) | The police station and Be Blue V open in the evening |

## How finished is it?

**Orpheus is still early.** Large parts of the game have been played, but nobody has played it from start to finish in one go yet.

- **Works:** the opening, the dorm, school and town, the Velvet Room, Tartarus, fights, movies, music, voices, saving and loading.
- **Played in parts:** later months, Social Links, the ending and The Answer.
- **May crash:** story events, requests and late bosses nobody has reached yet. Save often.
- **Little tested:** Android (only on one phone), the Steam Deck, and 16:9 in fights.

Everything that was tested, and how: [Status in detail](docs/STATUS.md).

**Found a bug?** [Open an issue](https://github.com/Raikaru/Orpheus/issues), say what you were doing, and attach `orpheus.log`. You'll find it in `%APPDATA%\Orpheus\Persona3FES\` on Windows and `~/.local/share/Orpheus/Persona3FES/` on Linux. Please don't attach saves or pictures of the game.

## For developers

Orpheus compiles the C code of the [Persona 3 FES decompilation](https://github.com/Megami-Decomps/p3fes-decomp) and runs it on its own layer for files, sound, input and graphics (OpenGL). You don't need any game files to build it.

- [Building](BUILDING.md): compilers and libraries for every platform
- [Contributing](CONTRIBUTING.md): please read it before you send changes
- [Settings](docs/platform/settings.md): every key in `orpheus.ini`
- [Port documentation](docs/p3): how the port works, and how it's tested
- [Your first mod](docs/FIRST-MOD.md): make one yourself

## Credits

**Orpheus stands on the work of others:**

- [Izanagi](https://github.com/Raikaru/Izanagi), the same kind of port for Persona 4. Orpheus began as a copy of it ([details](UPSTREAM.md)).
- [Megami-Decomps/p3fes-decomp](https://github.com/Megami-Decomps/p3fes-decomp) and its community, for the decompilation.
- [sky2hook](https://github.com/tge-was-taken/sky2hook) by tge-was-taken. Parts of the renderer follow it, with permission.
- [recvx-decomp](https://github.com/AshfordFamily/recvx-decomp) by AshfordFamily, for the CRI headers.
- The **PCSX2 widescreen patch** by nemesis2000, devina, CeruleansBlue, Arapapa, The Calculator and Alexankitty. The 16:9 picture follows it.
- Ross Ridge's mymc notes and other public research on PS2 save files.
- SDL3, FFmpeg, miniz, fdlibm, newlib and [everything else we use](THIRD_PARTY.md).

**The ideas for the extras come from these mods.** Orpheus uses its own code for them:

| Mod | By |
|---|---|
| [Direct Commands](https://gamebanana.com/mods/426860) | Alexankitty, teolicht and TGE (original author), with FlamePurge |
| [Quick Travel+](https://gamebanana.com/mods/398163) | Primogenitor, RVRZERO, vim, Alexankitty and teolicht, after the original by Tekka |
| [Manual Skill Inheritance](https://gamebanana.com/mods/531295) | teolicht and RVRZERO |
| [Enhanced Equipment Management](https://gamebanana.com/mods/458836) | teolicht |
| [Share Party Experience](https://gamebanana.com/mods/533989) | teolicht |
| [Never tired](https://gamebanana.com/mods/474418) | Sir Toasterpastry |
| [Return to Highest Floor](https://gamebanana.com/mods/459400) | moddaman |
| [Shop Everywhere at Night](https://gamebanana.com/mods/50314) | Tekka |

## Licence

Orpheus's own code is under the [MIT licence](LICENSE). Some files have other terms, and code reconstructed from the original game isn't licensed by this project: [NOTICE](NOTICE) says which is which.

Orpheus isn't affiliated with or endorsed by Atlus or SEGA. Persona and Shin Megami Tensei are trademarks of their respective owners.
