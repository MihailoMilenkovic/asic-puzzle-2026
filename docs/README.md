# ASIC fundamentals for the puzzle

These notes explain what is inside `puzzle.gds` and how to get from its
shapes back to a circuit. They start at the file format, go down to the
silicon, and come back up to logic gates and netlists.

## Reading order

| Doc | Question it answers |
|---|---|
| [01 GDS format](01-gds-format.md) | What is in a `.gds` file, byte by byte? |
| [02 Silicon and transistors](02-silicon-and-transistors.md) | What are diff and poly, and how is a transistor a switch? |
| [03 CMOS logic](03-cmos-logic.md) | Why do we need NMOS and PMOS, and how do NOT, NAND and NOR work? |
| [04 Standard cells](04-standard-cells.md) | Which gates does a library provide, and how do you read sky130 cell names? |
| [05 The sky130 PDK](05-sky130-pdk.md) | What is a PDK, and what does each layer in `puzzle.gds` mean? |
| [06 Library design and minimality](06-library-design-and-minimality.md) | How is a cell set chosen, and what can be proven about it? |
| [07 Netlist recovery](07-netlist-recovery.md) | How do you turn the GDS back into a netlist? |
| [08 Memory](08-memory.md) | How do flip-flops, SRAM, DRAM and caches differ? |
| [09 Formal verification](09-formal-verification.md) | How far does SAT-based equivalence checking scale, what else can it do, and can it check a compiler? |
| [10 Puzzle interface](10-puzzle-interface.md) | What do the puzzle's pins do, and what does the example recording show? |
| [11 Puzzle structure](11-puzzle-structure.md) | What does each part of the puzzle chip do, and how do we find out? |
| [12 Solving the puzzle](12-solving-the-puzzle.md) | How do SAT on the netlist and constraints on the rules each find the answer? |

```
 01 file format --> 02 transistors --> 03 CMOS gates --> 04 cells --> 05 PDK layers
                                                            |
                                         06 why these cells  +--> 07 GDS -> netlist
                                                            |
                                                            +--> 08 memory
```

## The flow series

[flow/](flow/README.md) follows the warm-up design through the flow that made
it: PDK inputs, RTL, synthesis, netlists, place and route, and stream out.
Read it after 05 and before 07: 07 runs the last steps of that flow
backwards.

## Puzzle clues

- [Puzzle clues](puzzle-clues.md): every hint found in the files, how it was
  decoded, and what we think it means.

## Plans

- [Netlist recovery](plans/netlist-recovery.md): the steps from `puzzle.gds` to
  the answer, with their status.

## Related files

- `tools/gds.ksy`: a commented Kaitai Struct description of GDS records.
  `tools/README.md` explains how to run it.
- `warmup/`: a small design at every stage of the flow, from Verilog to GDS.
  Use it to test a netlist-recovery flow against a known answer.
