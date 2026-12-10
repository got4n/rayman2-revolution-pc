# Rayman Re-Revolution, a native PC port of Rayman 2 Revolution (PS2)



This is **Rayman Re-Revolution: a native PC port of Rayman Revolution based on the PS2 decompilation on my profile**: https://github.com/got4n/rayman-revolution-decomp
(disclaimer like on the decomp's repo: code is still very messy, I plan on cleaning it, so I'm sorry for that)  
Every version of the game is supported: US (SLUS-20138), European (SLES-50044), Japanese (SLPS-25029) and Korean (SLPM-67519).


<ins> **This is NOT a recompilation** </ins>, this is a native PC port based on a 100% matching decompilation.
The decompilation is 100% complete and this native port is **playable from start to finish**! Right now, the port compiles for Windows, macOS, Linux but only Windows/Mac builds have been tested.

<p align="center"><a href="docs/screenshot.jpg"><img src="docs/screenshot.jpg" width="640"></a></p>

This is the game's code compiled to PC:
- the calls to Sony's libraries go through a small PC layer
- the graphics driver (GLI/GLD) is replaced by a Vulkan driver
- the sound driver (`UBISOUND.IRX`) is compiled from its own decompilation and running natively as well.
- the game's BF files are extracted and the game runs from there.

This repository contains no game data. You'll need your own copy of the game.

Check down here for the known issues.

Rayman is a trademark of Ubisoft. This project is neither affiliated with nor endorsed by Ubisoft, and contains no game data.

## What this port adds compared to regular Rayman Revolution
Some quality of life features were added and are togglable:
Everything is set in the in-game menu (F1, or L3 + R3 on a controller).

| Tab      | Options |
| -------- | ------- |
| Graphics | -Upscaled resolution (4K, 8K etc)<br>-60fps and 120fps (interpolation)<br>-widescreen (16:9; 16:10, 21:9) <br>-filters (CRT, composite, sharpen, FXAA, vivid colours)<br>-MSAA (2x, 4x, 8x), also on foliage and other cut-outs<br>-texture filtering (trilinear/anisotropic)<br>-texture packs (PCSX2's work as they are) and texture dumping<br>-increased draw distance (x1 to x4, I suggest putting x2 because it can "break" above)<br>-windowed / full screen<br>-FOV<br>-HUD at the sides and no black bars (for widescreen)<br>-scaling filter (sharp, SSAA, bicubic)<br>-FPS counter<br> |
| Gameplay | -Diagonal speed fix: a fix to the infamous bug where Rayman moves faster when moving diagonally (please toggle that one, I can't insist on how much better the game plays like this)<br>-right stick camera support (experimental, does break at some point, because Revolution only supported left/right camera controls with L1/R1)<br>-fast-forwarding cutscenes/dialogs (by holding Triangle/Y)<br>-autosaving, no more "would you like to save the game" prompts at each transition<br>-Switch, Xbox, Steam Deck, keyboard button prompts<br>-instant loading times<br>-invert X/Y and speed for the right stick camera<br>-vibration (experimental)<br>-two players (a second controller, or the keyboard for player 2) |
| Controls | -Rebinding of every action (two keyboard keys per action) and of the controller's buttons<br> |
| System   | -Master volume<br>-(experimental) music in finished levels (Revolution only plays ambiances when you go back to a level, this brings the level's music back)<br>-Discord Rich Presence support<br>-Choice of the saves folder (including a portable mode)<br>-pause when the game is in the background or when the menu is open<br>-update check at start<br>-remembers the text and voice language picked in the game's menus (an improvement over PS2 Revolution)<br>-choosing another copy of the game, and switching between the versions you have (US, PAL, Japanese, Korean) |
| Extras   | -Speedrun timer (run time and level time)<br>-Cheats (experimental) : Rayman's speed (x2 or x3), infinite health, noclip<br>-a button to reset the timer |
---

# Does it use AI?

Retelling what is said on the decompilation repository:
Unfortunately in some parts, yes. (and I hate AI as much as most people do, also fuck you Sam Altman, fuck you Dario Amodei, fuck all the AIbros).

But... what makes it different compared to AI slop decomps/ports is that you can trust me and my love for the Rayman series on the fact that I have worked with these games enough to at least have an idea on what I'm doing in regards to how this game works internally to at least not try to slop anything.**  Don't think this is something that's been made in a few hours, this decomp & the PC port were started a few months ago.**

I'm doing my best to re-read everything that is AI, fix it or make it look cleaner on my own, improve the names and fix as much as I can! Like I said, code is still VERY ugly at that point, but I'm focusing on getting the matching first and I'll try to clean up & label the code more afterwards.

Function matching avoided it as much as possible, but I'm alone on this and also not good enough with programming to code some tools in regards to some stuff like objdiff, compilation etc. If any human would like to improve or rewrite tools, functions; go ahead, I'll gladly take this over any AI code.

I know that some of you might say "if you're not good enough at it, then don't do it in the first place?", to which I answer: yeah sure, but I thought it'd be cool to use my knowledge of the engine/game to at least try to propose something to others, and if I can make others happy with this project, it would already be enough for me!

## Playing

(Requires Vulkan 1.1)

1. Unzip the release (`RaymanRe-Revolution-<version>-windows-x64.zip`) anywhere.
2. Run `revolution.exe` or the Linux/macOS equivalent of that.
3. At the first start the game asks for your copy of the disc. Choose its `.iso` image, or the game's
   executable on the disc or in a folder with the disc's files. The port checks that it is one of the
   supported versions:

   | Version | Executable | SHA-1 | Program |
   |---|---|---|---|
   | US (NTSC-U) | `SLUS_201.38` | `33618569b7a1aa23300e9d1139510220189b3abe` | `revolution` |
   | Europe (PAL) | `SLES_500.44` | `425c777247a56b4d6d7120088c70d970c45cc41b` | `revolution-pal` |
   | Japan (NTSC-J) | `SLPS_250.29` | `876cd05c18b3daf52581c372ee53ae31eb128235` | `revolution-jpn` |
   | Korea (NTSC-K) | `SLPM_675.19` | `e31d25ed16863a6f0d213a0677b6299242373b3d` | `revolution-kor` |

   Only one of them is needed. Each version is a program of its own (the game's data isn't at the same
   addresses from one to the other), but `revolution(.exe)` holds all four: for a European, Japanese or
   Korean disc it writes that version's program next to itself (`revolution-pal`...) and starts it. Always
   start `revolution(.exe)`.

   If you have several versions, give each one's disc with F1 > System > "Choose another copy...": the
   System tab then switches from one to the other (the game starts again). Each version has its own memory
   card (its saves are its own). `revolution(.exe)` plays the version chosen there; `revolution-pal`,
   `revolution-jpn` and `revolution-kor` (and their `-full` copies), started by themselves, always play their
   own version.
4. The program then writes `revolution-full(.exe)` (`revolution-pal-full`... for the other versions) in the same folder. That copy is the one started from then on, and you won't need the disc's executable after that to run the game.
5. To pick another copy of the game later, run `revolution.exe --choose-game`.

The path can also be given directly: `revolution.exe <.iso image or folder>`

At the first start, the game's BF files are extracted into `GAME` and `SOUND` folders, and the disc's other files are copied into `DISC` (next to the program on Windows, in the saves folder on macOS/Linux; in a `pal`, `jpn` or `kor` folder for those versions).
After that the `.iso` isn't needed anymore: if it's moved or deleted, the game plays from these folders.
And don't share `revolution-full` or these folders, they contain the game! (hence why they're NOT redistributed there.)

The game starts in your system's language if it's one of the game's five (English, French, German, Italian, Spanish), otherwise in English. The Japanese version is always in Japanese, as on a Japanese console. Once you pick a text or voice language in the game's menus (like Raymanian voices), the game remembers it and starts in it from then on.

On Windows, the program opens no console window. Started from a terminal (cmd, PowerShell), it writes its messages there.

On Linux the release ships its own FFmpeg (next to the program), so you only need SDL2 and Vulkan, which every
desktop distribution has. On macOS the release is only the program at the moment, so you
need SDL2, FFmpeg and Vulkan installed:

```sh
brew install sdl2 ffmpeg molten-vk                                   # macOS
sudo apt install libsdl2-2.0-0 libvulkan1                            # Linux, if they're missing (Ubuntu, Debian)
```

---

## Updates

The game checks GitHub for a new release at start (you can turn it off in the System tab, or with `REVO_UPDATE=off`). On Windows it can download and install it by itself from F1 > System, on macOS/Linux it just opens the Releases page at the moment.

---

## Controls and shortcuts

### Shortcuts

| Key | Action |
|---|---|
| F1 (or Cmd+, on macOS) / L3 + R3 | Open / close the menu |
| Guide or the touchpad (controller) | Open / close the menu |
| Q / E, Page Up / Page Down, LB / RB | Previous / next tab in the menu |
| F2 | FPS counter |
| L1 + R1 + L2 + R2 (held) / F3 | Noclip while held / on and off with F3, when the Noclip cheat is on (Circle goes faster) |
| F11 or Alt + Enter | Full screen |
| F12 | Screenshot (in the `screenshots` folder) |
| Esc | Quit the game (no confirmation, so save before!) |

### Default bindings

| PS2 button | Keyboard | Controller (SDL) |
|---|---|---|
| Cross | K or Space | A / Cross |
| Square | J | X / Square |
| Triangle | I | Y / Triangle |
| Circle | L | B / Circle |
| L1 / R1 | A / D | Left / right shoulder |
| L2 / R2 | Q / E | Left / right trigger |
| L3 / R3 | none | Left / right stick click |
| Start / Select | Enter / Backspace | Start / Back |
| D-pad | Arrow keys | D-pad |
| Skip (held) | I | Y / Triangle |

Everything can be rebound in the Controls tab.

### Two players (for Missile Dogfight and Baby Football)

2p support is also there for Missile Dogfight & Baby Football!


---

## Location

| System | Default folder |
|---|---|
| Windows | `Saved Games\Rayman Revolution` |
| macOS / Linux | `$XDG_DATA_HOME/rayman-revolution`, else `~/.local/share/rayman-revolution` |

This folder contains `settings.ini` (the menu's settings), `textures/` (the texture packs), `game.txt` (where your copy of the game is), `memcard0/`
(the memory card, so the saves; `memcard0-pal`, `-jpn`, `-kor` for the other versions) and `screenshots/`.

The folder can be changed in the System tab. The portable mode keeps everything in a
`User` folder next to the program (a `portable.txt` file marks it).

Changing the folder (and the portable mode) is Windows only for now.

---

## Texture packs

This port supports PCSX2's texture packs.

### Installing a pack

1. In the game, open F1 > Graphics and click "Open the textures folder" (it's `textures` in the [saves folder](#location)).
2. Unzip the pack and put its `SLUS-20138` folder (or your version's) there. If it only has loose images, put them in `SLUS-20138/replacements`.
3. Check that "Texture pack" is on (it is by default), then load a level.

The folder should look like this (so basically just like in PCSX2):

```
textures/
  SLUS-20138/
    replacements/
      6de6abc1c5d04deb-d2c95ebe7d5ca99a-00005993.png
      ...
```

### Notes

- The version's own folder (`SLUS-20138`, `SLES-50044`, `SLPS-25029`, `SLPM-67519`) comes first, the only notable point is that what is missing is taken from the rest of `textures`: the versions share most of their textures, so a US pack also mostly works on the European game.
- Supported formats: PNG, JPEG, TGA, BMP and DDS (BC1, BC2, BC3, BC7 or 32 bits), up to 16384x16384 (above 4096 they're halved until they fit). The mipmaps are made by the port (`-mip1`... files aren't used).
- `REVO_TEXTURES` takes another folder, PCSX2's own `textures` for instance.

### Making your own

Turn "Dump textures" on and play (it takes effect at the next level). Each level's textures are written to `textures/<version>/dumps`.
Edit them and put them in `replacements` with the same name.

---

## How it works

### 4-byte pointers in a 64-bit program

The game's structures, its data and the levels of `GAME.BF` are memory images that hold 32-bit
pointers. So the game's code keeps 4-byte pointers:

- `tools/native/ptr32.py` turns every `*` of a type into `* __ptr32 __uptr`, a clang extension, using
  libclang. With that, pointers stored in memory keep 4 bytes and structures keep their PS2 layout
  (`layouts.py` checks it).
- The program is linked at an address aligned on 4 GB (`0x200000000`), so a 4-byte pointer is an
  offset from the program's base. `tools/native/base32.py` makes every load and store through such a
  pointer use base + offset. On macOS the program starts itself again without ASLR to get that alignment.
- `tools/native/irfix.py` repairs the LLVM IR that the back end cannot emit as is: 32-bit pointers in
  static data, calls through 32-bit pointers, `memcpy`…

### The game's memory at the PS2's addresses

The program holds a zone whose offsets from its base are the PS2's addresses
(`tools/native/zone.py`, `host/native_mem.c`). At start, `host/complete.c` copies the player's
`SLUS_201.38` there, as the console's loader did, so the data and the pointers it holds are right as they
are. Each name of the game's data becomes base + its PS2 address. A call through a pointer goes through
`revo_code`, which finds the native function for a PS2 address.

The program as built holds none of the game. On its first start it writes `revolution-full` next to
itself, with the zone already filled from the player's copy. That copy never reads `SLUS_201.38` again
and is started instead from then on (`REVO_FULL=off` turns this off).

```
decomp/src (the game's C, 230 TUs)
   │  tools/guest_build.py    preprocessed with PC_PORT; hostify turns the inline
   │                          assembly (VU0, FPU, MMI) into C
   ▼
build/guest/host/*.i
   │  tools/native/build_native.py:
   │    ptr32.py → clang (LLVM IR) → zone.py → irfix.py → base32.py → clang (asm) → rva.py
   ▼
build/native/obj/*.o            + tools/native/snd_native.py (the sound driver, the same way)
   │  tools/native/glue_native.py   the glue between the game and the host
   │                                (C runtime, graphics driver, PC layer)
   │  llvm-objcopy --redefine-syms
   ▼
ninja + clang/clang++: host/ + gli/ + platform/ + Dear ImGui + zone + glue
   ▼
build/native/revolution(.exe)
```

### CI

The GitHub CI (`.github/workflows/checks.yml`) runs at each push:
- ps2-code: `tools/check_ps2.py` checks that the PS2 code of `decomp/` and `ubisound/` is the original one once the `PC_PORT` blocks are taken out, and that no game data is committed.
- windows: build with MSYS2 CLANG64 then `tools/package.py` (the release zip).
- macos: build on macOS 15 (arm64).
- linux: build on Ubuntu 24.04 (x86-64).

---

## Building

### Requirements

This project requires: python3, libclang, clang++, lld, LLVM, ninja, pkg-config, SDL2, ffmpeg, Vulkan and glslang.
The build doesn't need the game.

Windows: MSYS2, CLANG64 environment:

```sh
pacman -S mingw-w64-clang-x86_64-{clang,lld,llvm,ninja,python,pkgconf,sdl2-compat,ffmpeg,vulkan-headers,vulkan-loader,glslang,zlib} git
python build.py build
```

MSYS2's clang package holds the libclang bindings, then the DLLs the program needs are copied next to it.

For a release, build the FFmpeg it ships first: `python tools/build_ffmpeg.py` (once, it needs MSYS2's `make`).
MSYS2's FFmpeg is built under the GPL; this one is only what the port uses (the MPEG-2 decoder of the videos),
under the LGPL, and `build.py` takes it when it's there. `tools/package.py` won't ship a GPL FFmpeg.

macOS (Apple Silicon): Homebrew.

```sh
brew install llvm ninja sdl2 ffmpeg pkg-config molten-vk glslang unifdef python
"$(brew --prefix)/bin/python3" build.py build
```

(note: it uses Homebrew's Python, the one Homebrew's LLVM has its clang bindings for)

Linux (Ubuntu 24.04, x86-64):

```sh
sudo apt install clang-20 lld-20 llvm-20 python3-clang-20 libclang-20-dev ninja-build pkg-config libsdl2-dev libavcodec-dev libavutil-dev libvulkan-dev glslang-tools unifdef zlib1g-dev
/usr/bin/python3 build.py build
```

For a program that starts on other distributions, build the FFmpeg the release ships first:
`CC=clang-20 /usr/bin/python3 tools/build_ffmpeg.py` (once). `build.py` then links to it rather than to the
system's (`libavcodec-dev` and `libavutil-dev` aren't needed anymore) and copies its libraries next to the program,
which finds them there.

(note: it needs clang 20, the default clang 18 of Ubuntu 24.04 fails on the game's C, and it uses the system's Python, the one `python3-clang-20` is for)

### Commands

```sh
python3 build.py build [--game usa|pal|jpn|kor|all] [--assets <game folder>]   # → build/native/revolution(.exe)
python3 build.py run   [--game ...] [--assets <game folder>]   # runs the game (default: the last build's folder)
```

`--game` (or `REVO_GAME`) is the game's version, `usa` by default; `all` builds the four. The US one is built in
`build/`, the others in `build/<game>/`. The US program holds the programs of the other versions built before it
(deflated, without their debug information: `build/native/embedded/`), so `--game all` builds it last and it is
the only file to ship; it writes the one a disc needs next to itself (`host/game_version.c`).

### The game's versions

The four versions build from the same C (`decomp/src`, with the decomp's `VERSION_USA`, `VERSION_PAL`,
`VERSION_JPN` and `VERSION_KOR`), each with its names and addresses in `decomp/config/<game>/`. These are the
decomp's own files, copied as they are, plus `revo.port_syms.txt`: the names the PC build needs that the
decomp's config doesn't have. `tools/native/zone.py --add` writes the US ones, then
`tools/native/port_names.py` places them in the other versions (with the decomp's PS2 builds of those versions,
`decomp/build/<executable>.elf`, when they're there). `tools/game.py` holds the versions, and a name that spells a
US address (`D_00393412`, `func_00153800`, the addresses of `gli/driver.h`) is taken to that version's.

What differs from one version to the other on PC, as on the console:

- PAL: 50 Hz. The console's vertical blank is 20 ms and the engine's clock steps by 1/50 s (the game's
  `REVO_FRAME_RATE`, which the native driver gives it too: `gli/open.c`), so the 60 fps option gives 50 fps there.
  Its frame is 512x512 (`g_lVIDEO_WantedWidth`/`Height`), not 640x448 (`gli/render.h`, and the shaders through
  build.py). It has no CD retry icon (`GAME_VARS_SOME` in `host/game_vars.h`).
- Japanese: its text is Japanese whatever the system's language (`pc_language`), it shows its memory card
  screens at start (the card is a folder: `pc_save_list`), and it doesn't play its RenderWare logo movie at start
  (it has its own IPU player for it, `VID_Logo_inv`, which the port leaves out).
- Each version has its own memory card folder (`memcard0`, `memcard0-pal`...): the saves' folders are named after
  the disc's product code (`REVO_PRODUCT_DIRECTORY`).

The versions other than the US one move the game's data by 8 bytes at times: an access clang takes to be
16-aligned is said as aligned as the data's address is (`tools/native/zone.py`).

`--assets` (or `REVO_ASSETS`) is optional. With the game's files, and with the decomp's PS2 build
(its `build/SLUS_201.38.elf` and `asm/data`, put in `decomp/`), the build also runs `tools/check_tables.py`,
which checks the game's tables of functions against the C's types.

### Tools

| Script | What it does |
|---|---|
| `tools/bigfile.py list / unpack / extract` | Lists, unpacks or extracts the files of `GAME.BF` |
| `tools/native/link_plan.py`, `undefined.py` | Who gives each symbol the game's objects need |
| `tools/native/layouts.py` | Checks that every structure keeps its PS2 layout |
| `tools/native/zone.py --add` | Adds the names the PC build needs to `decomp/config/revo.symbol_addrs.txt` |

Build variables: `CC`, `CXX`, `REVO_LLVM`, `REVO_CLANG`, `REVO_NATIVE_TARGET` (`windows`, `mac` or `linux`),
`REVO_NATIVE_OPT`, `REVO_NATIVE_CFLAGS`, `REVO_SDL2_CONFIG`, `REVO_PKG_CONFIG`, `REVO_VULKAN_INCLUDE`,
`REVO_GLSLANG`, `VULKAN_SDK`, `REVO_VERSION` (the port's version), `REVO_GAME` (the game's version, as `--game`),
`REVO_POOL=threads` (the units are built in threads instead of a process for each core: to debug a unit).

### The decomp's PS2 build (optional)

It only serves as a check for above and work on the decompilation itself, and it's in its own repo: [rayman-revolution-decomp](https://github.com/got4n/rayman-revolution-decomp) (`tools/setup_external_tools.py --download` downloads the EE compiler, Slinky and objdiff there).

### Windows packaging

```sh
python tools/package.py [--version 0.2.0]
```

This python script writes:
- a portable zip, with one program: `revolution.exe` holds the other versions' (`build.py build --game all`
  first), checked like it before they're embedded
- `SHA256SUMS.txt` and `files.txt` (the SHA-256 of every file, for the updater)

They're written to `dist/`, with the licenses of the MSYS2 DLLs.
The script stops on any file of the game, on `build_info.json`, on a path of this machine found in the program, or on any bytes of the game's executable found in it.

The version comes from the git tag (`git tag v0.2.0`) or from `REVO_VERSION`, and `--version` has to be the same as the program's.

## Things I'd like to improve
- The right stick camera may be buggy, and vibration is experimental: it only happens when Rayman gets hit or dies.
- The cheats are kind of broken right now, hopefully this can be fixed soon.
- A draw distance above x2 shows some of the game's hacks.
- There might be more stuff I haven't noticed, tell me!
- There's one level that runs at 30fps, 60fps interpolated (the Bonus level) because it runs too fast otherwise.


## License and credits

- No license is granted. The PC port's own code (`host/`, `gli/`, `platform/`, `tools/`, `build.py`) is © its
  authors, all rights reserved. The decompiled code (`decomp/`, `ubisound/`) is derived from Rayman Revolution,
  © Ubisoft: no rights to the game or its code are granted or claimed. Rayman is a trademark of Ubisoft; this
  project is neither affiliated with nor endorsed by Ubisoft.
- OpenGOAL for showing how to deal with 32 bit pointers.
- The decompilation's credits:
  - the [Rayman 3 decompilation](https://github.com/LawlessCowboy/ray3) project for helping with matching some stuff quicker.
  - the creators of all the amazing (human-made!) tools/resources used here:
  [splat](https://github.com/ethteck/splat),
  [spimdisasm](https://github.com/Decompollaborate/spimdisasm),
  [rabbitizer](https://github.com/Decompollaborate/rabbitizer),
  [Slinky](https://github.com/decompals/slinky),
  [objdiff](https://github.com/encounter/objdiff),
  [decomp.me compilers](https://github.com/decompme/compilers),
  [decomp-permuter](https://github.com/simonlindholm/decomp-permuter),
  [Ninja](https://github.com/ninja-build/ninja)

 - the [PCSX2](https://github.com/PCSX2/pcsx2) developers for helping a lot with the debugger.
- Dear ImGui for the in-game settings menu.
- The texture packs: PCSX2 for the names, [xxHash](https://github.com/Cyan4973/xxHash) (BSD 2-Clause),
  [stb](https://github.com/nothings/stb)'s stb_image and stb_image_write and [bcdec](https://github.com/iOrange/bcdec)
  (both MIT or public domain), in `third_party/`.
- The Windows and Linux releases ship FFmpeg's `avcodec` and `avutil` under the LGPL version 2.1 or later, built
  from its unchanged source with only the MPEG-2 decoder (`tools/build_ffmpeg.py`); the Windows one also ships
  MSYS2's other DLLs, each under its own license.
- The DLLs' licenses are in `THIRD_PARTY_NOTICES.txt` and `licenses/` in the zip.


## Environment variables

| Variable | Effect |
|---|---|
| `REVO_ASSETS` | The game's image or folder (as the first argument) |
| `REVO_SETTINGS` | A settings file to use instead of `settings.ini` |
| `REVO_MEMCARD` | A memory card folder to use |
| `REVO_RESOLUTION` | Internal resolution in % at start |
| `REVO_WINDOW` | Window size, e.g. `1920x1080` |
| `REVO_VSYNC=fifo` | Forces the FIFO present mode (V-Sync) |
| `REVO_MODS` | Just the regular mods (they need to be separated with commas) so: `60fps`, `widescreen`, `interpolation`, `autosave`… |
| `REVO_BF_DIR` | A folder whose files replace `GAME.BF`'s (`off` to turn it off) |
| `REVO_TEXTURES` | The texture packs' folder to use instead of `textures` |
| `REVO_FULL=off` | Does not write or start `revolution-full` |
| `REVO_UPDATE=off` | No update check |
| `REVO_MUTE=1` | No sound |
| `REVO_VULKAN_LIBRARY` | The Vulkan library to load, if it isn't found by itself |

All the mods for `REVO_MODS`: `diagonal`, `right_stick`, `60fps`, `widescreen`, `widescreen_1610`, `interpolation`, `smooth`, `skip_cutscenes`, `skip_dialogues`, `short_loading`, `autosave`, `level_music`. The ones not in the list are off for that run, and `REVO_MODS=off` turns them all off.
