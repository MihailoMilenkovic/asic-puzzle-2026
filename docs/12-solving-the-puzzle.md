# 12 Solving the puzzle

Two independent ways to find the input that makes `success` 1, and the
checks that they agree. The answer that the chip prints:

```
 (* TWO STARS *)
```

## Two methods

| | A. SAT on the netlist | B. Constraints on the rules |
|---|---|---|
| Tool | `tools/solve_chip.py` (Yosys `sat`) | `tools/solve_rules.py` (z3) |
| Input | `netlists/puzzle.v` and the Liberty cell functions | `tools/puzzle_rules.json`: the regions and the touch rule, probed from the netlist |
| Knows the rules? | **no**: it sees only gates | **yes**: it needs [11-puzzle-structure.md](11-puzzle-structure.md) |
| Problem size | 132 copies of the circuit: about 1.6 million variables, 4 million clauses | 121 variables, 453 constraints |
| Time | 13 s | 0.2 s |
| Proves uniqueness? | no | yes |

They answer different questions. A finds an input that the chip accepts,
without understanding the chip. B solves the puzzle that we think the chip
checks. If they agree, our reading of the rules is right.

### A. SAT on the netlist (bounded model checking)

This is the method of [09-formal-verification.md](09-formal-verification.md):

1. `tools/sat_wrapper.v` drives the netlist like the example test bench: one
   reset cycle, one idle cycle, 121 cycles with `enable = 1`, then
   `enable = 0`. Only `I` is free.
2. Yosys reads the cell functions from the Liberty file, and `async2sync`
   turns the asynchronous resets into synchronous ones, because the SAT
   model works in whole clock cycles.
3. `sat -seq 132 -prove success 0` unrolls the circuit over 132 cycles and
   tries to prove that `success` is always 0. The proof fails, and the
   counterexample is an input that sets `success`.

Trying all inputs is impossible (2^121), but the solver does not try them
one by one: it learns which partial choices cannot work, and prunes them.
The wrapper was checked first with the example input, for which the model
prints `TRY AGAIN` at the same cycles as the recording.

### B. Constraints on the rules

One Boolean variable per cell, `star[r][c]`, and these constraints:

```
 for each row r:        star[r][0] + ... + star[r][10]          = 2
 for each column c:     star[0][c] + ... + star[10][c]          = 2
 for each region R:     sum of star[r][c] over the cells of R   = 2
 for touching cells:    not (star[r][c] and star[r'][c'])
```

z3 solves it, then the script adds "not this grid" and asks again: there is
no second solution, so the puzzle is **unique**, as a well-made Star Battle
is. The same model works as an integer linear program (0/1 variables, the
same sums, `star + star' <= 1` for touching cells).

## The solution

`*` is a star; the letters are the regions of the empty cells.

```
          0 1 2 3 4 5 6 7 8 9 10
 row  0   a a a a a b b * d * e
 row  1   * a f a a * c c d d e
 row  2   a a f b b b b * c * e
 row  3   * a * b g g g e c c e
 row  4   f a f b * e * e e e e
 row  5   f f * b g g g e * h h
 row  6   b b b b * b g e h i *
 row  7   b * j j g g * e h i i
 row  8   b j j * e e e e h i *
 row  9   b b j k k * e e * h h
 row 10   b * j * e e e e e e e
```

As 121 bits, row 0 first, a star is 1:

```
0000000101010000100000000000010101010000000000001010000001000001000000100000101000010000000100000010000010010001010000000
```

A first step by hand: region K has 4 cells, (8,3), (9,3), (9,4) and (10,3).
Every pair of them touches except (8,3) and (10,3), so both must be stars.

## The checks

| Check | Result |
|---|---|
| A and B give the same 121 bits | identical |
| B: a second solution | none: the solution is unique |
| `run_bits.py`: the bits through the gate-level netlist in Icarus Verilog, with the official cell models | `success = 1`, `O = "(* TWO STARS *)"` |
| The same solution with one star moved one cell to the right | `success = 0`, `O = "TRY AGAIN"` |
| The example inputs, the same way | `success = 0`, `O = "TRY AGAIN"`, as in the recording |

The message comes from the output generator, which uses the checksum LFSR,
a hash of all 121 bits. "TWO STARS" fits a 2-star Star Battle, and it ties
back to the clues ([puzzle-clues.md](puzzle-clues.md)).

## Run it

```bash
tools/fetch_pdk.sh
python tools/solve_chip.py --out tools/build/solution_chip.txt     # A, about 15 s
python tools/probe_rules.py                                        # the rules for B
python tools/solve_rules.py --out tools/build/solution_rules.txt   # B
cmp tools/build/solution_chip.txt tools/build/solution_rules.txt
python tools/run_bits.py --file tools/build/solution_rules.txt     # what the chip says
```
