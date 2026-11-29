"""Extract a gate-level Verilog netlist from a sky130_fd_sc_hd GDS file.

Usage: python extract_netlist.py <file.gds> <cells.lib> <cells.gds> <out.v>
                                 [--def <file.def>]

The standard cells keep their names and pin labels in the GDS, so the
extractor does not look at transistors. It extracts only the wiring between
the cells, and keeps each cell as a black box whose pins are its labels.
The Liberty file gives the pin directions, which the GDS does not record.

A cell's name is used only after its shapes are checked: each cell in the
GDS is compared, shape by shape, with the cell of the same name in the
official library GDS (<cells.gds>, from tools/fetch_pdk.sh). A cell that
differs is accepted only if the difference cannot change its circuit;
otherwise the script stops.

With --def, the script also checks that every signal net connects the same
instance pins as in the DEF (warm-up only; instances are matched by position).

How the script works
====================

    file.gds --(1) read--> db.Layout: cells, instances, shapes, labels
                                |
                          (1b) check_cells()   each cell vs the library cell of
                                |              the same name (XOR of shapes)
                          (2) extract()        KLayout joins touching shapes into
                                |              nets, cell by cell
                                v
                           db.Netlist: one Circuit per cell; one SubCircuit
                                |      per placed cell; Nets; Pins
                          (3) collect()        our own simple data: a list of
                                |              Instances and a list of Nets
                          (4) check_*()        supply nets, one driver per net
                                |
                          (5) write_verilog()  the .v file
                                |
                          (6) compare_def()    optional: check against the DEF

Read the functions in this order: extract, collect, check_supplies,
check_drivers, write_verilog, then check_cells. read_liberty and compare_def are text parsers.

KLayout words used below
------------------------
- Layout: the whole GDS file in memory. Coordinates are integers in
  "database units" (dbu). Here 1 dbu = 0.001 um = 1 nm.
- Cell: a named group of shapes, for example sky130_fd_sc_hd__nand2_2. A cell
  can contain instances of other cells. The top cell (puzzle, adder_demo) is
  the one cell that no other cell uses.
- Layer index: KLayout's number for one GDS (layer, datatype) pair, from
  layout.layer(67, 20).
- Region: a set of polygons, for example all li1 shapes. Regions support
  Boolean operations: a - b removes the area of b from a.
- LayoutToNetlist ("l2n"): the extractor. We tell it which layers conduct,
  and which layers touch each other. It then finds the nets.
- Netlist, Circuit, SubCircuit, Net, Pin: the result. A Circuit is the
  netlist of one cell. A SubCircuit is one placed instance of a cell inside
  another cell. A Pin is a net of a cell that connects to the outside.
"""

import argparse
import collections
import enum
import re
import sys
from typing import NamedTuple

import klayout.db as db

# ---------------------------------------------------------------------------
# sky130 layer numbers
# ---------------------------------------------------------------------------
# A GDS shape has a layer number and a datatype number. sky130 uses the layer
# number for the material and the datatype for the purpose. For the routing
# layers, datatype 20 is the drawn shape, 5 is a text label, and 44 is the cut
# (contact or via) from this layer to the one above it:
#
#     li1  --mcon(67/44)-->  met1  --via(68/44)-->  met2  --via2(69/44)-->  met3
#     met3 --via3(70/44)-->  met4  --via4(71/44)-->  met5
#
# The list is ordered from the bottom up, so that zip(METALS, METALS[1:]) gives
# each layer with the layer above it.
METALS = [
    ("li1", 67),
    ("met1", 68),
    ("met2", 69),
    ("met3", 70),
    ("met4", 71),
    ("met5", 72),
]
DRAWING, LABEL, CUT = 20, 5, 44
# Below li1 are poly (transistor gates) and diffusion (sources and drains).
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
# The layers that make the transistors: diffusion, tap, nwell, and the
# implants that set n or p type and the threshold voltage. A gate is where
# poly crosses diffusion.
DIFF = (65, 20)
DEVICE_LAYERS = [DIFF, (65, 44), (64, 20), (93, 44), (94, 20), (78, 44)]
# Cell names. Library cells start with CELL_PREFIX. The VIA_* cells contain
# only via stacks: the place & route tool made them to reuse one stack many
# times. They are wiring, not logic.
CELL_PREFIX = "sky130_fd_sc_hd__"
VIA_PREFIX = "VIA_"
SUPPLY_PINS = {"VPWR", "VGND"}  # Connected to the VPWR and VGND nets.
WELL_PINS = {"VPB", "VNB"}  # Labelled on the well layers, which are not extracted.
CELL_HEIGHT = 2720  # sky130_fd_sc_hd row height, in database units (nm).


# ---------------------------------------------------------------------------
# Our own data types
# ---------------------------------------------------------------------------
# KLayout's netlist objects are tied to the extractor. After collect(), the
# script uses only these small, read-only records. A NamedTuple is a tuple
# with named fields: PinRef(3, "A", False).pin == "A".


class CellInfo(NamedTuple):
    """What the Liberty file says about one cell type."""

    outputs: frozenset[str]  # names of the output pins, e.g. {"Y"}
    width: int  # in database units


class PinRef(NamedTuple):
    """One pin of one placed instance, as seen from a net."""

    instance: int  # index into the list of instances
    pin: str  # pin name, e.g. "A"
    is_output: bool  # True if the pin drives the net


class Net(NamedTuple):
    label: str  # "" when the GDS has no label for the net
    pins: list[PinRef]  # every instance pin on the net


class Instance(NamedTuple):
    cell: str  # cell name, e.g. "sky130_fd_sc_hd__nand2_2"
    box: db.Box  # placed cell outline, in database units


# ---------------------------------------------------------------------------
# Liberty: pin directions and cell widths
# ---------------------------------------------------------------------------


def read_liberty(path: str) -> dict[str, CellInfo]:
    """Read the output pins and the width of each cell from a Liberty file.

    The file is nested text. The lines that matter look like this:

        cell ("sky130_fd_sc_hd__nand2_2") {
            area : 6.2560000000;
            pin ("A") { direction : "input"; ... }
            pin ("Y") { direction : "output"; function : "(!A) | (!B)"; ... }

    This is not a full Liberty parser. It reads line by line and remembers
    the last cell name and the last pin name that it saw. That works because
    each "direction" line comes after the "pin" line it belongs to.
    """
    outputs: dict[str, set[str]] = collections.defaultdict(set)
    area: dict[str, float] = {}
    cell = pin = ""
    with open(path) as f:
        lines = f.readlines()
    for line in lines:
        # "m := ..." assigns the match result and tests it in one step.
        if m := re.match(r'\s*cell \("(\w+)"\)', line):
            cell = m.group(1)
        elif m := re.match(r'\s*pin \("(\w+)"\)', line):
            pin = m.group(1)
        elif re.match(r'\s*direction : "output"', line):
            outputs[cell].add(pin)
        elif (m := re.match(r"\s*area : ([0-9.]+)", line)) and cell not in area:
            # The first "area" in a cell is the cell area. Keep only that one.
            area[cell] = float(m.group(1))
    # All hd cells are 2.72 um tall, so width = area / 2.72 (in um), then
    # times 1000 for database units. Example: nand2_2, 6.256 / 2.72 = 2.3 um.
    return {
        c: CellInfo(frozenset(outputs[c]), round(a / (CELL_HEIGHT / 1000) * 1000))
        for c, a in area.items()
    }


# ---------------------------------------------------------------------------
# Step 2: extraction with KLayout
# ---------------------------------------------------------------------------


def connect_layers(l2n: db.LayoutToNetlist, layout: db.Layout) -> db.Region:
    """Tell the extractor which layers conduct and which layers touch.

    These are the "rules" of extraction. Used for the whole chip in extract(),
    and for single cells in cell_signature(). Returns the poly layer.
    """
    # make_layer(layer index, name) returns a Region with all shapes of that
    # GDS layer, in every cell. The name is only for KLayout's own reports.
    metals = [l2n.make_layer(layout.layer(gds, DRAWING), name) for name, gds in METALS]

    for (name, gds), metal in zip(METALS, metals):
        # connect(a): shapes on layer a that touch or overlap are one net.
        # This is what makes a wire out of many rectangles.
        l2n.connect(metal)
        # connect(a, labels): a label that sits on a shape of layer a gives
        # its text to that shape's net. Inside a cell, the label "A" on li1
        # names the net of input A; in the top cell, "clk" on met3 names a
        # port. make_text_layer() is make_layer() for labels.
        l2n.connect(
            metal, l2n.make_text_layer(layout.layer(gds, LABEL), f"{name}_label")
        )

    # Poly conducts, except where the "poly short" marker covers it. The
    # result of "-" is a new Region, so register() gives it a name in the
    # extractor, as make_layer() does for the layers that come from the file.
    poly = l2n.make_layer(layout.layer(*POLY), "poly_all") - l2n.make_layer(
        layout.layer(*POLY_SHORT), "poly_short"
    )
    l2n.register(poly, "poly")
    licon = l2n.make_layer(layout.layer(*LICON), "licon")
    l2n.connect(poly)
    # connect(a, b) with two layers: a shape on a and a shape on b that
    # overlap are on the same net. A contact joins the layers below and
    # above it only because we connect it to both.
    l2n.connect(poly, licon)
    l2n.connect(licon, metals[0])  # licon joins poly to li1

    # Each cut layer joins a metal to the metal above it.
    for (name, gds), metal, above in zip(METALS, metals, metals[1:]):
        cut = l2n.make_layer(layout.layer(gds, CUT), f"{name}_cut")
        l2n.connect(metal, cut)
        l2n.connect(cut, above)

    return poly


def extract(layout: db.Layout) -> tuple[db.LayoutToNetlist, db.Circuit]:
    """Extract the wiring and return the extractor and the top circuit."""
    top = layout.top_cell()

    # The extractor reads shapes through a RecursiveShapeIterator that starts
    # at the top cell, so it sees the whole hierarchy. Because it is made
    # from an iterator, it works in "deep" (hierarchical) mode: it extracts
    # each cell once, not each placed copy. The empty list means "no layers
    # yet"; make_layer() below selects them.
    l2n = db.LayoutToNetlist(db.RecursiveShapeIterator(layout, top, []))

    connect_layers(l2n, layout)

    # Do the work. KLayout goes through the cells from the bottom of the
    # hierarchy up. For each cell it makes a Circuit with that cell's nets.
    # A net inside a cell that a shape of the parent cell touches becomes a
    # Pin of that Circuit, and it takes the name of its label. In the parent,
    # each placed copy of the cell becomes a SubCircuit, whose pins attach to
    # the parent's nets.
    l2n.extract_netlist()
    netlist = l2n.netlist()

    # A VIA_* cell becomes a Circuit too, but it is only wiring. Flattening
    # it copies its shapes' nets into each parent, so the wire continues
    # through the via, and the VIA_* subcircuits disappear. list() makes a
    # copy first, because flattening changes the netlist during the loop.
    for circuit in list(netlist.each_circuit()):
        if circuit.name.startswith(VIA_PREFIX):
            netlist.flatten_circuit(circuit)
    return l2n, netlist.circuit_by_name(top.name)


# ---------------------------------------------------------------------------
# Step 3: from KLayout objects to our own lists
# ---------------------------------------------------------------------------


def cell_info(cell: db.Circuit, cells: dict[str, CellInfo]) -> CellInfo:
    """Return the Liberty data of a cell. A physical cell without Liberty data
    (the tap cell) may have only supply and well pins; it gets width 0."""
    if cell.name in cells:
        return cells[cell.name]
    pins = {p.name() for p in cell.each_pin()}
    if not pins <= SUPPLY_PINS | WELL_PINS:  # "<=" on sets means "is a subset"
        raise ValueError(
            f"{cell.name} is not in the Liberty file but has pins {sorted(pins)}"
        )
    return CellInfo(frozenset(), 0)


def collect(
    top: db.Circuit, cells: dict[str, CellInfo], dbu: float
) -> tuple[list[Instance], list[Net], collections.Counter[str]]:
    """Return the standard cell instances, the nets that reach them, and the
    count of instances dropped because they have no pins.

    The idea: go through every placed cell (SubCircuit) of the top cell, and
    for each of its pins, ask "which top-level net is this pin on?". Then
    group the pins by net. The result is the netlist: for each net, the list
    of instance pins that it connects.
    """
    instances: list[Instance] = []
    # Pins grouped by net. The key is the net's cluster_id, a number that
    # KLayout gives each net, unique within the top circuit. A defaultdict
    # creates an empty list the first time a key is used.
    pins: dict[int, list[PinRef]] = collections.defaultdict(list)
    dropped: collections.Counter[str] = collections.Counter()

    # Sort by position, bottom to top and then left to right, so that the
    # instance numbers (u0, u1, ...) are the same on every run. sc.trans is
    # the placement: a displacement (disp), plus a rotation or mirror.
    subcircuits = sorted(
        top.each_subcircuit(), key=lambda s: (s.trans.disp.y, s.trans.disp.x)
    )
    for sc in subcircuits:
        cell = sc.circuit_ref()  # the Circuit of the placed cell type
        if not cell.name.startswith(CELL_PREFIX):
            if cell.pin_count() > 0:
                raise ValueError(f"cell {cell.name} is not a library cell but has pins")
            dropped[cell.name] += 1
            continue

        # Each pin must have a label, and a label must name only one pin. A
        # pin without a name, or two pins with the same name, means that the
        # extractor split one pin into two nets.
        names = [p.name() for p in cell.each_pin()]
        if "" in names or len(names) != len(set(names)):
            raise ValueError(f"cell {cell.name} has split or unlabelled pins: {names}")
        info = cell_info(cell, cells)

        # The placed outline. Box(0, 0, w, h) is the cell in its own
        # coordinates. The placement moves it, and can rotate or mirror it.
        # sc.trans is in um (floating point); to_itrans(dbu) makes the same
        # transformation in integer database units. After the transformation,
        # box.left and box.bottom are the lower-left corner on the die, which
        # is what a DEF file calls the cell position, for every orientation.
        box = db.Box(0, 0, info.width, CELL_HEIGHT).transformed(sc.trans.to_itrans(dbu))
        index = len(instances)
        instances.append(Instance(cell.name, box))

        for p in cell.each_pin():
            # The top-level net that this instance's pin is on, or None if no
            # wire reaches it (for example the unused output of a tie cell).
            net = sc.net_for_pin(p.id())
            if net is not None:
                pins[net.cluster_id].append(
                    PinRef(index, p.name(), p.name() in info.outputs)
                )

    # Keep the top-level nets that reach at least one cell pin. The others
    # are shapes that connect to nothing, for example a logo drawn in metal.
    # n.name is the net's label, or "" if it has none.
    nets = [
        Net(n.name, pins[n.cluster_id]) for n in top.each_net() if pins[n.cluster_id]
    ]
    return instances, nets, dropped


# ---------------------------------------------------------------------------
# Step 4: checks
# ---------------------------------------------------------------------------


def check_supplies(nets: list[Net]) -> list[Net]:
    """Check that each supply pin is on the net of the same name, and return
    the signal nets.

    A net with a VPWR or VGND pin is a supply net. It must carry the label of
    that supply (the top cell labels VPWR and VGND on met4 and met5), and it
    must not touch any other kind of pin. Otherwise a signal is shorted to
    the supply, or the two supplies are shorted together.
    """
    signals = []
    for net in nets:
        supply = {p.pin for p in net.pins} & SUPPLY_PINS  # "&" is set intersection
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
    with no driver: they float in silicon, and simulate as X.

    A driver is an output pin. Each net should have exactly one, except an
    input port, which the outside world drives (it has a label and no driver).
    """
    for net in signals:
        drivers = sum(p.is_output for p in net.pins)  # True counts as 1
        if drivers > 1:
            raise ValueError(
                f"net {net.label or '?'} has {drivers} drivers: {net.pins}"
            )
    return [n for n in signals if not n.label and not any(p.is_output for p in n.pins)]


# ---------------------------------------------------------------------------
# Step 5: write Verilog
# ---------------------------------------------------------------------------
# The output follows the layout of the warm-up's 01_netlist.v:
#
#     module adder_demo (A,
#         B, ...);
#      input A;
#      output S;
#
#      wire u181_Q;
#
#      sky130_fd_sc_hd__dfrtp_2 u181 (.CLK(u167_X),
#         .D(u180_X),
#         .RESET_B(rst_n),
#         .Q(u181_Q));  // at (29.9, 70.72) um
#     endmodule


def net_names(signals: list[Net]) -> dict[int, str]:
    """Name each net by its port label, else by its driving pin (u12_Y), else
    undriven_<n>. The key is the net's index in signals."""
    names = {}
    undriven = 0
    for i, net in enumerate(signals):
        # The first output pin on the net, or None if there is none.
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
    """Return the port names and their declarations, with O[0]..O[7] as one bus.

    A labelled net is a port. Its direction comes from its pins: if a cell
    output drives it, it leaves the chip, so it is an output.
    """
    buses: dict[str, list[int]] = collections.defaultdict(list)
    direction: dict[str, str] = {}
    for net in signals:
        if not net.label:
            continue
        # "O[3]" -> base "O", bit 3. A label without [n] is a 1-bit port.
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
    line, inputs in alphabetical order and then outputs, plus a position comment.

    conns pairs each pin with the name of the net that it is on.
    """
    # Sorting by (is_output, pin) puts False (inputs) before True (outputs),
    # and sorts by name within each group.
    order = sorted(conns, key=lambda pn: (pn[0].is_output, pn[0].pin))
    texts = [f".{p.pin}({n})" for p, n in order]
    if not texts:  # tap and decap cells: no signal pins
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
        # Ports are already declared. Every other net needs a "wire" line.
        *sorted(f" wire {names[i]};" for i, net in enumerate(signals) if not net.label),
        "",
    ]
    # The nets list says "this net connects these pins". Verilog needs the
    # other direction: "this instance's pin is on this net". So regroup the
    # pins by instance.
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


# ---------------------------------------------------------------------------
# Step 1b: check each cell's shapes against the library
# ---------------------------------------------------------------------------
# The extractor uses a cell's name to know what the cell computes. That is
# only safe if the shapes inside the cell are really that library cell. So
# each cell in the GDS is compared with the cell of the same name in the
# official library GDS, layer by layer. "a ^ b" (XOR) on two Regions is the
# area that is in exactly one of them: empty means identical shapes.
#
# puzzle.gds was made with a slightly different library version, so a few
# cells differ by small edits (a poly pad moved by 10 nm, a marker added). A
# difference is accepted only if it cannot change the circuit:
#   - no difference on a transistor layer (DEVICE_LAYERS), and none that
#     touches diffusion, so every transistor is unchanged;
#   - the same labels at the same positions;
#   - the same nets: each net of the cell has the same label and drives the
#     same number of transistor gates in both versions.


class CellMatch(enum.StrEnum):
    IDENTICAL = "identical"
    SAME_CIRCUIT = "different shapes, same circuit"


class CellCheck(NamedTuple):
    cell: str
    match: CellMatch
    differences: list[str]  # "layer/datatype: area in nm^2", one per layer


def region(layout: db.Layout, cell: db.Cell, key: tuple[int, int]) -> db.Region:
    """All polygons of one GDS layer in a cell (an empty Region if the file
    does not have that layer)."""
    index = layout.find_layer(*key)
    if index is None:
        return db.Region()
    return db.Region(cell.begin_shapes_rec(index))


def layer_keys(layout: db.Layout, cell: db.Cell) -> set[tuple[int, int]]:
    """The (layer, datatype) pairs on which the cell has polygons."""
    keys = set()
    for index in layout.layer_indexes():
        info = layout.get_info(index)
        if not db.Region(cell.begin_shapes_rec(index)).is_empty():
            keys.add((info.layer, info.datatype))
    return keys


def labels(layout: db.Layout, cell: db.Cell) -> set[tuple[int, int, str, int, int]]:
    """Each label of the cell: (layer, datatype, text, x, y)."""
    found = set()
    for index in layout.layer_indexes():
        info = layout.get_info(index)
        shapes = cell.begin_shapes_rec(index)
        while not shapes.at_end():
            shape = shapes.shape()
            if shape.is_text():
                text = shape.text.transformed(shapes.trans())
                found.add((info.layer, info.datatype, text.string, text.x, text.y))
            shapes.next()
    return found


def cell_signature(layout: db.Layout, cell: db.Cell) -> list[tuple[str, int]]:
    """Extract one cell on its own, with the same rules as the whole chip, and
    return each net's label and the number of transistor gates on it.

    A gate is a separate area where the net's poly crosses diffusion. Counting
    gates, not shapes, ignores how the shapes happen to be split.
    """
    l2n = db.LayoutToNetlist(db.RecursiveShapeIterator(layout, cell, []))
    poly = connect_layers(l2n, layout)
    l2n.extract_netlist()
    diffusion = region(layout, cell, DIFF)
    circuit = l2n.netlist().circuit_by_name(cell.name)
    return sorted(
        (net.name, (l2n.shapes_of_net(net, poly, True) & diffusion).merged().count())
        for net in circuit.each_net()
    )


def check_cell(layout: db.Layout, cell: db.Cell, library: db.Layout) -> CellCheck:
    """Compare one cell with the library cell of the same name. Raise if the
    difference could change the circuit."""
    if not library.has_cell(cell.name):
        raise ValueError(f"{cell.name} is not in the library GDS")
    ref = library.cell(cell.name)
    if labels(layout, cell) != labels(library, ref):
        raise ValueError(f"{cell.name}: the labels differ from the library cell")

    xor = {}
    for key in sorted(layer_keys(layout, cell) | layer_keys(library, ref)):
        difference = region(layout, cell, key) ^ region(library, ref, key)
        if not difference.is_empty():
            xor[key] = difference
    if not xor:
        return CellCheck(cell.name, CellMatch.IDENTICAL, [])

    found = [
        f"{layer}/{datatype}: {r.area()} nm^2" for (layer, datatype), r in xor.items()
    ]
    if any(key in DEVICE_LAYERS for key in xor):
        raise ValueError(f"{cell.name}: transistor layers differ: {found}")
    everything = db.Region()
    for difference in xor.values():
        everything += difference
    if not (everything & region(layout, cell, DIFF)).is_empty():
        raise ValueError(f"{cell.name}: a difference touches diffusion: {found}")
    if cell_signature(layout, cell) != cell_signature(library, ref):
        raise ValueError(f"{cell.name}: the nets differ from the library cell: {found}")
    return CellCheck(cell.name, CellMatch.SAME_CIRCUIT, found)


def check_cells(layout: db.Layout, library: db.Layout) -> list[CellCheck]:
    """Check every library cell that the GDS uses."""
    return [
        check_cell(layout, cell, library)
        for cell in layout.each_cell()
        if cell.name.startswith(CELL_PREFIX)
    ]


# ---------------------------------------------------------------------------
# Step 6 (optional): compare with a DEF file
# ---------------------------------------------------------------------------


def compare_def(path: str, instances: list[Instance], signals: list[Net]) -> bool:
    """Compare the signal nets with the DEF NETS, matching instances by their
    lower-left corner. Physical cells, which have no Liberty width, are skipped.

    The GDS has no instance names, so we use the position to find each
    instance's DEF name. Then each net becomes a set of (instance name, pin)
    pairs, for example {("sr_a/_16_", "Q"), ("sr_a/_09_", "A1"), ...}. The DEF
    gives the same kind of set for each of its nets. The two collections of
    sets must be equal. Sets ignore order, and the net names do not matter.
    """
    with open(path) as f:
        text = f.read()
    # COMPONENTS lines look like:
    #     - sr_a/_16_ sky130_fd_sc_hd__dfrtp_2 + PLACED ( 29900 70720 ) N ;
    # Map each position (x, y) to (instance name, cell name).
    placed = {
        (int(m.group(3)), int(m.group(4))): (m.group(1), m.group(2))
        for m in re.finditer(
            r"- (\S+) (\w+)[^;]*?(?:PLACED|FIXED) \( (-?\d+) (-?\d+) \)", text
        )
    }
    name = {}
    for i, inst in enumerate(instances):
        if inst.box.width() == 0:  # a tap cell: no Liberty width, no signal pins
            continue
        found = placed.get((inst.box.left, inst.box.bottom))
        if found is None or found[1] != inst.cell:
            raise ValueError(f"no DEF component for {inst.cell} at {inst.box}")
        name[i] = found[0]
    extracted = {
        frozenset((name[p.instance], p.pin) for p in net.pins) for net in signals
    }
    # NETS entries look like:
    #     - a_reg\[0\] ( sr_a/_16_ Q ) ( sr_a/_09_ A1 ) ... + USE SIGNAL
    # "( PIN A )" is a chip port, not an instance pin, so it is skipped.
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


# ---------------------------------------------------------------------------
# Main: run the steps and print a summary
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("gds")
    parser.add_argument("liberty")
    parser.add_argument("cells_gds", help="the library GDS, from tools/fetch_pdk.sh")
    parser.add_argument("out")
    parser.add_argument(
        "--def", dest="def_file", help="DEF file to compare the nets with"
    )
    args = parser.parse_args()

    layout = db.Layout()  # step 1: read the GDS file
    layout.read(args.gds)
    library = db.Layout()
    library.read(args.cells_gds)
    checks = check_cells(layout, library)  # step 1b
    _, top = extract(layout)  # step 2
    instances, nets, dropped = collect(top, read_liberty(args.liberty), layout.dbu)
    signals = check_supplies(nets)  # step 4
    undriven = check_drivers(signals)
    write_verilog(args.out, args.gds, top.name, instances, signals)  # step 5

    # The summary. Each line is a count that we can compare between files.
    floating = sum(1 for n in top.each_net()) - len(nets)
    types = collections.Counter(i.cell.removeprefix(CELL_PREFIX) for i in instances)
    print(f"{args.out}: {len(instances)} instances, {len(signals)} signal nets")
    print(f"  cells: {dict(sorted(types.items()))}")
    same = [c for c in checks if c.match is CellMatch.IDENTICAL]
    print(f"  cell types identical to the library: {len(same)} of {len(checks)}")
    for c in checks:
        if c.match is CellMatch.SAME_CIRCUIT:
            print(
                f"    {c.cell.removeprefix(CELL_PREFIX)}: {c.match}; {', '.join(c.differences)}"
            )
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
    if args.def_file and not compare_def(args.def_file, instances, signals):  # step 6
        sys.exit("DEF comparison failed")


if __name__ == "__main__":
    main()
