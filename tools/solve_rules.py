"""Solve the puzzle from its rules: Star Battle on the grid of
tools/puzzle_rules.json (from probe_rules.py), with the z3 solver.

Usage: python solve_rules.py [--out <bits.txt>]

One Boolean variable per cell (True = star). The constraints:
  - exactly 2 stars in each row, each column and each region;
  - no two stars on cells that touch (the offsets in touch_offsets).
After the first solution, the script adds "not this grid" and asks again, to
check that the solution is unique.

Prints the grid and the 121 bits (row 0 first, a star is 1); with --out, also
writes the bits to a file for run_bits.py.
"""

import argparse
import json
from pathlib import Path
from typing import NamedTuple

import z3  # type: ignore[import-untyped]  # z3-solver ships no type stubs

RULES = Path(__file__).resolve().parent / "puzzle_rules.json"
STARS = 2


class Rules(NamedTuple):
    size: int
    regions: list[str]  # one string per row, one letter per cell
    touch_offsets: list[tuple[int, int]]  # (row, column) offsets that touch


def read_rules(path: Path) -> Rules:
    data = json.loads(path.read_text())
    return Rules(
        int(data["size"]),
        [str(row) for row in data["regions"]],
        [(int(dr), int(dc)) for dr, dc in data["touch_offsets"]],
    )


def model(rules: Rules) -> tuple[z3.Solver, list[list[z3.BoolRef]]]:
    size, regions, offsets = rules
    x = [[z3.Bool(f"star_{r}_{c}") for c in range(size)] for r in range(size)]
    solver = z3.Solver()

    def exactly(cells: list[z3.BoolRef]) -> z3.BoolRef:
        return z3.PbEq([(cell, 1) for cell in cells], STARS)

    for r in range(size):
        solver.add(exactly(x[r]))
    for c in range(size):
        solver.add(exactly([x[r][c] for r in range(size)]))
    for letter in sorted(set("".join(regions))):
        solver.add(
            exactly(
                [
                    x[r][c]
                    for r in range(size)
                    for c in range(size)
                    if regions[r][c] == letter
                ]
            )
        )
    for r in range(size):
        for c in range(size):
            for dr, dc in offsets:
                rr, cc = r + dr, c + dc
                if 0 <= rr < size and 0 <= cc < size and (rr, cc) > (r, c):
                    solver.add(z3.Not(z3.And(x[r][c], x[rr][cc])))
    return solver, x


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--out", type=Path, help="write the 121 bits to this file")
    args = parser.parse_args()
    rules = read_rules(RULES)
    solver, x = model(rules)
    size = len(x)

    if solver.check() != z3.sat:
        raise SystemExit("no solution: the rules are inconsistent")
    m = solver.model()
    stars = [[z3.is_true(m.eval(x[r][c])) for c in range(size)] for r in range(size)]
    bits = "".join(
        "1" if stars[r][c] else "0" for r in range(size) for c in range(size)
    )

    solver.add(
        z3.Or([x[r][c] != stars[r][c] for r in range(size) for c in range(size)])
    )
    unique = solver.check() == z3.unsat

    for r in range(size):
        print(
            " ".join(
                "*" if stars[r][c] else rules.regions[r][c].lower() for c in range(size)
            )
        )
    print(f"bits: {bits}")
    print(f"unique: {unique}")
    if args.out:
        args.out.write_text(bits + "\n")
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
