# 04 Standard cells

A **standard cell** is a logic gate that is drawn once as a GDS cell and
placed many times. A **standard cell library** is the set of these cells for
one process. The puzzle uses the sky130 `hd` ("high density") library,
`sky130_fd_sc_hd`.

## A library is more than NAND

NAND can build any logic function. But a real library has hundreds of cells,
because a specific cell is usually smaller and faster than a combination of
NANDs. The small warm-up design already uses 18 cell types
(`warmup/01_netlist.v`):

| Count | Cell | Function |
|---:|---|---|
| 93 | `tapvpwrvgnd_1` | physical only: connects the well and substrate to power |
| 58 | `decap_3` | physical only: a capacitor that keeps the supply stable |
| 16 | `mux2_1` | X = S ? A1 : A0 |
| 16 | `dfrtp_2` | D flip-flop with reset: stores 1 bit |
| 8 | `nor2_2` | Y = NOT (A OR B) |
| 7 | `and2_2` | X = A AND B |
| 5 | `xor2_2` | X = A XOR B |
| 5 | `or2_2` | X = A OR B |
| 5 | `a31o_2` | X = (A1 AND A2 AND A3) OR B1 |
| 4 | `nand2_2` | Y = NOT (A AND B) |
| 3 | `xnor2_2` | Y = NOT (A XOR B) |
| 3 | `clkbuf_16` | clock buffer, drive strength 16 |
| 2 | `and4bb_2` | 4-input AND, two inputs inverted |
| 1 each | `and3_2`, `a21o_2`, `a21bo_2`, `a21boi_2`, `o21bai_2` | see the name decoder below |

## How cells are built from CMOS stages

[03](03-cmos-logic.md) shows that one CMOS stage can only make an inverting
function. So cells fall into two groups:

**One stage:** NOT, NAND, NOR, and the AND-OR-INVERT (AOI) and
OR-AND-INVERT (OAI) cells.

**Two or more stages:** everything else. Usually this is one inverting stage
plus an inverter:

```
 A --+-------+
     | NAND2 |-- n --[ INV ]-- Y = A AND B      and2: 4 + 2 = 6 transistors
 B --+-------+
```

| Cell | Usually built as |
|---|---|
| `and2` | NAND2 + INV |
| `or2` | NOR2 + INV |
| `buf` | INV + INV, with a bigger second stage to drive a long wire |
| `a21o` | AOI21 + INV |

### AOI and OAI: bigger functions in one stage

You can mix series and parallel inside one stage:

```
 a21oi:  Y = NOT( (A1 AND A2) OR B1 )

 NMOS network:  (A1 in series with A2) in parallel with B1
 PMOS network:  the mirror: (A1 in parallel with A2) in series with B1
```

This is 6 transistors in one stage. With separate gates, AND2 + NOR2 would
need 10 transistors in 2 stages.

## Reading sky130 cell names

| Part of the name | Meaning | Example |
|---|---|---|
| `inv`, `buf`, `nand`, `nor`, `and`, `or`, `xor`, `xnor` | base function | `nand2` |
| digit after the function | number of inputs | `and3` = 3 inputs |
| `a` or `o`, then digits | AND or OR groups of that size, then an OR or AND of the groups | `a31o` = (A1 AND A2 AND A3) OR B1 |
| `i` at the end | inverted output | `a21oi`, `o21ai` |
| `b` | an input that the cell inverts inside; its pin name ends in `_N` | `and4bb`, `a21boi` |
| `_1`, `_2`, `_4`, `_16` | **drive strength**: bigger transistors, more output current | `nand2_2`, `clkbuf_16` |
| `mux2` | 2-input multiplexer | `mux2_1` |
| output pin `Y` or `X` | `Y` for an inverting output, `X` for a non-inverting one | `nand2`: `Y`; `and2`: `X` |
| `df...` | D flip-flop; letters give reset, set and output options | `dfrtp` |

The `A_N` pin labels in `puzzle.gds` are inputs of `b` cells.

## Layout of a cell

Every `hd` cell is 2.72 um tall. Cells sit next to each other in rows and
share power rails:

```
 ===================== VPWR rail (met1) =====================  always 1.8 V
 | cell | cell | cell | cell | cell |      <- one row
 ===================== VGND rail (met1) =====================  always 0 V
 | cell | cell | cell | cell | cell |      <- next row, flipped, shares the rail
 ===================== VPWR rail (met1) =====================
```

Inside each cell, PMOS transistors sit in an n-well in the top half and NMOS
transistors in the bottom half. An inverter is one poly line that crosses two
diff areas:

```
  ===================== VPWR (met1 rail) =================
  .  n-well  .  [p+ diff]  ||  [p+ diff]  .   <- PMOS
  .           .     |      ||      |       .
                  to VPWR  ||   Y (li1)
                           ||  <- poly: input A, the gate of both
                  to VGND  ||   Y (li1)
                    |      ||      |
             [n+ diff]  ||  [n+ diff]         <- NMOS
  ===================== VGND (met1 rail) =================
```

li1 connects the two drains to form the output Y.

## Combinational and sequential cells

- **Combinational** cells (all the gates above): the output depends only on
  the inputs now.
- **Sequential** cells (flip-flops and latches): they **store** a bit. A
  flip-flop updates its stored bit only on a clock edge. It is built from the
  same transistors: inverters in a loop that holds a value, plus switches
  that let a new value in.

## What this means for the puzzle

`puzzle.gds` keeps the full library name of every logic cell, for example
`sky130_fd_sc_hd__a2111oi_2`. So you do not need to analyse cells from their
transistors:

1. Read each cell's function from the library's Verilog model.
2. Check that each cell's shapes match the library's GDS for that cell, so
   that a changed cell under a library name does not go unnoticed.

If a cell does not match, analyse its transistors: find the NMOS network,
mark which transistors are in series and which are in parallel, and write the
function.

Next: [05 The sky130 PDK](05-sky130-pdk.md).
