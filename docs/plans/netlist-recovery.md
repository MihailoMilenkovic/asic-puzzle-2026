# Plan: recover the puzzle netlist and solve the puzzle

## Why

`puzzle.gds` is a layout without a netlist. To find the input that makes
`success` go high, we must first turn the layout back into a gate-level
netlist that we can trust, then understand and solve it.
[`../07-netlist-recovery.md`](../07-netlist-recovery.md) explains the
method.

## Facts that shape the plan

- The cells are the public `sky130_fd_sc_hd` cells, with their names and
  their pin labels (for example `A`, `B`, `Y` on li1 in `nand2_2`). So we
  extract only the wiring between cells, not transistors.
- The top cell keeps its port labels: `I`, `O[0]`-`O[7]`, `clk`, `enable`,
  `rst_n`, `success`.
- `example_inputs.vcd` records the inputs **and** the outputs `O` and
  `success` for 625 time steps. It is a test for the recovered puzzle
  netlist.
- The warm-up has the answer key for every step
  ([`../flow/README.md`](../flow/README.md)).

## Steps

```
 1 extract --> 2 check on the puzzle --> 3 understand --> 4 solve --> 5 answer
 (warm-up      (simulate vs the VCD)      (blocks,         (BMC or      (simulate the
  first)                                   registers)       analysis)    output generator)
```

| Step | Output | Done when | Status |
|---|---|---|---|
| 1 Extractor, tested on the warm-up | `tools/extract_netlist.py`, `netlists/warmup.v`, `netlists/puzzle.v` | the extracted warm-up netlist is proven equivalent to `00_source.v` (`tools/equiv_warmup.sh`), and its nets are identical to the DEF `NETS` | done: proven; 84 of 84 nets identical |
| 2 Puzzle netlist checked | `tools/simulate.py`; `netlists/puzzle.v` trusted | each net has one driver (or is an input port), and a simulation with the inputs of `example_inputs.vcd` gives its `O` and `success` at every time step | done: all 626 values in 313 cycles match |
| 3 Structure | `docs/11-puzzle-structure.md`, `tools/analyze_netlist.py`, `tools/probe_rules.py` | each region in `layout.png` is mapped to its cells and registers | done: all 92 flip-flops in 12 blocks; the chip checks a Star Battle puzzle |
| 4 Solve | `tools/solve_chip.py`, `tools/solve_rules.py`, `docs/12-solving-the-puzzle.md` | a simulation shows `success` = 1 | done: SAT on the netlist and z3 on the rules give the same unique grid |
| 5 Answer | `tools/run_bits.py` | from a simulation of the full design | done: `(* TWO STARS *)` |

One PR per step. Steps 3 and 4 are the puzzle itself: we work through them
together, and the tools support the analysis.

## Decisions

| Decision | Choice | Why |
|---|---|---|
| Extractor | KLayout Python (`klayout` on pip), `LayoutToNetlist` | scriptable, hierarchical, and it keeps each cell as a subcircuit with its labelled pins. Magic needs the full PDK and extracts transistors that we do not need. |
| Cell contents | the extractor XORs each cell with the library GDS cell of the same name, and stops on any difference | a cell changed under its library name would change the logic; the name is used only after the shapes are checked |
| Library version | the ciel build of open_pdks `8afc8346` (hd library at commit `892688b`) | the version that made the puzzle: every cell matches exactly. The ORFS and Google copies are older: 3 cells differ by small layout fixes |
| Validation of the extractor | equivalence proof + exact DEF net comparison on the warm-up | the proof checks the function; the DEF comparison checks the structure, for example clock buffers, which the proof cannot see |
| Port directions | from the Liberty pin directions | the GDS does not record them |
| Simulator | Icarus Verilog with the official cell models from the same open_pdks build | the YoWASP Yosys has no `sim` command; the official models are independent of the Liberty file that the extractor uses |

## Findings and deviations

- Step 1: extracting from li1 up was not enough. `a31oi_2` splits input
  `A1` over li1 pieces that only poly joins, which showed as one undriven
  net. The extractor now connects poly, except the "poly short" devices of
  `conb_1`. With the library version that made the puzzle, all 69 puzzle
  cells and all 18 warm-up cells are identical to the library. The two `INTERNAL_*` cells are rectangles outside the die. See
  [`../07-netlist-recovery.md`](../07-netlist-recovery.md).
- Step 2: the input is 121 bits, one per clock while `enable` is 1; the
  output is ASCII text on `O`, one character per clock; both example inputs
  get `TRY AGAIN` ([`../10-puzzle-interface.md`](../10-puzzle-interface.md)).
  The recording exercises 83% of the nets. 20 `dfrtp` flip-flops never
  change in it: a place to start step 3.
- Step 3: the input is an 11 x 11 grid, not text (the example inputs only
  look like ASCII). The chip checks Star Battle: 2 stars per row, column and
  region, none touching. Step 3e (per-block Verilog proven equivalent) was
  not done; the rules are checked by probes and, in step 4, by two
  independent solutions that agree.
- Steps 4 and 5: SAT on the unrolled netlist found the input in 13 s,
  without the rules; z3 on the probed rules found the same grid and proved
  it unique. The gate-level simulation prints `(* TWO STARS *)`.
