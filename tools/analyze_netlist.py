"""Analyse the flip-flops of a gate-level netlist written by extract_netlist.py.

Usage:
  python analyze_netlist.py cones                 each flip-flop's cone: gates and sources
  python analyze_netlist.py equations <ff> ...    next-state functions, as XOR-of-ANDs
      [--bit N]                                   ... with the bit counter fixed to N (0-10)
  python analyze_netlist.py constants <ff> ...    comparisons with constants in a cone
  python analyze_netlist.py map <out.png>         the die, coloured by block

The netlist is netlists/puzzle.v, the cell functions come from the Liberty
file (tools/fetch_pdk.sh), and the blocks and readable names come from
tools/puzzle_blocks.json. docs/11-puzzle-structure.md explains the method.

Terms
-----
cone      The gates between a flip-flop's D input and the flip-flops (and
          input ports) that feed it. Its "sources" are those flip-flops and
          ports. The cone computes the flip-flop's next value.
truth     Each cone is evaluated for every combination of its sources at
table     once: a Python int is used as a vector of bits, one bit per
          combination (row), so one AND of two ints evaluates a gate for all
          rows.
ANF       Algebraic normal form: the function as an XOR of AND terms, for
          example "s3 ^ I&b0". It comes from the truth table by the Moebius
          transform. Degree 1 (no AND terms) means a linear function, as in
          a CRC or LFSR.
phase     The puzzle works in two phases: while bits arrive (enable = 1,
          done = 0) and after the last bit (enable = 0, done = 1). Equations
          are printed separately for each phase, which removes enable and
          done from the formulas.
"""

import argparse
import collections
import json
import re
from pathlib import Path
from typing import NamedTuple

import klayout.db as db
import klayout.lay as lay

TOOLS = Path(__file__).resolve().parent
NETLIST = TOOLS.parent / "netlists" / "puzzle.v"
LIBERTY = TOOLS / "sky130_fd_sc_hd__tt_025C_1v80.lib"
BLOCKS = TOOLS / "puzzle_blocks.json"
OUTPUT_PINS = {"X", "Y", "Q", "Q_N", "HI", "LO"}
CELL_HEIGHT = 2.72  # um
MAX_SOURCES = 16  # truth tables up to 2^16 rows


class Cell(NamedTuple):
    kind: str  # e.g. "nand2_2"
    pins: dict[str, str]  # pin -> net
    x: float  # um, lower-left corner
    y: float


class Netlist(NamedTuple):
    cells: dict[str, Cell]  # instance name -> cell
    driver: dict[str, tuple[str, str]]  # net -> (instance, output pin)
    functions: dict[str, dict[str, str]]  # cell kind -> output pin -> Liberty function
    area: dict[str, float]  # cell kind -> um^2
    names: dict[str, str]  # instance -> readable name
    blocks: dict[str, list[str]]  # block -> flip-flops


def read_netlist() -> Netlist:
    """Read the netlist, the Liberty functions and areas, and the block table."""
    text = NETLIST.read_text()
    cells = {}
    for m in re.finditer(
        r" sky130_fd_sc_hd__(\w+) (u\d+) \((.*?)\);\s*// at \(([\d.-]+), ([\d.-]+)\) um",
        text,
        re.S,
    ):
        pins = dict(re.findall(r"\.(\w+)\(([^)]*)\)", m.group(3)))
        cells[m.group(2)] = Cell(m.group(1), pins, float(m.group(4)), float(m.group(5)))
    driver = {
        net: (name, pin)
        for name, cell in cells.items()
        for pin, net in cell.pins.items()
        if pin in OUTPUT_PINS
    }
    lib = LIBERTY.read_text()
    functions: dict[str, dict[str, str]] = {}
    area: dict[str, float] = {}
    for cm in re.finditer(r'\n    cell \("sky130_fd_sc_hd__(\w+)"\)', lib):
        end = lib.find("\n    cell (", cm.end())
        body = lib[cm.end() : end if end > 0 else len(lib)]
        if a := re.search(r"area : ([0-9.]+)", body):
            area[cm.group(1)] = float(a.group(1))
        for pm in re.finditer(
            r'\n        pin \("(\w+)"\) \{(.*?)\n        \}', body, re.S
        ):
            if f := re.search(r'function : "([^"]*)"', pm.group(2)):
                functions.setdefault(cm.group(1), {})[pm.group(1)] = f.group(1)
    table = json.loads(BLOCKS.read_text())
    blocks = {b: v["flipflops"] for b, v in table["blocks"].items()}
    return Netlist(cells, driver, functions, area, table["names"], blocks)


def is_flipflop(nl: Netlist, name: str) -> bool:
    return nl.cells[name].kind.startswith("df")


def label(nl: Netlist, net: str) -> str:
    """A readable name for a cone source: the flip-flop's name, or the port."""
    if net in nl.driver:
        name = nl.driver[net][0]
        return nl.names.get(name, name)
    return net


def stops(nl: Netlist, net: str) -> bool:
    """A cone stops at input ports, flip-flop outputs and tie cells."""
    if net not in nl.driver:
        return True
    name = nl.driver[net][0]
    return is_flipflop(nl, name) or nl.cells[name].kind == "conb_1"


def cone(nl: Netlist, net: str) -> tuple[set[str], set[str]]:
    """The gates (instance names) and the source nets of the cone of a net."""
    gates: set[str] = set()
    sources: set[str] = set()
    todo = [net]
    while todo:
        n = todo.pop()
        if stops(nl, n):
            sources.add(n)
            continue
        name = nl.driver[n][0]
        if name in gates:
            continue
        gates.add(name)
        todo += [m for p, m in nl.cells[name].pins.items() if p not in OUTPUT_PINS]
    return gates, sources


def truth_table(nl: Netlist, net: str, sources: list[str]) -> int:
    """Evaluate a net for every combination of its sources. Row r has source
    k equal to bit k of r; bit r of the result is the net's value in row r."""
    rows = 1 << len(sources)
    mask = (1 << rows) - 1
    value: dict[str, int] = {}
    for k, s in enumerate(sources):
        value[s] = sum(1 << r for r in range(rows) if r >> k & 1)

    def evaluate(n: str) -> int:
        if n in value:
            return value[n]
        name, pin = nl.driver[n]
        cell = nl.cells[name]
        if cell.kind == "conb_1":
            return mask if pin == "HI" else 0
        env = {p: evaluate(m) for p, m in cell.pins.items() if p not in OUTPUT_PINS}
        # Liberty syntax: "!" not, "&" and, "|" or "+" or. As Python on ints:
        # "!A" becomes "(mask ^ A)", so that it stays within the rows.
        expr = re.sub(r"!(\w+)", r"(mask ^ \1)", nl.functions[cell.kind][pin]).replace(
            "+", "|"
        )
        value[n] = int(eval(expr, {"mask": mask}, env)) & mask  # noqa: S307 - Liberty functions, not user input
        return value[n]

    return evaluate(net)


def restrict(
    table: int, sources: list[str], fixed: dict[str, int]
) -> tuple[int, list[str]]:
    """Fix some sources to 0 or 1 (a cofactor). Returns the smaller table."""
    keep = [s for s in sources if s not in fixed]
    result = 0
    for row in range(1 << len(keep)):
        full = sum(1 << sources.index(s) for s, v in fixed.items() if v)
        full |= sum(1 << sources.index(s) for k, s in enumerate(keep) if row >> k & 1)
        if table >> full & 1:
            result |= 1 << row
    return result, keep


def anf(nl: Netlist, table: int, sources: list[str]) -> tuple[str, int]:
    """The XOR-of-ANDs form of a truth table, and its degree."""
    n = len(sources)
    for k in range(n):
        low = sum(1 << r for r in range(1 << n) if not r >> k & 1)
        table ^= (table & low) << (1 << k)
    terms = []
    for m in range(1 << n):
        if table >> m & 1:
            names = [label(nl, sources[k]) for k in range(n) if m >> k & 1]
            terms.append((len(names), "&".join(names) or "1"))
    terms.sort()
    return " ^ ".join(t for _, t in terms) or "0", max((d for d, _ in terms), default=0)


def phase_equations(
    nl: Netlist, ff: str, bit: int | None
) -> list[tuple[str, str, int]]:
    """The next-state ANF of a flip-flop in each phase. With bit, the bit
    counter is fixed to that value while bits arrive."""
    net = nl.cells[ff].pins["D"]
    _, src = cone(nl, net)
    sources = sorted(src, key=lambda s: label(nl, s))
    if len(sources) > MAX_SOURCES:
        raise ValueError(f"{ff}: {len(sources)} sources, too many for a truth table")
    table = truth_table(nl, net, sources)
    done = nl.cells[nl.blocks["done flag"][0]].pins["Q"]
    counter: dict[str, int] = {}
    if bit is not None:
        for k, ff_b in enumerate(nl.blocks["bit counter"]):
            counter[nl.cells[ff_b].pins["Q"]] = bit >> k & 1
    result = []
    for phase, fixed in (
        ("while bits arrive", {"enable": 1, done: 0, **counter}),
        ("after done", {"enable": 0, done: 1}),
    ):
        small, rest = restrict(
            table, sources, {k: v for k, v in fixed.items() if k in sources}
        )
        result.append((phase, *anf(nl, small, rest)))
    return result


def block_of(nl: Netlist) -> dict[str, str]:
    return {ff: b for b, ffs in nl.blocks.items() for ff in ffs}


def cmd_cones(nl: Netlist) -> None:
    blocks = block_of(nl)
    ffs = sorted(
        (n for n in nl.cells if is_flipflop(nl, n)),
        key=lambda n: (blocks.get(n, ""), n),
    )
    for ff in ffs:
        gates, sources = cone(nl, nl.cells[ff].pins["D"])
        ports = sorted(s for s in sources if s not in nl.driver)
        others = len(sources) - len(ports)
        c = nl.cells[ff]
        print(
            f"{nl.names.get(ff, ff):10s} {c.kind:8s} ({c.x:6.2f}, {c.y:6.2f})  {blocks.get(ff, '?'):28s}"
            f"  cone {len(gates):3d} gates, sources: {others:2d} flip-flops + {ports}"
        )


def cmd_equations(nl: Netlist, ffs: list[str], bit: int | None) -> None:
    at = "" if bit is None else f", bit counter = {bit}"
    for ff in ffs:
        c = nl.cells[ff]
        print(f"{nl.names.get(ff, ff)}  ({ff}, {c.kind} at {c.x:g}, {c.y:g}{at})")
        for phase, expr, degree in phase_equations(nl, ff, bit):
            print(f"  {phase:18s} next = {expr}   [degree {degree}]")


def cmd_constants(nl: Netlist, ffs: list[str]) -> None:
    """Nets inside a cone that are 1 (or 0) for exactly one combination of their
    sources: that is how a comparison with a constant looks in logic."""
    for ff in ffs:
        gates, _ = cone(nl, nl.cells[ff].pins["D"])
        print(f"next({nl.names.get(ff, ff)}): cone of {len(gates)} gates")
        found = []
        for g in gates:
            for pin, net in nl.cells[g].pins.items():
                if pin not in OUTPUT_PINS:
                    continue
                _, src = cone(nl, net)
                sources = sorted(src, key=lambda s: label(nl, s))
                if not 2 <= len(sources) <= MAX_SOURCES:
                    continue
                rows = 1 << len(sources)
                table = truth_table(nl, net, sources)
                for value, picked in ((1, table), (0, ~table & ((1 << rows) - 1))):
                    if bin(picked).count("1") == 1:
                        row = picked.bit_length() - 1
                        bits = " ".join(
                            f"{label(nl, s)}={row >> k & 1}"
                            for k, s in enumerate(sources)
                        )
                        found.append(
                            (len(sources), f"  {net} = {value} only at: {bits}")
                        )
        for _, line in sorted(found, reverse=True):
            print(line)


COLOURS = [
    0xE6194B,
    0x3CB44B,
    0xFFE119,
    0x4363D8,
    0xF58231,
    0x911EB4,
    0x46F0F0,
    0xF032E6,
    0xBCF60C,
    0xFABEBE,
    0xFF8C00,
    0xFFFFFF,
    0x9A6324,
]


def cmd_map(nl: Netlist, out: Path) -> None:
    """Colour each cell by block. A gate gets the block of the flip-flops whose
    cones contain it, or "shared" if several blocks use it."""
    blocks = block_of(nl)
    owners: dict[str, set[str]] = collections.defaultdict(set)
    for ff, b in blocks.items():
        for g in cone(nl, nl.cells[ff].pins["D"])[0]:
            owners[g].add(b)
    for port in [f"O[{i}]" for i in range(8)]:
        for g in cone(nl, port)[0]:
            owners[g].add("output generator")
    group: dict[str, str] = {}
    for name, c in nl.cells.items():
        if c.kind.startswith(("tapvpwrvgnd", "decap")):
            continue
        if name in blocks:
            group[name] = blocks[name]
        elif c.kind.startswith("clkbuf"):
            group[name] = "clock tree"
        elif len(owners[name]) == 1:
            group[name] = next(iter(owners[name]))
        else:
            group[name] = "shared" if owners[name] else "other"
    names = list(nl.blocks) + ["clock tree", "shared", "other"]
    colour = {b: COLOURS[i % len(COLOURS)] for i, b in enumerate(nl.blocks)}
    colour.update({"clock tree": 0x808080, "shared": 0x505070, "other": 0x303030})

    layout = db.Layout()
    layout.dbu = 0.001
    top = layout.create_cell("map")
    layers = {b: layout.layer(i + 1, 0) for i, b in enumerate(names)}
    for name, b in group.items():
        c = nl.cells[name]
        width = nl.area.get(c.kind, 1.38 * CELL_HEIGHT) / CELL_HEIGHT
        top.shapes(layers[b]).insert(db.DBox(c.x, c.y, c.x + width, c.y + CELL_HEIGHT))
    top.shapes(layout.layer(100, 0)).insert(db.DBox(0, 0, 200, 300))
    view = lay.LayoutView()
    view.show_layout(layout, False)
    view.max_hier()
    view.clear_layers()
    for source, rgb in [("100/0@1", 0x6C8AA8)] + [
        (f"{i + 1}/0@1", colour[b]) for i, b in enumerate(names)
    ]:
        node = lay.LayerPropertiesNode()
        node.source, node.fill_color, node.frame_color = source, rgb, rgb
        node.dither_pattern = 1 if source == "100/0@1" else 0
        view.insert_layer(view.end_layers(), node)
    view.set_config("background-color", "#0b1020")
    view.zoom_box(db.DBox(-5, -5, 205, 305))
    view.save_image(str(out), 700, 1000)
    counts = collections.Counter(group.values())
    for b in names:
        print(f"  #{colour[b]:06x}  {b:28s} {counts[b]:4d} cells")
    print(f"wrote {out}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("cones")
    for name in ("equations", "constants"):
        sub.add_parser(name).add_argument(
            "flipflops", nargs="+", help="instance names, e.g. u1163"
        )
    sub.choices["equations"].add_argument(
        "--bit", type=int, choices=range(11), help="fix the bit counter"
    )
    sub.add_parser("map").add_argument("out", type=Path)
    args = parser.parse_args()
    nl = read_netlist()
    if args.command == "cones":
        cmd_cones(nl)
    elif args.command == "equations":
        cmd_equations(nl, args.flipflops, args.bit)
    elif args.command == "constants":
        cmd_constants(nl, args.flipflops)
    else:
        cmd_map(nl, args.out)


if __name__ == "__main__":
    main()
