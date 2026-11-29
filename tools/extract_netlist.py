"""Extract a gate-level Verilog netlist from a sky130_fd_sc_hd GDS file.

Usage: python extract_netlist.py <file.gds> <cells.lib> <out.v> [--def <file.def>]

The standard cells keep their names and pin labels in the GDS, so the
extractor does not look at transistors. It extracts only the wiring from li1
up to met5, and keeps each cell as a black box whose pins are its labels.
The Liberty file gives the pin directions, which the GDS does not record.

With --def, the script also checks that every signal net connects the same
instance pins as in the DEF (warm-up only; instances are matched by position).
"""

import argparse
import collections
import re
import sys
from typing import NamedTuple

import klayout.db as db

# sky130 routing layers, bottom to top: (name, GDS layer). Each layer uses
# datatype 20 for shapes and 5 for labels. The cut to the next layer up
# (mcon, via, via2, via3, via4) is on the same GDS layer, datatype 44.
METALS = [
    ("li1", 67),
    ("met1", 68),
    ("met2", 69),
    ("met3", 70),
    ("met4", 71),
    ("met5", 72),
]
DRAWING, LABEL, CUT = 20, 5, 44
# Inside some cells, one input pin is two li1 pieces joined only through the
# poly gate (a31oi_2 A1 in puzzle.gds). So poly and licon (li1 to poly) are
# connected too, except poly under the "poly short" marker: in conb_1 that
# poly is a "short" device between HI and VPWR (and LO and VGND), and joining
# it would merge the tie outputs into the supplies. Diffusion is not
# connected: it would join each transistor's source and drain through its
# channel.
POLY = (66, 20)
POLY_SHORT = (66, 15)
LICON = (66, 44)
CELL_PREFIX = "sky130_fd_sc_hd__"
VIA_PREFIX = "VIA_"
SUPPLY_PINS = {"VPWR", "VGND"}  # Connected to the VPWR and VGND nets.
WELL_PINS = {"VPB", "VNB"}  # Labelled on the well layers, which are not extracted.
CELL_HEIGHT = 2720  # sky130_fd_sc_hd row height, in database units (nm).


class CellInfo(NamedTuple):
    outputs: frozenset[str]
    width: int  # in database units


class PinRef(NamedTuple):
    instance: int
    pin: str
    is_output: bool


class Net(NamedTuple):
    label: str  # "" when the GDS has no label for the net
    pins: list[PinRef]


class Instance(NamedTuple):
    cell: str
    box: db.Box  # placed cell outline, in database units


def read_liberty(path: str) -> dict[str, CellInfo]:
    """Read the output pins and the width of each cell from a Liberty file."""
    outputs: dict[str, set[str]] = collections.defaultdict(set)
    area: dict[str, float] = {}
    cell = pin = ""
    with open(path) as f:
        lines = f.readlines()
    for line in lines:
        if m := re.match(r'\s*cell \("(\w+)"\)', line):
            cell = m.group(1)
        elif m := re.match(r'\s*pin \("(\w+)"\)', line):
            pin = m.group(1)
        elif re.match(r'\s*direction : "output"', line):
            outputs[cell].add(pin)
        elif (m := re.match(r"\s*area : ([0-9.]+)", line)) and cell not in area:
            area[cell] = float(m.group(1))
    return {
        c: CellInfo(frozenset(outputs[c]), round(a / (CELL_HEIGHT / 1000) * 1000))
        for c, a in area.items()
    }


def extract(layout: db.Layout) -> tuple[db.LayoutToNetlist, db.Circuit]:
    """Extract the wiring and return the extractor and the top circuit."""
    top = layout.top_cell()
    l2n = db.LayoutToNetlist(db.RecursiveShapeIterator(layout, top, []))
    metals = [l2n.make_layer(layout.layer(gds, DRAWING), name) for name, gds in METALS]
    for (name, gds), metal in zip(METALS, metals):
        l2n.connect(metal)
        l2n.connect(
            metal, l2n.make_text_layer(layout.layer(gds, LABEL), f"{name}_label")
        )
    poly = l2n.make_layer(layout.layer(*POLY), "poly_all") - l2n.make_layer(
        layout.layer(*POLY_SHORT), "poly_short"
    )
    l2n.register(poly, "poly")
    licon = l2n.make_layer(layout.layer(*LICON), "licon")
    l2n.connect(poly)
    l2n.connect(poly, licon)
    l2n.connect(licon, metals[0])
    for (name, gds), metal, above in zip(METALS, metals, metals[1:]):
        cut = l2n.make_layer(layout.layer(gds, CUT), f"{name}_cut")
        l2n.connect(metal, cut)
        l2n.connect(cut, above)
    l2n.extract_netlist()
    netlist = l2n.netlist()
    for circuit in list(netlist.each_circuit()):
        if circuit.name.startswith(VIA_PREFIX):
            netlist.flatten_circuit(circuit)
    return l2n, netlist.circuit_by_name(top.name)


def cell_info(cell: db.Circuit, cells: dict[str, CellInfo]) -> CellInfo:
    """Return the Liberty data of a cell. A physical cell without Liberty data
    (the tap cell) may have only supply and well pins; it gets width 0."""
    if cell.name in cells:
        return cells[cell.name]
    pins = {p.name() for p in cell.each_pin()}
    if not pins <= SUPPLY_PINS | WELL_PINS:
        raise ValueError(
            f"{cell.name} is not in the Liberty file but has pins {sorted(pins)}"
        )
    return CellInfo(frozenset(), 0)


def collect(
    top: db.Circuit, cells: dict[str, CellInfo], dbu: float
) -> tuple[list[Instance], list[Net], collections.Counter[str]]:
    """Return the standard cell instances, the nets that reach them, and the
    count of instances dropped because they have no pins."""
    instances: list[Instance] = []
    pins: dict[int, list[PinRef]] = collections.defaultdict(list)
    dropped: collections.Counter[str] = collections.Counter()
    subcircuits = sorted(
        top.each_subcircuit(), key=lambda s: (s.trans.disp.y, s.trans.disp.x)
    )
    for sc in subcircuits:
        cell = sc.circuit_ref()
        if not cell.name.startswith(CELL_PREFIX):
            if cell.pin_count() > 0:
                raise ValueError(f"cell {cell.name} is not a library cell but has pins")
            dropped[cell.name] += 1
            continue
        names = [p.name() for p in cell.each_pin()]
        if "" in names or len(names) != len(set(names)):
            raise ValueError(f"cell {cell.name} has split or unlabelled pins: {names}")
        info = cell_info(cell, cells)
        box = db.Box(0, 0, info.width, CELL_HEIGHT).transformed(sc.trans.to_itrans(dbu))
        index = len(instances)
        instances.append(Instance(cell.name, box))
        for p in cell.each_pin():
            net = sc.net_for_pin(p.id())
            if net is not None:
                pins[net.cluster_id].append(
                    PinRef(index, p.name(), p.name() in info.outputs)
                )
    nets = [
        Net(n.name, pins[n.cluster_id]) for n in top.each_net() if pins[n.cluster_id]
    ]
    return instances, nets, dropped


def check_supplies(nets: list[Net]) -> list[Net]:
    """Check that each supply pin is on the net of the same name, and return
    the signal nets."""
    signals = []
    for net in nets:
        supply = {p.pin for p in net.pins} & SUPPLY_PINS
        if not supply:
            signals.append(net)
            continue
        if supply != {net.label} or any(p.pin not in SUPPLY_PINS for p in net.pins):
            raise ValueError(
                f"supply net {net.label!r} connects {sorted({p.pin for p in net.pins})}"
            )
    return signals


def check_drivers(signals: list[Net]) -> list[Net]:
    """Fail on a net with two drivers (a short). Return the unlabelled nets
    with no driver: they float in silicon, and simulate as X."""
    for net in signals:
        drivers = sum(p.is_output for p in net.pins)
        if drivers > 1:
            raise ValueError(
                f"net {net.label or '?'} has {drivers} drivers: {net.pins}"
            )
    return [n for n in signals if not n.label and not any(p.is_output for p in n.pins)]


def net_names(signals: list[Net]) -> dict[int, str]:
    """Name each net by its port label, else by its driving pin (u12_Y), else
    undriven_<n>."""
    names = {}
    undriven = 0
    for i, net in enumerate(signals):
        driver = next((p for p in net.pins if p.is_output), None)
        if net.label:
            names[i] = net.label
        elif driver is not None:
            names[i] = f"u{driver.instance}_{driver.pin}"
        else:
            names[i] = f"undriven_{undriven}"
            undriven += 1
    return names


def port_declarations(signals: list[Net]) -> tuple[list[str], list[str]]:
    """Return the port names and their declarations, with O[0]..O[7] as one bus."""
    buses: dict[str, list[int]] = collections.defaultdict(list)
    direction: dict[str, str] = {}
    for net in signals:
        if not net.label:
            continue
        m = re.fullmatch(r"(\w+)\[(\d+)\]", net.label)
        base = m.group(1) if m else net.label
        if m:
            buses[base].append(int(m.group(2)))
        is_output = any(p.is_output for p in net.pins)
        direction[base] = "output" if is_output else "input"
    names = sorted(direction)
    decls = []
    for name in names:
        width = f" [{max(buses[name])}:0]" if name in buses else ""
        decls.append(f" {direction[name]}{width} {name};")
    return names, decls


def instance_lines(
    cell: str, name: str, conns: list[tuple[PinRef, str]], where: str
) -> list[str]:
    """Write one instance in the style of the warm-up's 01_netlist.v: one pin per
    line, inputs in alphabetical order and then outputs, plus a position comment."""
    order = sorted(conns, key=lambda pn: (pn[0].is_output, pn[0].pin))
    texts = [f".{p.pin}({n})" for p, n in order]
    if not texts:
        return [f" {cell} {name} ();  // {where}"]
    lines = [f" {cell} {name} ({texts[0]},"]
    lines += [f"    {t}," for t in texts[1:]]
    lines[-1] = lines[-1].removesuffix(",") + ");  // " + where
    return lines


def write_verilog(
    path: str, source: str, module: str, instances: list[Instance], signals: list[Net]
) -> None:
    """Write the netlist in the layout of the warm-up's 01_netlist.v, with the
    extracted names."""
    names = net_names(signals)
    ports, decls = port_declarations(signals)
    lines = [
        f"// Generated by tools/extract_netlist.py from {source}. Do not edit.",
        f"module {module} (" + ",\n    ".join(ports) + ");",
        *decls,
        "",
        *sorted(f" wire {names[i]};" for i, net in enumerate(signals) if not net.label),
        "",
    ]
    pins: dict[int, list[tuple[PinRef, str]]] = collections.defaultdict(list)
    for i, net in enumerate(signals):
        for p in net.pins:
            pins[p.instance].append((p, names[i]))
    for i, inst in enumerate(instances):
        where = f"at ({inst.box.left / 1000:g}, {inst.box.bottom / 1000:g}) um"
        lines += instance_lines(inst.cell, f"u{i}", pins[i], where)
    lines.append("endmodule")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def compare_def(path: str, instances: list[Instance], signals: list[Net]) -> bool:
    """Compare the signal nets with the DEF NETS, matching instances by their
    lower-left corner. Physical cells, which have no Liberty width, are skipped."""
    with open(path) as f:
        text = f.read()
    placed = {
        (int(m.group(3)), int(m.group(4))): (m.group(1), m.group(2))
        for m in re.finditer(
            r"- (\S+) (\w+)[^;]*?(?:PLACED|FIXED) \( (-?\d+) (-?\d+) \)", text
        )
    }
    name = {}
    for i, inst in enumerate(instances):
        if inst.box.width() == 0:
            continue
        found = placed.get((inst.box.left, inst.box.bottom))
        if found is None or found[1] != inst.cell:
            raise ValueError(f"no DEF component for {inst.cell} at {inst.box}")
        name[i] = found[0]
    extracted = {
        frozenset((name[p.instance], p.pin) for p in net.pins) for net in signals
    }
    section = text[text.index("\nNETS") : text.index("END NETS")]
    expected = {
        frozenset(
            (a, b) for a, b in re.findall(r"\( (\S+) (\S+) \)", body) if a != "PIN"
        )
        for body in re.findall(r"\n\s*- \S+(.*?)(?:\+ USE|;)", section, re.S)
    }
    same = len(extracted & expected)
    print(
        f"DEF: {len(name)} instances matched by position; {same} of {len(expected)} nets identical"
    )
    return extracted == expected


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("gds")
    parser.add_argument("liberty")
    parser.add_argument("out")
    parser.add_argument(
        "--def", dest="def_file", help="DEF file to compare the nets with"
    )
    args = parser.parse_args()

    layout = db.Layout()
    layout.read(args.gds)
    _, top = extract(layout)
    instances, nets, dropped = collect(top, read_liberty(args.liberty), layout.dbu)
    signals = check_supplies(nets)
    undriven = check_drivers(signals)
    write_verilog(args.out, args.gds, top.name, instances, signals)

    floating = sum(1 for n in top.each_net()) - len(nets)
    types = collections.Counter(i.cell.removeprefix(CELL_PREFIX) for i in instances)
    print(f"{args.out}: {len(instances)} instances, {len(signals)} signal nets")
    print(f"  cells: {dict(sorted(types.items()))}")
    print(f"  dropped pinless non-library cells: {dict(dropped) or 'none'}")
    print(f"  nets with no cell pins (not written): {floating}")
    unused = [
        n for n in signals if len(n.pins) == 1 and n.pins[0].is_output and not n.label
    ]
    print(f"  driven nets with no load: {len(unused)}")
    print(f"  nets with loads but no driver (written as undriven_<n>): {len(undriven)}")
    for net in undriven:
        where = [instances[p.instance] for p in net.pins]
        pins = ", ".join(
            f"{i.cell.removeprefix(CELL_PREFIX)}.{p.pin} at ({i.box.left / 1000:g}, {i.box.bottom / 1000:g})"
            for i, p in zip(where, net.pins)
        )
        print(f"    {pins}")
    if args.def_file and not compare_def(args.def_file, instances, signals):
        sys.exit("DEF comparison failed")


if __name__ == "__main__":
    main()
