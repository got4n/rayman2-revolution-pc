#!/usr/bin/env python3
# The FFmpeg the Windows release ships: only what the port uses (platform/pc_movie.c decodes the game's MPEG-2
# videos), as shared libraries under the GNU LGPL version 2.1 or later. MSYS2's FFmpeg is built with --enable-gpl
# (x264, x265...): shipping it would put the whole package under the GPL, which the port isn't.
#
#   tools/build_ffmpeg.py         builds it into .toolchain/ffmpeg-<version>-lgpl (once)
#
# build.py takes it from there when it is built (its pkg-config files, its DLLs), and tools/package.py refuses to
# ship an FFmpeg built with --enable-gpl. macOS and Linux take the system's FFmpeg, which the port doesn't ship.
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "7.1.1"
URL = f"https://ffmpeg.org/releases/ffmpeg-{VERSION}.tar.xz"
# Checked against ffmpeg.org's signature (its release signing key, FCF986EA15E6E293A5644F10B4322F04D67658D8).
SHA256 = "733984395e0dbbe5c046abda2dc49a5544e7e0e1e2366bba849222ae9e3a03b1"
PREFIX = ROOT / ".toolchain" / f"ffmpeg-{VERSION}-lgpl"
CONFIGURE = [
    "--disable-everything", "--enable-decoder=mpeg2video", "--enable-parser=mpegvideo",
    "--disable-programs", "--disable-doc", "--disable-avformat", "--disable-avdevice", "--disable-avfilter",
    "--disable-swscale", "--disable-swresample", "--disable-network", "--disable-autodetect", "--disable-x86asm",
    "--enable-shared", "--disable-static",
]


def pkgconfig_dir() -> Path:
    return PREFIX / "lib" / "pkgconfig"


def built() -> bool:
    return (pkgconfig_dir() / "libavcodec.pc").exists()


def configure_line() -> str:
    return "./configure " + " ".join(CONFIGURE)


def license_text() -> Path:
    return PREFIX / "share" / "licenses" / "COPYING.LGPLv2.1"


def shared_libraries() -> list[Path]:
    import re
    return sorted(p for p in (PREFIX / "lib").glob("lib*.so.*") if re.fullmatch(r"lib(avcodec|avutil)\.so\.\d+", p.name))


def main() -> int:
    if built():
        print(f"FFmpeg {VERSION} (LGPL) already in {PREFIX.relative_to(ROOT).as_posix()}")
        return 0
    src_root = ROOT / ".toolchain" / "src"
    src_root.mkdir(parents=True, exist_ok=True)
    archive = src_root / f"ffmpeg-{VERSION}.tar.xz"
    if not archive.exists():
        print(f"downloading {URL}")
        with urllib.request.urlopen(URL) as r, open(archive.with_suffix(".part"), "wb") as f:
            shutil.copyfileobj(r, f)
        archive.with_suffix(".part").replace(archive)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if not SHA256:
        sys.exit(f"{archive.name}: SHA-256 {digest}; check it against ffmpeg.org's signature, then pin it (SHA256)")
    if digest != SHA256:
        archive.unlink()
        sys.exit(f"{archive.name}: SHA-256 {digest}, not {SHA256}")
    src = src_root / f"ffmpeg-{VERSION}"
    if src.exists():
        shutil.rmtree(src)
    with tarfile.open(archive) as t:
        t.extractall(src_root, filter="data")
    # configure is a shell script: MSYS2's sh on Windows. The compiler is the one the port builds with.
    cc = os.environ.get("CC") or ("clang" if shutil.which("clang") or sys.platform == "win32" else "cc")
    prefix = PREFIX.as_posix()
    if sys.platform == "win32" and len(prefix) > 2 and prefix[1] == ":":
        prefix = "/" + prefix[0].lower() + prefix[2:]
    run = lambda *cmd: subprocess.run(list(cmd), cwd=src, check=True)
    run("sh", "./configure", f"--prefix={prefix}", f"--cc={cc}", *CONFIGURE)
    run("make", f"-j{os.cpu_count() or 4}")
    run("make", "install")
    license_text().parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / "COPYING.LGPLv2.1", license_text())
    if not built():
        sys.exit("FFmpeg did not install its pkg-config files")
    print(f"FFmpeg {VERSION} (LGPL, {configure_line()}) in {PREFIX.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
