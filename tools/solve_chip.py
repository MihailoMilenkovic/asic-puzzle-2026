"""Solve the puzzle from the netlist alone: ask a SAT solver for input bits
that make the success output 1. No knowledge of the puzzle's rules is used.

Usage: python solve_chip.py [--out <bits.txt>] [--timeout <seconds>]

How it works (bounded model checking, docs/09-formal-verification.md):
  1. Yosys reads the cell functions from the Liberty file, the netlist, and
     sat_wrapper.v, which drives reset and enable like the test bench and
     leaves only I free.
  2. "sat -seq 132" unrolls the circuit over 132 clock cycles: one copy of
     the logic per cycle, about 1.6 million SAT variables.
  3. "-prove success 0" asks the solver to prove that success is always 0.
     If the proof fails, the counterexample is an input that sets success:
     the solution.
  4. The script reads the value of I in the 121 input cycles from the log.

Set YOSYS to use another Yosys binary (default: yowasp-yosys, which can only
open files under the current directory, so the script runs from the
repository root).
"""

import argparse
import os
import re
import subprocess
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent
STEPS = 132  # 1 reset + 1 idle + 121 input + the check, with margin
FIRST_BIT_STEP = 3  # sat_wrapper.v: cnt = 2 in step 3


def script(timeout: int) -> str:
    return "\n".join(
        [
            "read_liberty -ignore_miss_func tools/sky130_fd_sc_hd__tt_025C_1v80.lib",
            "read_verilog netlists/puzzle.v",
            "read_verilog tools/sat_wrapper.v",
            "hierarchy -top sat_wrapper",
            "proc",
            "flatten",
            "async2sync",  # the SAT model works in whole clock cycles
            "opt_clean",
            f"sat -seq {STEPS} -prove success 0 -set-init-zero -show-inputs -timeout {timeout} sat_wrapper",
        ]
    )


def input_bits(log: str) -> str:
    """The value of I in each input cycle of the counterexample."""
    if "model found: FAIL!" not in log:
        raise SystemExit(
            "no input found: the solver proved success is always 0, or timed out"
        )
    model = log[log.rindex("model found") :]
    values = {
        int(m.group(1)): m.group(2)
        for m in re.finditer(r"^\s+(\d+)\s+\\I\s+\S+\s+\S+\s+([01])\s*$", model, re.M)
    }
    return "".join(values[s] for s in range(FIRST_BIT_STEP, FIRST_BIT_STEP + 121))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--out", type=Path, help="write the 121 bits to this file")
    parser.add_argument(
        "--timeout", type=int, default=3600, help="solver timeout in seconds"
    )
    args = parser.parse_args()
    build = TOOLS / "build"
    build.mkdir(exist_ok=True)
    ys = build / "solve_chip.ys"
    log = build / "solve_chip.log"
    ys.write_text(script(args.timeout) + "\n")
    yosys = os.environ.get("YOSYS", "yowasp-yosys")
    subprocess.run([yosys, "-q", "-l", str(log), "-s", str(ys)], cwd=REPO, check=True)
    bits = input_bits(log.read_text())
    print(f"bits: {bits}")
    if args.out:
        args.out.write_text(bits + "\n")
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
