#!/usr/bin/env python3
# Which retail version of the game the PC build is made for. The game's C reaches its data at the PS2's
# addresses (tools/native/zone.py), and those are not the same from one version to the other: each version is
# a program of its own, built from the same C with its VERSION_* macro and its own decomp/config/<game>.
#
# build.py build --game <name> (or REVO_GAME) picks it; the tools started by build.py read REVO_GAME.
# REVO_VERSION is the port's own version (the release), not the game's.
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECOMP = ROOT / "decomp"


@dataclass(frozen=True)
class Game:
    name: str       # usa, pal, jpn, kor: the decomp's --version
    elf: str        # the executable on the disc
    code: str       # the disc's product code
    region: str
    macro: str      # the decomp's VERSION_* macro
    sha1: str       # the retail executable's SHA-1

    @property
    def config(self) -> Path:
        return DECOMP / "config" / self.name

    @property
    def decomp_elf(self) -> Path:
        """The decomp's PS2 build of this version (optional: the checks of the tables use it)."""
        return DECOMP / "build" / f"{self.elf}.elf"

    @property
    def build(self) -> Path:
        """Where this version is built: build/ for the US one, as before, build/<game>/ for the others."""
        return ROOT / "build" if self.name == DEFAULT else ROOT / "build" / self.name

    @property
    def program(self) -> str:
        """The program's name, without .exe: revolution for the US version, revolution-<game> for the others."""
        return "revolution" if self.name == DEFAULT else f"revolution-{self.name}"


DEFAULT = "usa"
GAMES = {
    "usa": Game("usa", "SLUS_201.38", "SLUS-20138", "NTSC-U", "VERSION_USA", "33618569b7a1aa23300e9d1139510220189b3abe"),
    "pal": Game("pal", "SLES_500.44", "SLES-50044", "PAL", "VERSION_PAL", "425c777247a56b4d6d7120088c70d970c45cc41b"),
    "jpn": Game("jpn", "SLPS_250.29", "SLPS-25029", "NTSC-J", "VERSION_JPN", "876cd05c18b3daf52581c372ee53ae31eb128235"),
    "kor": Game("kor", "SLPM_675.19", "SLPM-67519", "NTSC-K", "VERSION_KOR", "e31d25ed16863a6f0d213a0677b6299242373b3d"),
}


def get(name: str) -> Game:
    if name not in GAMES:
        raise SystemExit(f"unknown game version {name!r} (known: {', '.join(GAMES)})")
    return GAMES[name]


def active() -> Game:
    return get(os.environ.get("REVO_GAME", "").strip() or DEFAULT)


ACTIVE = active()
USA = ACTIVE.name == DEFAULT

# The files of decomp/config/<game> that name addresses. revo.port_syms.txt holds the names the PC build needs
# that the decomp's config does not have (zone.py --add); the others are the decomp's, as it has them.
NAME_FILES = ("revo.symbol_addrs.txt", "revo.port_syms.txt", "revo.undefined_syms.txt",
              "revo.undefined_syms_auto.txt", "revo.undefined_funcs_auto.txt")
_LINE = re.compile(r"\s*(?:PROVIDE\()?\s*(\w+)\s*=\s*(0x[0-9A-Fa-f]+|\w+)\s*\)?\s*;(.*)$")


@lru_cache(maxsize=None)
def names(name: str, port: bool = True) -> dict[str, int]:
    """Every name of a version's config with an address (aliases followed); without revo.port_syms.txt's unless
    port."""
    g = get(name)
    direct: dict[str, int] = {}
    alias: dict[str, str] = {}
    for f in NAME_FILES:
        if f == "revo.port_syms.txt" and not port:
            continue
        p = g.config / f
        if not p.exists():
            continue
        for line in p.read_text(errors="replace").splitlines():
            m = _LINE.match(line)
            if not m or "ignore:true" in m.group(3):
                continue
            v = m.group(2)
            if v.startswith("0x"):
                direct.setdefault(m.group(1), int(v, 16))
            else:
                alias.setdefault(m.group(1), v)
    for n, v in alias.items():
        seen = 0
        while v in alias and seen < 8:
            v, seen = alias[v], seen + 1
        if n not in direct and v in direct:
            direct[n] = direct[v]
    return direct


@lru_cache(maxsize=None)
def _usa_by_address() -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    for n, a in names(DEFAULT).items():
        out.setdefault(a, []).append(n)
    return out


ENCODED = ("func", "D", "unk", "dword", "word", "byte", "off", "flt", "dbl", "jpt", "jtbl", "loc")


def from_usa(address: int, game: Game | None = None) -> int | None:
    """The address in a version of what is at a US address (a function or an object the decomp names): through
    the names the US config gives it, then the names that spell the US address (func_00153800...), which the
    other versions' configs define. None when no name of the version says where it is."""
    g = game or ACTIVE
    if g.name == DEFAULT:
        return address
    table = names(g.name)
    for n in _usa_by_address().get(address, []):
        if n in table:
            return table[n]
    for prefix in ENCODED:
        for n in (f"{prefix}_{address:08X}", f"{prefix}_{address:06X}", f"{prefix}_{address:X}"):
            if n in table:
                return table[n]
    return None


def from_usa_or_exit(address: int, what: str) -> int:
    a = from_usa(address)
    if a is None:
        raise SystemExit(f"{what}: the US address {address:#010x} has no name that decomp/config/{ACTIVE.name} "
                         "places (add it to its revo.port_syms.txt)")
    return a
