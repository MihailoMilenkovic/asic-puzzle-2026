"""Send 121 input bits through the gate-level puzzle netlist, and print what
the chip answers.

Usage: python run_bits.py <bits>      121 characters of 0 and 1, row 0 first
       python run_bits.py --file <f>  the same, read from a file

The bits are sent like the example test bench (example_inputs.vcd): three
clock cycles of reset, one idle cycle, then one bit per clock with enable = 1,
then enable = 0. The script prints success after the last cycle, and the
bytes that appear on O, as ASCII.

It uses the test bench and Icarus Verilog runner of simulate.py.
"""

import argparse
from pathlib import Path

from simulate import TOOLS, Change, Port, Recording, read_ports, run, write_testbench

NETLIST = TOOLS.parent / "netlists" / "puzzle.v"
PERIOD = 10_000  # ps, the clock period of the example recording
RESET_CYCLES = 3
OUTPUT_CYCLES = 20  # after enable falls; the message is 10 to 15 characters


def stimulus(bits: str) -> Recording:
    """The input waveforms, in the same format that read_vcd returns."""
    half = PERIOD // 2
    cycles = RESET_CYCLES + 1 + len(bits) + OUTPUT_CYCLES
    clk = [Change(k * half, "1" if k % 2 else "0") for k in range(2 * cycles + 1)]
    data_start = (RESET_CYCLES + 1) * PERIOD
    changes = {
        "clk": clk,
        "rst_n": [Change(0, "0"), Change(RESET_CYCLES * PERIOD, "1")],
        "enable": [
            Change(0, "0"),
            Change(data_start, "1"),
            Change(data_start + len(bits) * PERIOD, "0"),
        ],
        "I": [Change(0, "0")]
        + [Change(data_start + k * PERIOD, b) for k, b in enumerate(bits)],
    }
    return Recording(1, changes)


def answer(lines: list[str], ports: dict[str, Port]) -> tuple[str, str]:
    """success at the end, and the non-zero bytes of O in order, as ASCII.
    There is one line per clock cycle, and the chip shows each character for
    one cycle, so every non-zero value is one character."""
    outputs = [n for n, p in ports.items() if p.direction == "output"]
    message, success = "", "x"
    for line in lines:
        values = dict(zip(outputs, line.split()[1:]))
        if "x" not in values["O"] and int(values["O"], 2):
            message += chr(int(values["O"], 2))
        success = values["success"]
    return success, message


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("bits", nargs="?")
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()
    bits = (args.file.read_text() if args.file else args.bits or "").strip()
    if len(bits) != 121 or set(bits) - {"0", "1"}:
        parser.error("need exactly 121 characters of 0 and 1")

    module, ports = read_ports(NETLIST)
    build = TOOLS / "build"
    build.mkdir(exist_ok=True)
    testbench = build / "tb_run_bits.v"
    write_testbench(testbench, module, ports, stimulus(bits))
    lines = run(NETLIST, testbench, TOOLS, build / "tb_run_bits.vvp")
    success, message = answer(lines, ports)
    print(f"success = {success}")
    print(f"O = {message!r}")


if __name__ == "__main__":
    main()
