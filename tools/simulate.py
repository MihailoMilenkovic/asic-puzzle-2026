"""Simulate a gate-level netlist with the inputs of a VCD file, and compare its
outputs with the outputs recorded in that file.

Usage: python simulate.py <netlist.v> <recording.vcd> [--models DIR]

The VCD file must record every input port of the netlist's top module (to
replay them) and some output ports (to compare them). The script:

  1. reads the VCD file: each signal's value changes over time;
  2. writes a Verilog test bench that drives the inputs at the recorded
     times, and prints the outputs at every falling edge of clk;
  3. compiles the test bench, the netlist and the sky130 cell models with
     Icarus Verilog (iverilog), and runs it (vvp);
  4. compares each printed output with the value that the VCD file has at
     the same time.

Outputs are compared once per clock cycle, at the falling edge, when they are
stable. The cell models give each flip-flop a 1 ns delay (UNIT_DELAY), so
comparing at the rising edge, where the outputs change, would not work.

The cell models (sky130_fd_sc_hd.v and sky130_fd_sc_hd_primitives.v) come
from tools/fetch_pdk.sh. They are the official models from the same PDK build
as the library GDS, and they are independent of the Liberty file that the
extractor uses.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

TOOLS = Path(__file__).resolve().parent
CLOCK = "clk"


class Port(NamedTuple):
    direction: str  # "input" or "output"
    width: int


class Change(NamedTuple):
    time: int  # in the VCD time unit
    value: str  # binary digits, or "x" / "z", most significant bit first


class Recording(NamedTuple):
    unit_ps: int  # the VCD time unit, in picoseconds
    changes: dict[str, list[Change]]  # signal name -> its changes, in time order


class Mismatch(NamedTuple):
    time: int
    signal: str
    expected: str
    simulated: str


def read_vcd(path: Path) -> Recording:
    """Read the value changes of each signal in a VCD file.

    A VCD file has a header that gives each signal a short id
    ("$var wire 8 % O [7:0] $end": id "%" is the 8-bit signal O), and then a
    list of times ("#5000") and value changes at that time ("1!" for a 1-bit
    signal, "b1010100 %" for a vector).
    """
    text = path.read_text()
    unit = re.search(r"\$timescale\s+(\d+)\s*(ps|ns|us)\s+\$end", text)
    if unit is None:
        raise ValueError(f"{path}: no $timescale")
    unit_ps = int(unit.group(1)) * {"ps": 1, "ns": 1000, "us": 1000000}[unit.group(2)]

    names = {}  # id -> signal name
    for var in re.finditer(r"\$var\s+\w+\s+\d+\s+(\S+)\s+(\S+)", text):
        names[var.group(1)] = var.group(2)
    changes: dict[str, list[Change]] = {name: [] for name in names.values()}

    body = text[text.index("$enddefinitions") :]
    time = 0
    for token in body.split("\n"):
        token = token.strip()
        if m := re.fullmatch(r"#(\d+)", token):
            time = int(m.group(1))
        elif m := re.fullmatch(r"([01xz])(\S+)", token):
            changes[names[m.group(2)]].append(Change(time, m.group(1)))
        elif m := re.fullmatch(r"b([01xz]+)\s+(\S+)", token):
            changes[names[m.group(2)]].append(Change(time, m.group(1)))
    return Recording(unit_ps, changes)


def value_at(changes: list[Change], time: int) -> str:
    """The value of a signal at a time: its last change at or before it."""
    value = "x"
    for change in changes:
        if change.time > time:
            break
        value = change.value
    return value


def read_ports(netlist: Path) -> tuple[str, dict[str, Port]]:
    """Read the top module's name and ports from a netlist that
    extract_netlist.py wrote (one module; " input [7:0] O;" declarations)."""
    text = netlist.read_text()
    module = re.search(r"^module\s+(\w+)", text, re.M)
    if module is None:
        raise ValueError(f"{netlist}: no module")
    ports = {}
    for m in re.finditer(r"^\s*(input|output)\s+(?:\[(\d+):0\]\s+)?(\w+);", text, re.M):
        width = int(m.group(2)) + 1 if m.group(2) else 1
        ports[m.group(3)] = Port(m.group(1), width)
    return module.group(1), ports


def normalize(value: str, width: int) -> str:
    """Pad a VCD value to the full width. VCD drops leading zeros (b101 is
    00000101), and an x or z at the left fills the missing bits."""
    fill = value[0] if value[0] in "xz" else "0"
    return value.rjust(width, fill)


def write_testbench(
    path: Path, module: str, ports: dict[str, Port], rec: Recording
) -> None:
    """Write a test bench that replays the recorded inputs and prints the
    outputs at every falling edge of the clock."""
    inputs = [n for n, p in ports.items() if p.direction == "input"]
    outputs = [n for n, p in ports.items() if p.direction == "output"]
    missing = [n for n in inputs if not rec.changes.get(n)]
    if missing:
        raise ValueError(f"the VCD file does not record the inputs {missing}")

    def decl(name: str, kind: str) -> str:
        width = ports[name].width
        return f"  {kind} {'[%d:0] ' % (width - 1) if width > 1 else ''}{name};"

    lines = ["`timescale 1ps / 1ps", "module tb;"]
    lines += [decl(n, "reg") for n in inputs] + [decl(n, "wire") for n in outputs]
    lines.append(f"  {module} dut ({', '.join(f'.{n}({n})' for n in ports)});")

    # All input changes, grouped by time, as one sequence of delays.
    events: dict[int, list[str]] = {}
    for name in inputs:
        for change in rec.changes[name]:
            value = normalize(change.value, ports[name].width)
            events.setdefault(change.time * rec.unit_ps, []).append(
                f"{name} = {ports[name].width}'b{value};"
            )
    end = max(c.time for cs in rec.changes.values() for c in cs) * rec.unit_ps
    lines.append("  initial begin")
    now = 0
    for time in sorted(events):
        lines.append(f"    #{time - now} {' '.join(events[time])}")
        now = time
    lines.append(f"    #{end - now} $finish;")
    lines.append("  end")
    # One line per falling clock edge: the time, then each output in binary.
    fmt = " ".join(["%0t"] + ["%b"] * len(outputs))
    lines.append(
        f'  always @(negedge {CLOCK}) $display("{fmt}", $time, {", ".join(outputs)});'
    )
    lines.append("endmodule")
    path.write_text("\n".join(lines) + "\n")


def run(netlist: Path, testbench: Path, models: Path, binary: Path) -> list[str]:
    """Compile and run the simulation; return the lines that it prints."""
    subprocess.run(
        [
            "iverilog",
            "-g2012",
            "-DFUNCTIONAL",  # the cell models without timing checks
            "-DUNIT_DELAY=#1",  # 1 ns from each flip-flop's clock edge to its output
            "-o",
            str(binary),
            str(models / "sky130_fd_sc_hd_primitives.v"),
            str(models / "sky130_fd_sc_hd.v"),
            str(netlist),
            str(testbench),
        ],
        check=True,
    )
    result = subprocess.run(
        ["vvp", "-n", str(binary)], check=True, capture_output=True, text=True
    )
    return [line for line in result.stdout.splitlines() if re.match(r"^\d+ ", line)]


def compare(
    lines: list[str], ports: dict[str, Port], rec: Recording
) -> tuple[int, list[Mismatch]]:
    """Compare each printed output with the recording. Outputs that the VCD
    file does not record are not compared."""
    outputs = [n for n, p in ports.items() if p.direction == "output"]
    mismatches = []
    compared = 0
    for line in lines:
        time_ps, *values = line.split()
        time = int(time_ps) // rec.unit_ps
        for name, simulated in zip(outputs, values):
            if not rec.changes.get(name):
                continue
            expected = normalize(value_at(rec.changes[name], time), ports[name].width)
            compared += 1
            if expected != simulated:
                mismatches.append(Mismatch(time, name, expected, simulated))
    return compared, mismatches


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("netlist", type=Path)
    parser.add_argument("vcd", type=Path)
    parser.add_argument(
        "--models", type=Path, default=TOOLS, help="directory of the cell models"
    )
    args = parser.parse_args()

    rec = read_vcd(args.vcd)
    module, ports = read_ports(args.netlist)
    build = TOOLS / "build"
    build.mkdir(exist_ok=True)
    testbench = build / f"tb_{args.netlist.stem}.v"
    write_testbench(testbench, module, ports, rec)
    lines = run(
        args.netlist, testbench, args.models, build / f"tb_{args.netlist.stem}.vvp"
    )
    compared, mismatches = compare(lines, ports, rec)

    print(
        f"{args.netlist} vs {args.vcd}: {len(lines)} clock cycles, {compared} output values compared"
    )
    for m in mismatches[:20]:
        print(
            f"  MISMATCH at {m.time * rec.unit_ps / 1000:g} ns: {m.signal} expected {m.expected}, simulated {m.simulated}"
        )
    if mismatches:
        sys.exit(f"{len(mismatches)} mismatches")
    print("  all outputs match the recording")


if __name__ == "__main__":
    main()
