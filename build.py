#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import os
import shutil
import subprocess
import sys
from pathlib import Path

# The game's version (tools/game.py) is read when the tools are imported: --game is taken first.
for _k, _arg in enumerate(sys.argv):
    if _arg == "--game" and _k + 1 < len(sys.argv):
        os.environ["REVO_GAME"] = sys.argv[_k + 1]
    elif _arg.startswith("--game="):
        os.environ["REVO_GAME"] = _arg.split("=", 1)[1]
ALL_GAMES = os.environ.get("REVO_GAME") == "all"
if ALL_GAMES:
    os.environ.pop("REVO_GAME")
sys.path.insert(0, str(Path(__file__).resolve().parent / "tools" / "native"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import game  # noqa: E402
import zone  # noqa: E402

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT / "tools"
CONFIG = ROOT / "config"
DECOMP = ROOT / "decomp"
UBISOUND = ROOT / "ubisound"
HOST = ROOT / "host"
GLI = ROOT / "gli"
PLATFORM = ROOT / "platform"
IMGUI = ROOT / "third_party" / "imgui"
GAME = game.ACTIVE
BUILD = GAME.build
NATIVE = BUILD / "native"

def host_arch() -> str:
    if sys.platform == "darwin":
        r = subprocess.run(["sysctl", "-n", "hw.optional.arm64"], capture_output=True, text=True)
        if r.stdout.strip() == "1":
            return "arm64"
    return subprocess.run(["uname", "-m"], capture_output=True, text=True).stdout.strip()

def prefer_native_tools() -> None:
    if sys.platform == "darwin" and Path("/opt/homebrew/bin").is_dir() and host_arch() == "arm64":
        os.environ["PATH"] = "/opt/homebrew/bin:" + os.environ.get("PATH", "")
    if zone.target.LINUX:
        # One LLVM for every step, the one tools/native/target.py takes (apt's newest: clang 18 is too old).
        os.environ.setdefault("REVO_CLANG", zone.target.CLANG)
        os.environ.setdefault("CC", zone.target.CLANG)
        os.environ.setdefault("CXX", zone.target.tool("clang++"))

def find_tool(name: str, env_var: str, candidates: list[Path]) -> str:
    if os.environ.get(env_var):
        return os.environ[env_var]
    for c in candidates:
        if c.exists():
            return str(c)
    found = shutil.which(name)
    if found:
        return found
    sys.exit(f"{name} not found: install it or set {env_var}")

def run(cmd: list, quiet: bool = False, **kw) -> None:
    if not quiet:
        print("+", " ".join(str(c) for c in cmd[:6]), "..." if len(cmd) > 6 else "")
    r = subprocess.run([str(c) for c in cmd], **kw)
    if r.returncode:
        sys.exit(f"step failed ({r.returncode}): {cmd[0]}")

def sdl2_flags() -> tuple[str, str]:
    if sys.platform == "win32" and not os.environ.get("REVO_SDL2_CONFIG"):
        cflags, libs = pkg_config("sdl2")
        libs = " ".join(w for w in libs.split() if w not in ("-lmingw32", "-lSDL2main", "-mwindows"))
        return cflags + " -DSDL_MAIN_HANDLED", libs
    sdl = sdl2_config()
    return (subprocess.run([sdl, "--cflags"], capture_output=True, text=True).stdout.strip(),
            subprocess.run([sdl, "--libs"], capture_output=True, text=True).stdout.strip())

def ninja_path(p) -> str:
    return str(p).replace("$", "$$").replace(":", "$:").replace(" ", "$ ")

def sdl2_config() -> str:
    if os.environ.get("REVO_SDL2_CONFIG"):
        return os.environ["REVO_SDL2_CONFIG"]
    if sys.platform == "darwin" and host_arch() == "arm64" and Path("/opt/homebrew/bin/sdl2-config").exists():
        return "/opt/homebrew/bin/sdl2-config"
    return shutil.which("sdl2-config") or "sdl2-config"

def lgpl_ffmpeg():
    """tools/build_ffmpeg.py's FFmpeg (LGPL, the decoder the port uses), when it is built: the Windows release's."""
    sys.path.insert(0, str(TOOLS))
    import build_ffmpeg
    shipped = sys.platform == "win32" or sys.platform.startswith("linux")
    return build_ffmpeg if shipped and build_ffmpeg.built() else None

def pkg_config(*packages: str) -> tuple[str, str]:
    tool = os.environ.get("REVO_PKG_CONFIG") or shutil.which("pkg-config") or "/opt/homebrew/bin/pkg-config"
    ff = lgpl_ffmpeg()
    if ff:
        os.environ["PKG_CONFIG_PATH"] = os.pathsep.join(
            [str(ff.pkgconfig_dir())] + [p for p in os.environ.get("PKG_CONFIG_PATH", "").split(os.pathsep) if p])

    def ask(flag: str) -> str:
        p = subprocess.run([tool, flag, *packages], capture_output=True, text=True)
        if p.returncode:
            sys.exit(f"pkg-config: {' '.join(packages)} not found ({p.stderr.strip()})")
        return p.stdout.strip()
    return ask("--cflags"), ask("--libs")

def vulkan_tools() -> tuple:
    found = None
    dirs = [os.environ.get("REVO_VULKAN_INCLUDE"), "/opt/homebrew/opt/molten-vk/libexec/include",
            "/usr/local/opt/molten-vk/libexec/include", "/opt/homebrew/include", "/usr/local/include",
            "/usr/include"]
    if sys.platform == "win32":
        cc = shutil.which(os.environ.get("CC", "clang"))
        dirs[1:1] = [os.environ.get("VULKAN_SDK") and str(Path(os.environ["VULKAN_SDK"]) / "Include"),
                     cc and str(Path(cc).resolve().parent.parent / "include")]
    for d in dirs:
        if d and (Path(d) / "vulkan" / "vulkan.h").exists():
            found = Path(d)
            break
    glslang = os.environ.get("REVO_GLSLANG") or shutil.which("glslangValidator")
    if not glslang and Path("/opt/homebrew/bin/glslangValidator").exists():
        glslang = "/opt/homebrew/bin/glslangValidator"
    if not found or not glslang:
        sys.exit("build.py: the Vulkan headers and glslangValidator are needed (the Vulkan SDK, MSYS2's "
                 "vulkan-headers and glslang, or apt's libvulkan-dev and glslang-tools; REVO_VULKAN_INCLUDE and "
                 "REVO_GLSLANG point to them)")
    return found, glslang

SHADERS = ("native.vert", "native.frag", "rich.vert", "rich.frag", "present.vert", "present.frag", "overlay.vert",
           "overlay.frag")
# Built a second time with MSAA defined, as <name>_msaa_frag.
MSAA_SHADERS = ("native.frag", "rich.frag")

def vulkan_rules(lines: list, vk_include, glslang) -> tuple[str, str]:
    out = BUILD / "gen" / "shaders"
    common = ninja_path(GLI / "shaders" / "state.glsl")
    # The game's frame of the version (gli/render.h): 512x512 for the PAL one.
    frame = "-DGS_WIDTH=512.0 -DGS_HEIGHT=512.0" if GAME.name == "pal" else "-DGS_WIDTH=640.0 -DGS_HEIGHT=448.0"
    quiet = (f"cmd /c {glslang} -V {frame} $defines $in --vn $var -o $out > nul" if sys.platform == "win32"
             else f"{glslang} -V {frame} $defines $in --vn $var -o $out > /dev/null")
    lines.append(f"rule spirv\n  command = {quiet}\n  description = SPIRV $in")
    headers = []
    for name, msaa in [(n, False) for n in SHADERS] + [(n, True) for n in MSAA_SHADERS]:
        var = name.replace(".", "_msaa_" if msaa else "_")
        h = out / (var + ".h")
        lines.append(f"build {ninja_path(h)}: spirv {ninja_path(GLI / 'shaders' / name)} | "
                     f"{common}\n  var = {var}" + ("\n  defines = -DMSAA" if msaa else ""))
        headers.append(ninja_path(h))
    return f"-I{vk_include} -I{out}", " | " + " ".join(headers)

def system_libs() -> str:
    if sys.platform == "win32":
        return "-lpthread -lshell32 -lole32 -lcomdlg32 -lwinhttp -lbcrypt -lz"
    return "-lpthread -ldl -lz"

def embedded_source(gen: Path) -> tuple[Path, list[Path]]:
    """gen/embedded.c: the other versions' programs in the US one, deflated (host/game_version.c writes the one a
    disc needs next to it). Only in the US program, and only those built before it (build.py build --game all builds
    them first): the program then is the only file to ship."""
    import zlib
    src = gen / "embedded.c"
    parts, deps = [], []
    if GAME.name == game.DEFAULT:
        for g in game.GAMES.values():
            if g.name == game.DEFAULT:
                continue
            built = executable(g)
            if not built.exists():
                continue
            z = NATIVE / "embedded" / f"{g.program}.z"
            z.parent.mkdir(parents=True, exist_ok=True)
            stripped = z.with_suffix(built.suffix or ".bin")
            if not z.exists() or z.stat().st_mtime < built.stat().st_mtime:
                # Without its debug information, as tools/package.py ships the programs.
                shutil.copyfile(built, stripped)
                strip_tool = shutil.which(zone.target.tool("llvm-strip")) or shutil.which("llvm-strip")
                if strip_tool:
                    subprocess.run([strip_tool, "--strip-debug", str(stripped)], check=True)
                z.write_bytes(zlib.compress(stripped.read_bytes(), 9))
            raw = stripped.read_bytes()
            parts.append((g.name, z, z.stat().st_size, len(raw)))
            deps.append(z)
    if sys.platform == "darwin":
        section, prefix = "__TEXT,__const", "_"
    elif sys.platform == "win32":
        section, prefix = '.rdata,\\"dr\\"', ""
    else:
        section, prefix = '.rodata,\\"a\\"', ""
    lines = ['#include "runtime.h"', ""]
    for k, (name, z, size, raw) in enumerate(parts):
        path = z.as_posix().replace('"', '\\"')
        lines += [f'__asm__(".section {section}\\n.p2align 4\\n.globl {prefix}revo_embedded_{k}\\n'
                  f'{prefix}revo_embedded_{k}:\\n.incbin \\"{path}\\"\\n.text\\n");',
                  f"extern const unsigned char revo_embedded_{k}[];"]
    rows = "".join(f'    {{"{name}", revo_embedded_{k}, {size}u, {raw}u}},\n'
                   for k, (name, _, size, raw) in enumerate(parts))
    lines += ["", f"const RevoEmbedded revo_embedded[] = {{\n{rows}    {{0, 0, 0, 0}}}};",
              f"const int revo_embedded_count = {len(parts)};", ""]
    text = "\n".join(lines)
    if not src.exists() or src.read_text() != text:
        gen.mkdir(parents=True, exist_ok=True)
        src.write_text(text)
    return src, deps

def port_version() -> str:
    v = os.environ.get("REVO_VERSION", "").strip()
    if not v:
        try:
            r = subprocess.run(["git", "describe", "--tags", "--always", "--dirty"], cwd=ROOT,
                               capture_output=True, text=True)
            v = r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else "dev"
        except FileNotFoundError:
            v = "dev"
    v = v[1:] if re.match(r"v\d", v) else v
    if not re.fullmatch(r"[A-Za-z0-9._+-]{1,64}", v):
        sys.exit(f"REVO_VERSION {v!r}: letters, digits and . _ + - only")
    return v

def write_version(gen: Path) -> None:
    h = gen / "revo_version.h"
    # The port's version, and the game's version this program is for (host/game_version.c).
    text = (f'#define REVO_VERSION "{port_version()}"\n'
            f'#define REVO_GAME "{GAME.name}"\n#define REVO_GAME_{GAME.name.upper()} 1\n')
    if not h.exists() or h.read_text() != text:
        gen.mkdir(parents=True, exist_ok=True)
        h.write_text(text)

WINDOWS_IMAGE_BASE = 0x200000000

def write_ninja(gen: Path, out: Path, game_objs: list[Path]) -> Path:
    cc = os.environ.get("CC", "clang")
    cxx = os.environ.get("CXX", "clang++")
    sdl_cflags, sdl_libs = sdl2_flags()
    av_cflags, av_libs = pkg_config("libavcodec", "libavutil")
    inc = f"-I{HOST} -I{gen}"
    extra = f"-ffile-prefix-map={ROOT.as_posix()}=. -ffile-prefix-map={ROOT}=. " + os.environ.get("REVO_EXTRA_CFLAGS", "")
    common = f"-ffp-contract=off -fno-delete-null-pointer-checks {extra} {inc}"
    if sys.platform == "win32":
        link = (f"{cxx} -Wl,--error-limit=0 @$out.rsp -o $out -Wl,--image-base={WINDOWS_IMAGE_BASE:#x} "
                f"-Wl,--disable-high-entropy-va -Wl,--disable-dynamicbase -Wl,--subsystem,windows "
                f"-Wl,--entry,mainCRTStartup {sdl_libs} {av_libs} {system_libs()}")
    elif sys.platform.startswith("linux"):
        # Not position independent, at a 4 GB aligned address: the 4-byte pointers are offsets from there. The
        # C runtime's start files are its position independent ones: the others reach their data with 32-bit
        # addresses, which cannot be above 4 GB.
        def crt(name: str) -> str:
            return subprocess.run([cxx, f"-print-file-name={name}"], capture_output=True, text=True).stdout.strip()
        start = " ".join(crt(n) for n in ("Scrt1.o", "crti.o", "crtbeginS.o"))
        end = " ".join(crt(n) for n in ("crtendS.o", "crtn.o"))
        script = ROOT / "tools" / "native" / "zone_linux.ld"
        rpath = "-Wl,--disable-new-dtags,-rpath,'$$ORIGIN'" if lgpl_ffmpeg() else ""
        link = (f"{cxx} -fuse-ld=lld -no-pie -nostartfiles -Wl,--image-base={zone.target.IMAGE_BASE:#x} "
                f"-Wl,-T,{script} {rpath} {start} "
                f"@$out.rsp -o $out {sdl_libs} {av_libs} {system_libs()} {end}")
    else:
        link = f"{cxx} @$out.rsp -o $out {' '.join(zone.MAC_LINK)} {sdl_libs} {av_libs} {system_libs()}"
    lines = [
        f"cflags = -O1 -g -w -fno-strict-aliasing {common} {sdl_cflags}",
        f"cxxflags = -O1 -g -w -std=c++17 {common} -I{IMGUI} -I{IMGUI / 'backends'} {sdl_cflags}",
        f"rule cc\n  command = {cc} $cflags -MMD -MF $out.d -c $in -o $out\n  depfile = $out.d\n  deps = gcc\n  description = CC $in",
        f"rule cxx\n  command = {cxx} $cxxflags -MMD -MF $out.d -c $in -o $out\n  depfile = $out.d\n  deps = gcc\n  description = CXX $in",
        f"rule link\n  command = {link}\n  rspfile = $out.rsp\n  rspfile_content = $in\n  description = LINK $out",
    ]
    vk_flags, vk_inputs = vulkan_rules(lines, *vulkan_tools())
    objs = []

    def add(rule: str, src: Path, flags: str = "") -> None:
        base = ROOT if src.is_relative_to(ROOT) else Path(src.anchor)
        o = NATIVE / "hostobj" / (src.relative_to(base).as_posix().replace("/", "_") + ".o")
        head = f"build {ninja_path(o)}: {rule} {ninja_path(src)}"
        var = "cxxflags" if rule == "cxx" else "cflags"
        if src.name == "render_vk.c":
            lines.append(f"{head}{vk_inputs}\n  cflags = $cflags {vk_flags}")
        elif flags:
            lines.append(f"{head}\n  {var} = ${var} {flags}")
        else:
            lines.append(head)
        objs.append(o)

    ui_flags = vk_flags.split(" ")[0] + " -DIMGUI_IMPL_VULKAN_NO_PROTOTYPES"
    for part in (HOST, GLI):
        for f in sorted(part.rglob("*.c")) + sorted(part.rglob("*.cpp")):
            add("cxx" if f.suffix == ".cpp" else "cc", f,
                (ui_flags + " " if f.name == "ui.cpp" else "") + f"-I{DECOMP / 'include' / 'PC'}")
    for name in ("imgui.cpp", "imgui_draw.cpp", "imgui_tables.cpp", "imgui_widgets.cpp",
                 "backends/imgui_impl_sdl2.cpp"):
        add("cxx", IMGUI / name)
    add("cxx", IMGUI / "backends" / "imgui_impl_vulkan.cpp", ui_flags)
    for f in sorted(PLATFORM.glob("*.c")):
        add("cc", f, f"-I{DECOMP / 'include' / 'PC'} {av_cflags}")
    lines.append("build host: phony " + " ".join(ninja_path(o) for o in objs))
    # The zone first: its offsets in the program are the PS2's addresses (tools/native/zone.py).
    zs = NATIVE / "zone" / "zone.s"
    zs.parent.mkdir(parents=True, exist_ok=True)
    if not zs.exists() or zs.read_text() != zone.zone_asm():
        zs.write_text(zone.zone_asm())
    zo = NATIVE / "hostobj" / "zone.s.o"
    lines.append(f"build {ninja_path(zo)}: cc {ninja_path(zs)}")
    objs.insert(0, zo)
    emb, emb_deps = embedded_source(gen)
    eo = NATIVE / "hostobj" / "embedded.c.o"
    lines.append(f"build {ninja_path(eo)}: cc {ninja_path(emb)}"
                 + (" | " + " ".join(ninja_path(d) for d in emb_deps) if emb_deps else ""))
    objs.append(eo)
    glue = NATIVE / "glue"
    for src in (glue / "glue.c", glue / "glue.s"):
        o = NATIVE / "hostobj" / (src.name + ".o")
        lines.append(f"build {ninja_path(o)}: cc {ninja_path(src)}")
        objs.append(o)
    script = ROOT / "tools" / "native" / "zone_linux.ld"
    lines.append(f"build {ninja_path(out)}: link " + " ".join(ninja_path(o) for o in objs + game_objs)
                 + (f" | {ninja_path(script)}" if sys.platform.startswith("linux") else ""))
    lines.append(f"default {ninja_path(out)}")
    nf = NATIVE / "build.ninja"
    nf.write_text("\n".join(lines) + "\n")
    return nf

def rename_game_objects() -> list[Path]:
    sys.path.insert(0, str(TOOLS / "native"))
    import link_plan
    import target
    link = NATIVE / "link"
    link.mkdir(parents=True, exist_ok=True)
    names = NATIVE / "glue" / "redefine.txt"
    # An object is renamed again only when it, or the names, changed since the last build.
    stamp = link / ".names"
    same_names = stamp.exists() and stamp.read_bytes() == names.read_bytes()
    objs = [o for o in sorted((NATIVE / "obj").glob("*.o")) if not o.name.startswith(link_plan.RW3)]
    out = []
    for o in objs:
        dst = link / (o.parent.name + "__" + o.name)
        if not (same_names and dst.exists() and dst.stat().st_mtime >= o.stat().st_mtime):
            run([target.tool("llvm-objcopy"), f"--redefine-syms={names}", o, dst], quiet=True)
        out.append(dst)
    for old in set(link.glob("*.o")) - set(out):
        old.unlink()
    shutil.copyfile(names, stamp)
    return out + sorted((NATIVE / "snd" / "final").glob("*.o"))

def assets_dir(a, required: bool = True) -> Path | None:
    given = a.assets or os.environ.get("REVO_ASSETS")
    if not given and (BUILD / "build_info.json").exists():
        given = json.loads((BUILD / "build_info.json").read_text()).get("assets")
    if not given and required:
        sys.exit("where are the game's files? --assets DIR (or REVO_ASSETS)")
    return Path(given).resolve() if given else None

def cmd_build(a) -> None:
    if ALL_GAMES:
        # Each version is a program of its own (tools/game.py): one build.py for each, the US one last (it is the
        # one that starts the others).
        for name in [*(g for g in game.GAMES if g != game.DEFAULT), game.DEFAULT]:
            args = [sys.executable, __file__, "build", "--game", name]
            if a.assets:
                args += ["--assets", a.assets]
            run(args)
        return
    assets = assets_dir(a, required=False)
    retail = assets / GAME.elf if assets else None
    if retail and not retail.exists():
        sys.exit(f"the retail executable not found: {retail} (see README.md)")
    # The decomp's PS2 build is only needed to check the tables of functions against the game (the US one: the
    # functions config/table_checked.txt names are that version's).
    ps2_build = GAME.name == game.DEFAULT and GAME.decomp_elf.exists() and (DECOMP / "asm" / "data").is_dir()
    NATIVE.mkdir(parents=True, exist_ok=True)
    gen = BUILD / "gen"
    py = sys.executable
    native = TOOLS / "native"

    run([py, TOOLS / "guest_build.py", "--decomp", DECOMP, "--out", BUILD / "guest",
         *(["--retail", retail] if retail else []),
         "--define", "PC_PORT", "--define", GAME.macro, "--driver-api", GLI / "driver.h"])
    if retail and ps2_build:
        run([py, TOOLS / "check_tables.py", "--decomp", DECOMP, "--c-functions", BUILD / "guest" / "c_functions.json",
             "--checked", CONFIG / "table_checked.txt"])
    else:
        print("without the game and the decomp's PS2 build, the tables of functions are not checked (check_tables.py)")
    run([py, native / "build_native.py"])
    run([py, native / "snd_native.py"])
    exe = executable()
    write_version(gen)
    run(["ninja", "-f", write_ninja(gen, exe, []), "host"], cwd=NATIVE)
    run([py, native / "glue_native.py"])
    game_objs = rename_game_objects()
    run(["ninja", "-f", write_ninja(gen, exe, game_objs)], cwd=NATIVE)
    if sys.platform == "win32":
        copy_dlls(exe)
        if not lgpl_ffmpeg():
            print("warning: MSYS2's FFmpeg (GPL) is used: tools/package.py won't ship it; python tools/build_ffmpeg.py")
    elif sys.platform.startswith("linux"):
        copy_shared_libraries(exe)
    if assets:
        (BUILD / "build_info.json").write_text(json.dumps({"assets": str(assets)}, indent=1) + "\n")
    if GAME.name != game.DEFAULT:
        # Next to the US program, which starts it for a disc of this version (host/game_version.c).
        main = executable(game.get(game.DEFAULT)).parent
        main.mkdir(parents=True, exist_ok=True)
        shutil.copy2(exe, main / exe.name)
        if sys.platform == "win32":
            copy_dlls(main / exe.name)
        elif sys.platform.startswith("linux"):
            copy_shared_libraries(main / exe.name)
        print(f"built {exe}, copied to {main}")
        return
    print(f"built {exe}")

def copy_dlls(exe: Path) -> None:
    cc = shutil.which(os.environ.get("CC", "clang"))
    if not cc:
        return
    bindir = Path(cc).resolve().parent
    objdump = shutil.which("objdump", path=str(bindir)) or shutil.which("llvm-objdump", path=str(bindir))
    if not objdump:
        print("warning: no objdump next to clang, the DLLs were not copied next to the program")
        return
    # The LGPL FFmpeg's DLLs before MSYS2's (tools/build_ffmpeg.py).
    ff = lgpl_ffmpeg()
    dirs = ([ff.PREFIX / "bin"] if ff else []) + [bindir]
    todo, seen, copied = [exe], set(), 0
    while todo:
        dep = todo.pop()
        p = subprocess.run([objdump, "-p", str(dep)], capture_output=True, text=True)
        names = [line.split("DLL Name:")[1].strip() for line in p.stdout.splitlines() if "DLL Name:" in line]
        if dep.name.lower() == "sdl2.dll" and b"SDL3.dll" in dep.read_bytes():
            names.append("SDL3.dll")
        for name in names:
            if name.lower() in seen:
                continue
            seen.add(name.lower())
            src = next((d / name for d in dirs if (d / name).exists()), bindir / name)
            if src.exists():
                dst = exe.parent / name
                if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
                    shutil.copy2(src, dst)
                copied += 1
                todo.append(src)
    print(f"{copied} DLLs next to {exe.name}")

def copy_shared_libraries(exe: Path) -> None:
    ff = lgpl_ffmpeg()
    if not ff:
        print("warning: the system's FFmpeg is used: the program won't start on a system with another version of "
              "it; python3 tools/build_ffmpeg.py, then build again")
        return
    for src in ff.shared_libraries():
        dst = exe.parent / src.name
        if dst.is_symlink():
            dst.unlink()
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
            shutil.copy2(src.resolve(), dst)
    print(f"{', '.join(s.name for s in ff.shared_libraries())} next to {exe.name}")

def executable(g: "game.Game | None" = None) -> Path:
    g = g or GAME
    return g.build / "native" / (g.program + (".exe" if sys.platform == "win32" else ""))

def cmd_run(a) -> None:
    exe = executable()
    if sys.platform == "win32":
        code = subprocess.run([str(exe), str(assets_dir(a))]).returncode
        if code:
            print(f"{exe.name} stopped with code {code & 0xFFFFFFFF:#010x}"
                  + (" (a DLL is missing: run build.py build again)" if code & 0xFFFFFFFF == 0xC0000135 else ""))
        sys.exit(code)
    os.execv(str(exe), [str(exe), str(assets_dir(a))])

def main() -> None:
    prefer_native_tools()
    ap = argparse.ArgumentParser(description="Build and run the PC port.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build build/native/revolution")
    b.add_argument("--assets", help="the game's files (also REVO_ASSETS)")
    b.add_argument("--game", default=GAME.name, choices=[*game.GAMES, "all"],
                   help="the game's version: usa (default), pal, jpn, kor, or all (also REVO_GAME)")
    b.set_defaults(fn=cmd_build)
    r = sub.add_parser("run", help="run the game")
    r.add_argument("--assets", help="default: the folder of the last build")
    r.add_argument("--game", default=GAME.name, choices=list(game.GAMES), help="the version's program to run")
    r.set_defaults(fn=cmd_run)
    a = ap.parse_args()
    a.fn(a)

if __name__ == "__main__":
    main()
