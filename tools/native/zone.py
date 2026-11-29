#!/usr/bin/env python3
# The game's memory as the PS2 had it. The program holds a zone at the PS2's
# addresses: its offset in the program's block (host/native_mem.c) is the
# PS2 address, so the player's SLUS_201.38 is copied there as the console's
# loader copied it (host/complete.c), and the pointers it holds are right as
# they are. The game's C reaches its data there: each name of the game's data
# becomes the block's base plus its address, and a function's address taken in
# C is its PS2 address, as the data holds. A call through a pointer goes
# through revo_code (host/complete.c), which finds the native function for an
# address in the zone.
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools"))
import game
import target
from retail import base_name, resolve

DECOMP = ROOT / "decomp"
OUT = game.ACTIVE.build / "native" / "zone"
LO, SIZE = 0x100000, 0x440000

# The version's names (tools/game.py): decomp/config/<game> as the decomp has it, and revo.port_syms.txt.
CONFIG = game.ACTIVE.config
ELF = game.ACTIVE.decomp_elf
PORT_SYMS = CONFIG / "revo.port_syms.txt"
ENCODED = re.compile(r"(?:D|func|unk|dword|word|byte|off|flt|dbl|jpt|jtbl|loc)_[0-9A-Fa-f]{6,8}|D_[0-9A-Fa-f]+")

_symbols: dict[str, tuple[int, bool]] | None = None
_elf: dict[str, int] | None = None
missing: dict[str, int] = {}

def symbols() -> dict[str, tuple[int, bool]]:
    """The version's names (decomp/config/<game>: revo.symbol_addrs.txt, revo.port_syms.txt and the linker
    scripts): address, and whether a function."""
    global _symbols
    if _symbols is None:
        _symbols = {}
        for f in ("revo.symbol_addrs.txt", "revo.port_syms.txt"):
            if not (CONFIG / f).exists():
                continue
            for line in (CONFIG / f).read_text(errors="replace").splitlines():
                m = re.match(r"\s*(\w+)\s*=\s*0x([0-9A-Fa-f]+)\s*;(.*)$", line)
                if m and "ignore:true" not in m.group(3):
                    _symbols.setdefault(m.group(1), (int(m.group(2), 16), "type:func" in m.group(3)))
        aliases: dict[str, str | int] = {}
        for f in ("revo.port_syms.txt", "revo.undefined_syms.txt", "revo.undefined_syms_auto.txt",
                  "revo.undefined_funcs_auto.txt"):
            path = CONFIG / f
            if not path.exists():
                continue
            for line in path.read_text(errors="replace").splitlines():
                m = re.match(r"\s*(?:PROVIDE\()?\s*(\w+)\s*=\s*(0x[0-9A-Fa-f]+|\w+)\s*\)?\s*;", line)
                if m:
                    v = m.group(2)
                    aliases.setdefault(m.group(1), int(v, 16) if v.startswith("0x") else v)
        functions = {a for a, code in _symbols.values() if code}

        def target_of(name: str, depth: int = 0):
            if name in _symbols:
                return _symbols[name]
            v = aliases.get(name)
            if v is None and ENCODED.fullmatch(name):
                v = resolve(name, {})
            if v is None or depth > 8:
                return None
            if isinstance(v, int):
                return v, v in functions or name.startswith("func_")
            return target_of(v, depth + 1)

        for name in aliases:
            if name not in _symbols and (s := target_of(name)):
                _symbols[name] = s
    return _symbols

def elf_symbols() -> dict[str, int]:
    """The decomp's PS2 build, when it is there: to check the names above against."""
    global _elf
    if _elf is None:
        _elf = {}
        if ELF.exists():
            from elf32 import Elf32
            for s in Elf32(ELF).symbols():
                if s.name and s.shndx and s.bind != 0 and s.type in (0, 1, 2) and not s.name.endswith(".NON_MATCHING"):
                    _elf.setdefault(s.name, s.value)
    return _elf

def look(name: str) -> tuple[int, bool] | None:
    n = name.strip('"')
    if n.startswith("\\01"):
        n = n[3:]
        if target.MAC and n.startswith("_"):
            n = n[1:]
    t = symbols()
    for c in (n, base_name(n)):
        if c in t:
            return t[c]
    b = base_name(n)
    if ENCODED.fullmatch(b):
        # A name that spells an address spells a US one (retail.resolve gives the version's, or None).
        a = resolve(b, {})
        if a is not None:
            return a, b.startswith("func_")
    if b in elf_symbols():
        missing[b] = elf_symbols()[b]
    return None

def check() -> list[str]:
    """What the decomp's config says that its PS2 build does not."""
    elf = elf_symbols()
    return [f"{n} = {a:#x} in the config, {elf[n]:#x} in decomp/build" for n, (a, _) in sorted(symbols().items())
            if n in elf and elf[n] != a]

def in_zone(a: int) -> bool:
    return LO <= a < SIZE

NAME = r'(?:"[^"]+"|[-\w.$]+)'
EXTERNAL = re.compile(rf"^@({NAME}) = external\b.*\b(?:global|constant)\b")
DEFINED = re.compile(rf"^@({NAME}) = (?!external\b)((?:[\w()]+ )*?)(global|constant)\b")
FUNC = re.compile(rf"^(?:declare|define)\b[^@]*@({NAME})\(")
FP = re.compile(r"^(\s*)(%__revo_fp\d+) = (addrspacecast .*)$")

CALLEE = " to ptr addrspace(271))("
ALIGNED = re.compile(r"\balign (?:16|32|64)\b")

def at(a: int) -> str:
    return f"getelementptr (i8, ptr {target.IMAGE_BASE_IR}, i64 {a})"

def names_pattern(names, after: str) -> re.Pattern:
    alt = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return re.compile(r"(?<!blockaddress\()@(" + alt + r")" + after)

def skip(line: str) -> bool:
    return line.startswith(("!", "attributes", "declare", "define", "source_filename", "target "))

def rewrite(ir: str) -> tuple[str, dict]:
    """The game's data at its addresses, its functions' addresses as the PS2's."""
    data, funcs, out, info = {}, {}, [], {"taken": [], "data": [], "inits": []}
    for line in ir.split("\n"):
        m = EXTERNAL.match(line)
        if m:
            s = look(m.group(1))
            if s:
                data[m.group(1)] = s[0]
        m = DEFINED.match(line)
        if m:
            s = look(m.group(1))
            if s and in_zone(s[0]) and "internal" not in m.group(2) and "private" not in m.group(2):
                # The game's data written in the C: the C's value replaces the copy's at the start.
                init = f'"{m.group(1).strip(chr(34))}.revo_init"'
                info["inits"].append([init.strip('"'), s[0]])
                data[m.group(1)] = s[0]
                line = f"@{init} = " + line[m.end(1) + 3:]
        m = FUNC.match(line)
        if m:
            s = look(m.group(1))
            if s and in_zone(s[0]):
                funcs[m.group(1)] = s[0]
        out.append(line)
    text = "\n".join(out)
    if data:
        pat = names_pattern(data, r"(?![-\w.$])")
        lines = []
        for line in text.split("\n"):
            if not (skip(line) or EXTERNAL.match(line)):
                placed = [data[m.group(1)] for m in pat.finditer(line)]
                line = pat.sub(lambda m: at(data[m.group(1)]), line)
                # clang takes an array of 16 bytes or more to be 16-aligned, and reads it with aligned vector loads;
                # the game's data is where the version has it, 8-aligned only at times (the others than the US
                # one move it by 8): the access is said as aligned as the address is.
                low = min((a & -a for a in placed if a), default=16)
                if low < 16:
                    line = ALIGNED.sub(f"align {max(low, 1)}", line)
            lines.append(line)
        text = "\n".join(lines)
        info["data"] = sorted(n.strip('"') for n in data)
    if funcs:
        pat = names_pattern(funcs, r"(?![-\w.$(])")
        taken = set()

        def value(m: re.Match) -> str:
            # A call to a function through its address as a 4-byte pointer stays a call to it.
            if m.string.startswith(CALLEE, m.end()):
                return m.group(0)
            taken.add(m.group(1).strip('"'))
            return at(funcs[m.group(1)])

        text = "\n".join(line if skip(line) else pat.sub(value, line) for line in text.split("\n"))
        info["taken"] = sorted(taken)
    return text, info

NUMBER = re.compile(r'@"(0x[0-9A-Fa-f]+)"')

def numbers(ir: str) -> str:
    """A name that is a number (glue_native's .set "0x..."): the address itself. On Linux, where the program is
    position independent code, such a name would be reached through the GOT, which the assembler cannot read."""
    if not target.LINUX:
        return ir
    def one(m: re.Match) -> str:
        return f"inttoptr (i64 {int(m.group(1), 16)} to ptr)"
    return "\n".join(line if line.startswith("@") else NUMBER.sub(one, line) for line in ir.split("\n"))

def indirect(ir: str) -> str:
    """A call through a pointer: revo_code gives the native function of an address in the zone."""
    out = []
    for line in ir.split("\n"):
        m = FP.match(line)
        if m:
            ind, name, rest = m.groups()
            out += [f"{ind}{name}.raw = {rest}", f"{ind}{name} = call ptr @revo_code(ptr {name}.raw)"]
            continue
        out.append(line)
    text = "\n".join(out)
    if "@revo_code(" in text and not re.search(r"^declare [^\n]*@revo_code\(", text, re.M):
        text += "\ndeclare ptr @revo_code(ptr)\n"
    return text

def save(stem: str, info: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{stem}.json").write_text(json.dumps(info) + "\n")

def load_all() -> dict:
    out = {"taken": set(), "data": set(), "inits": []}
    for f in sorted(OUT.glob("*.json")):
        d = json.loads(f.read_text())
        out["taken"] |= set(d["taken"])
        out["data"] |= set(d["data"])
        out["inits"] += d["inits"]
    return out

def zone_asm() -> str:
    """The zone: first in the program, so that its offsets reach the PS2's addresses. Its bytes are in the
    file, zeros, so that the program can write a copy of itself with the game in it (host/complete.c)."""
    if target.MAC:
        return f'.section __DATA_CONST,__zone\n.globl _revo_zone\n.p2align 14\n_revo_zone:\n.space {SIZE:#x}\n'
    if target.LINUX:
        # Read-only data first in the link (zone.s.o is the first object): lld puts it right after the headers.
        return f'.section .revo_zone,"a",@progbits\n.globl revo_zone\n.p2align 12\nrevo_zone:\n.zero {SIZE:#x}\n'
    return f'.section .text,"xr"\n.globl revo_zone\n.p2align 12\nrevo_zone:\n.zero {SIZE:#x}\n'

MAC_LINK = ["-Wl,-rename_section,__TEXT,__text,__CODE,__text", "-Wl,-rename_section,__TEXT,__const,__CODE,__const",
            "-Wl,-rename_section,__TEXT,__cstring,__CODE,__cstring", "-Wl,-segprot,__CODE,rx,rx"]

def add_missing() -> int:
    """Add to config/<game>/revo.port_syms.txt the names of the decomp's build the PC build needs (zone.py --add)."""
    if not ELF.exists():
        sys.exit(f"needs the decomp's PS2 build ({ELF.relative_to(ROOT).as_posix()}) and "
                 f"{(game.ACTIVE.build / 'native' / 'll').relative_to(ROOT).as_posix()} (build.py build)")
    used = set()
    for f in sorted((game.ACTIVE.build / "native" / "ll").glob("*.ll")):
        if f.name.endswith(".fixed.ll"):
            continue
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            m = EXTERNAL.match(line) or DEFINED.match(line) or FUNC.match(line)
            if m:
                look(m.group(1))
    for v in re.findall(r"^\s*X\((\w+)\)", (ROOT / "host" / "game_vars.h").read_text(), re.M):
        look(v)
    from elf32 import Elf32
    kinds = {s.name: s.type for s in Elf32(ELF).symbols() if s.name}
    # The decomp's files stay as the decomp has them: the names go to revo.port_syms.txt.
    lines = PORT_SYMS.read_text(errors="replace").splitlines() if PORT_SYMS.exists() else [
        "// The names the PC build needs that the decomp's config does not have (tools/native/zone.py --add)."]
    known = set(symbols())
    new = [(a, n) for n, a in sorted(missing.items(), key=lambda x: x[1]) if n not in known]
    lines += [f"{n} = 0x{a:08X};" + (" // type:func" if kinds.get(n) == 2 else "") for a, n in new]
    PORT_SYMS.write_text("\n".join(lines) + "\n")
    print(f"decomp/config/{game.ACTIVE.name}: {len(new)} name(s) in revo.port_syms.txt")
    return 0

if __name__ == "__main__":
    if sys.argv[1:] != ["--add"]:
        sys.exit("zone.py --add: add the names the PC build needs to decomp/config/<game>/revo.port_syms.txt")
    raise SystemExit(add_missing())
