#!/usr/bin/env python3
# decomp/config/<game>/revo.port_syms.txt for the versions other than the US one: the names the PC build adds to
# the decomp's config (zone.py --add writes the US ones), at that version's addresses.
#
#   port_names.py [pal jpn kor]
#
# A name is placed, in this order: by the version's decomp config (nothing to add then), by the decomp's PS2 build
# of that version (decomp/build/<executable>.elf, its symbols), by another name the US config gives the same
# address (tools/game.py), and last inside an object both builds have, at the same offset. What is placed by none
# of these is listed, and left out: the PC build then says it misses it.
from __future__ import annotations

import bisect
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import game
from elf32 import Elf32

LINE = re.compile(r"\s*(\w+)\s*=\s*(0x[0-9A-Fa-f]+|\w+)\s*;(.*)$")
HEADER = "// The names the PC build needs that the decomp's config does not have (tools/native/zone.py --add)."


def elf_table(path: Path) -> tuple[dict[str, int], list[tuple[int, int, str]]]:
    """A decomp build's symbols: name -> address, and the objects (address, size, name) sorted."""
    names: dict[str, int] = {}
    objects: list[tuple[int, int, str]] = []
    if not path.exists():
        return names, objects
    for s in Elf32(path).symbols():
        if not s.name or not s.shndx or s.type not in (0, 1, 2) or s.name.endswith(".NON_MATCHING"):
            continue
        names.setdefault(s.name, s.value)
        if s.size:
            objects.append((s.value, s.size, s.name))
    objects.sort()
    return names, objects


def port(target: game.Game) -> int:
    usa = game.get(game.DEFAULT)
    src = usa.config / "revo.port_syms.txt"
    entries = []
    for line in src.read_text(errors="replace").splitlines():
        m = LINE.match(line)
        if m:
            entries.append((m.group(1), m.group(2), "type:func" in m.group(3)))
    known = game.names(target.name, port=False)
    usa_names = game.names(usa.name)
    elf, _ = elf_table(target.decomp_elf)
    usa_elf, usa_objects = elf_table(usa.decomp_elf)
    starts = [o[0] for o in usa_objects]
    # The US names the version places too (its config, its build), by US address.
    placed = {n: known.get(n, elf.get(n)) for n in usa_names if n in known or n in elf}
    by_address = sorted((a, n) for n, a in usa_names.items() if n in placed)
    if not elf:
        print(f"port_names: no {target.decomp_elf.relative_to(game.ROOT).as_posix()} (the decomp's PS2 build of "
              f"{target.name}): only the names of decomp/config/{target.name} place the port's", file=sys.stderr)

    def usa_address(n: str, v: str) -> int | None:
        if v.startswith("0x"):
            return int(v, 16)
        if v in usa_names or v in usa_elf:
            return usa_names.get(v, usa_elf.get(v))
        m = re.fullmatch(r"(?:%s)_([0-9A-Fa-f]{6,8})" % "|".join(game.ENCODED), v)
        return int(m.group(1), 16) if m else None

    def place(n: str, a: int | None) -> int | None:
        if n in elf:
            return elf[n]
        if a is None:
            return None
        b = game.from_usa(a, target)
        if b is not None:
            return b
        k = bisect.bisect_right(starts, a) - 1
        if k >= 0:
            start, size, owner = usa_objects[k]
            if start <= a < start + size and owner in elf:
                return elf[owner] + a - start
        # Between two names the version has, moved by the same: the data in between moved with them.
        k = bisect.bisect_right(by_address, (a, "￿")) - 1
        before = next((x for x in reversed(by_address[:k + 1]) if x[1] in placed), None)
        after = next((x for x in by_address[k + 1:] if x[1] in placed and x[0] > a), None)
        if before and after and after[0] - before[0] <= 0x100:
            d = placed[before[1]] - before[0]
            if placed[after[1]] - after[0] == d:
                return a + d
        return None

    out, lost = [HEADER, f"// {target.name}: written by tools/native/port_names.py from decomp/config/usa's."], []
    for n, v, func in entries:
        if n in known:
            continue
        if not v.startswith("0x") and (v in known or v in elf):
            out.append(f"{n} = {v};")
            continue
        b = place(n, usa_address(n, v))
        if b is None:
            lost.append(n)
            continue
        out.append(f"{n} = 0x{b:08X};" + (" // type:func" if func else ""))
    # The names only this version has (zone.py --add for it: the Japanese unit VID_Logo_inv's...) stay.
    path = target.config / "revo.port_syms.txt"
    ours = {n for n, _, _ in entries}
    if path.exists():
        for line in path.read_text(errors="replace").splitlines():
            m = LINE.match(line)
            if m and m.group(1) not in ours and m.group(1) not in known:
                out.append(line)
    path.write_text("\n".join(out) + "\n", newline="\n")
    print(f"decomp/config/{target.name}/revo.port_syms.txt: {len(out) - 2} name(s)"
          + (f", {len(lost)} not placed: {', '.join(lost)}" if lost else ""))
    return len(lost)


def main() -> int:
    names = sys.argv[1:] or [g for g in game.GAMES if g != game.DEFAULT]
    return 1 if sum(port(game.get(n)) for n in names) else 0


if __name__ == "__main__":
    raise SystemExit(main())
