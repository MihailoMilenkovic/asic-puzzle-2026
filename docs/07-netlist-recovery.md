# 07 Netlist recovery

A **netlist** is a list of cell instances and the wires (nets) that connect
their pins. GDS has no netlist ([01](01-gds-format.md)), so we must
reconstruct one from overlapping shapes.

## Two levels

```
GDS level                     circuit level                   logic level
sky130_fd_sc_hd__nand2_2  ->  transistors + nets A, B, Y  ->  Y = NOT (A AND B)
SREF of that cell         ->  one instance of that gate
met1/met2 shapes          ->  the nets between instances
```

1. **Inside each cell type:** find the transistors and their nets, and
   derive the logic function. This is done once per cell type, not once per
   instance. In `puzzle.gds` the cell names give the function directly (see
   below).
2. **Between cells:** follow metal and vias from pin to pin. That gives a
   **gate-level netlist**.

## How extraction works

An extractor applies the rules from [02](02-silicon-and-transistors.md)
and [05](05-sky130-pdk.md):

1. **Nets:** shapes on the same conducting layer that touch or overlap are
   one net.
2. **Layer changes:** a contact or via shape connects the layer below it to
   the layer above it where it overlaps both.
3. **Transistors:** compute `poly AND diff`. Each separate region of overlap
   is one transistor. Its gate net is the poly net, and its source and drain
   nets are the diff islands on each side.
4. **Type:** a transistor in nwell with p+ implant (`psdm`) is a PMOS. One
   outside nwell with n+ implant (`nsdm`) is an NMOS.
5. **Names:** a label (`TEXT`) on a net gives the net its name, for example a
   cell pin `A` or `Y`.

## Shortcut: match cells against the library

The puzzle's cells come from the public `sky130_fd_sc_hd` library, and
`puzzle.gds` keeps their names:

| Cells in `puzzle.gds` | Content |
|---|---|
| 69 `sky130_fd_sc_hd__*` cells | logic, flip-flops, buffers, and physical cells (tap, decap, diode) |
| 9 `VIA_*` cells | via stacks between layers |
| `INTERNAL_3`, `INTERNAL_7` | one outline rectangle on layer 200/0 each; no transistors, no pins |
| `puzzle` | the top cell, with 9,875 instances |

What the file does not keep is the **net names**. The top cell labels only
its ports (`I`, `O[0]`-`O[7]`, `clk`, `enable`, `rst_n`, `success`, `VPWR`,
`VGND`).

So the library gives each cell's function, from its Verilog model, and no
transistor analysis is needed. Compare each cell's shapes with the library's
GDS for that cell, to confirm that no cell was changed under its library
name. Only a cell that does not match needs transistor-level analysis.

## Tools

| Tool | Use |
|---|---|
| [Magic][magic] + the sky130 tech file | `gds read`, `extract all`, `ext2spice`: a SPICE netlist of transistors and nets. The standard open-source extractor for sky130. |
| [KLayout][klayout] netlist extraction | Define layers and connections in a script (Ruby LVS deck or Python `LayoutToNetlist`) and extract a netlist. See the [LVS overview][klayout-lvs]. |
| [Netgen][netgen] | Compares two netlists (LVS). Use it to check a cell match. |
| [Yosys][yosys] | Reads, simulates and transforms gate-level Verilog netlists. |
| [HAL][hal] | A framework for analysing gate-level netlists in reverse engineering. |
| [Degate][degate] | Gate recognition from chip images by template matching. |

## Test the flow on the warm-up first

`warmup/` has the same design at every stage:

```
00_source.v -> 01_netlist.v -> 02_netlist_with_power_rails.v
            -> 03_post_place_and_route.def -> 04_final.gds
```

Run the recovery flow on `warmup/04_final.gds`, and compare the result with
`warmup/01_netlist.v`. When they match, run the same flow on `puzzle.gds`.

## Research on hardware reverse engineering

Papers on chip reverse engineering usually follow this pipeline:

```
chip -> remove layers + electron microscope images -> stitch and segment
     -> layout -> gate recognition -> gate-level netlist -> functional analysis
```

The puzzle starts with a perfect layout, so it skips the physical half. The
papers below cover the overall pipeline and the analysis after the netlist.

| Paper | Topic |
|---|---|
| R. Torrance, D. James, "The State-of-the-Art in IC Reverse Engineering", CHES 2009, LNCS 5747, pp. 363-381. [doi:10.1007/978-3-642-04138-9_26][torrance] | Overview of the full pipeline, from an industry lab (Chipworks). |
| S. E. Quadir et al., "A Survey on Chip to System Reverse Engineering", ACM JETC 13(1), 2016. [doi:10.1145/2755563][quadir] | Survey of reverse engineering at chip, board and system level. |
| P. Subramanyan et al., "Reverse Engineering Digital Circuits Using Structural and Functional Analyses", IEEE TETC 2(1), pp. 63-80, 2014. [PDF][subramanyan] | Algorithms that find registers, counters and adders in a flat gate-level netlist. Useful after the netlist is recovered. |
| M. Fyrbiak et al., "HAL - The Missing Piece of the Puzzle for Hardware Reverse Engineering, Trojan Detection and Insertion", IEEE TDSC 16(3), pp. 498-510, 2019. [ePrint 2017/783][hal-paper] | The HAL netlist analysis framework. |
| "Hardware Reverse Engineering: Overview and Open Challenges", 2019. [arXiv:1910.01518][hwre-overview] | Overview of open problems. |

[magic]: https://github.com/RTimothyEdwards/magic
[netgen]: https://github.com/RTimothyEdwards/netgen
[klayout]: https://www.klayout.de/
[klayout-lvs]: https://www.klayout.de/doc/manual/lvs_overview.html
[yosys]: https://github.com/YosysHQ/yosys
[hal]: https://github.com/emsec/hal
[degate]: https://github.com/DegateCommunity/Degate
[torrance]: https://doi.org/10.1007/978-3-642-04138-9_26
[quadir]: https://doi.org/10.1145/2755563
[subramanyan]: https://cse.iitk.ac.in/users/spramod/papers/tetc14.pdf
[hal-paper]: https://eprint.iacr.org/2017/783
[hwre-overview]: https://arxiv.org/abs/1910.01518
