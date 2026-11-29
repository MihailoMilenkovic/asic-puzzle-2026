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
transistor analysis is needed, if each cell's shapes match the library's GDS
for that cell. `tools/extract_netlist.py` checks this for every cell (see
below). Only a cell that does not match would need transistor-level
analysis.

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

## Our extractor: `tools/extract_netlist.py`

The script uses KLayout's `LayoutToNetlist`. It extracts only the wiring
between the cells, plus the poly that joins the pieces of one input pin:

```
 poly --licon-- li1 --mcon-- met1 --via-- met2 --via2-- met3 --via3-- met4 --via4-- met5
 66/20  66/44   67/20  67/44  68/20 68/44  69/20  69/44  70/20  70/44  71/20  71/44  72/20

 labels: <layer>/5, for example 67/5 for the pin labels inside the cells
```

**Why poly.** In `a31oi_2`, input `A1` is several li1 pieces that only the
poly gate joins; the library SPICE netlist shows `A1` on four transistor
gates. The router may connect the driver to one piece and another load to a
second piece. Without poly, the extractor sees two nets: one without a
driver, and one on a pin without a label. That happened in `puzzle.gds`
until poly was added.

**Why not all poly.** In the tie cell `conb_1`, poly is a "short" device
from `HI` to `VPWR` and from `LO` to `VGND` (library SPICE:
`X1 HI VPWR VNB short`), marked by layer 66/15 ("poly short" in the sky130
layer table). Poly under that marker is removed before connecting, or the
tie outputs would merge with the supplies. Diffusion is never connected: it
would join each transistor's source and drain through its channel.

1. **Connect.** Shapes on one layer that touch are one net, and a cut joins
   the layer below to the layer above. A label names the net that it is on.
2. **Keep the cells as black boxes.** KLayout extracts hierarchically, so
   each standard cell becomes a subcircuit. A net inside a cell that is
   connected from outside becomes a pin, with the name of its label (`A`,
   `B`, `Y`, ...). The `VIA_*` cells are only wiring, so they are flattened.
3. **Classify the nets.** Nets with `VPWR` or `VGND` pins are the supply.
   The others are signals. Each signal net must have at most one driver;
   two drivers is an error (a short), and so is a cell pin that is split
   into two nets or has no label.
4. **Find the port directions.** The GDS does not record them. A port net
   that a cell output drives is an output; the others are inputs. The
   Liberty file says which cell pins are outputs.
5. **Write Verilog.** Each net is named after its port label, or after the
   pin that drives it (for example `u118_X`). Each instance has a comment
   with its position, for the structure analysis later.

### Results on the warm-up

| Check | Result |
|---|---|
| Instances | 230, the same as the DEF `COMPONENTS` |
| Signal nets | 84, the same as the DEF `NETS` |
| Each net vs the DEF (instances matched by position) | 84 of 84 identical |
| `tools/equiv_warmup.sh` on the extracted netlist | proven equivalent to `00_source.v` |

The proof checks the function, and the DEF comparison checks the
structure, for example the clock tree buffers, which do not change the
function.

### Results on the puzzle

| | Count |
|---|---:|
| Instances | 1618, of which 676 tap and 204 decap cells |
| Flip-flops | 92: 84 `dfrtp`, 4 `dfstp`, 4 `dfxtp` |
| Signal nets | 723, each with exactly one driver or a port |
| Ports | `I`, `O[7:0]`, `clk`, `enable`, `rst_n`, `success` |

Things that the extraction found:

- **Six tie-cell outputs with no load.** A `conb_1` has a constant-1 and a
  constant-0 output, and a design usually uses one of them. This is normal.
- **Three nets with no cell pins,** in both files. Each is about 300-600
  small met2 rectangles with nested bounding boxes around one centre: a
  drawing, not wiring. The DEF of the warm-up does not have them.
- **`INTERNAL_3` and `INTERNAL_7` are outside the die,** in one row at
  y = -52.72 um (the die starts at y = 0). They are 36 rectangles on layer
  200/0, in two widths, 1.38 um and 4.14 um (three times wider). They do not
  touch the circuit.

### Checking the cells against the library

The netlist names each instance by its cell type, and later steps use that
name to know what the cell computes. The name is safe to use only if the
shapes inside the cell really are that library cell. So before it extracts
anything, the script compares each cell in the GDS with the cell of the same
name in the library GDS (`tools/fetch_pdk.sh` downloads it).

On each layer, the XOR of the two cells is the area that is in one cell but
not in the other. If the XOR is empty on every layer, and the labels are the
same at the same positions, the cell is an identical copy. Any difference
stops the script.

| | Cell types | Identical to the library |
|---|---:|---:|
| Warm-up | 18 | 18 |
| Puzzle | 69 | 69 |

The check fails when it should. Three changed copies of `nand2_2` were each
rejected: a deleted diffusion shape (layer 65/20), a moved label, and a small
li1 bridge between inputs `A` and `B` (layer 67/20). The bridge touches no
transistor, but it still changes the XOR.

#### Finding the library version

The cells match exactly only with the right version of the library. The
`hd` library is developed in
[fossi-foundation/skywater-pdk-libs-sky130_fd_sc_hd](https://github.com/fossi-foundation/skywater-pdk-libs-sky130_fd_sc_hd).
The older copies in Google's repository and in OpenROAD-flow-scripts are
from 2020. Against them, three puzzle cells differ, by layout fixes made
later:

| Date | Commit | Change | In the puzzle? |
|---|---|---|---|
| 2024-09-17 | `c33c95b` | `conb_1`: npc (a processing marker) fixed | yes |
| 2025-06-23 | `104ec17`, `892688b` | `o211a_2`, `and4b_2`: licon and poly moved by 10 to 40 nm | yes |
| 2025-07-20 | `aed07ad` | `conb_1`: the "poly short" marker made taller | no |

So the puzzle was made with the library at `892688b`. open_pdks, which
builds the PDK that OpenLane uses, pinned exactly that commit from
2025-06-25 to 2025-07-20. Its prebuilt release for open_pdks `8afc8346`
(2025-07-14, from `fossi-foundation/ciel-releases`) contains it, and
`tools/fetch_pdk.sh` downloads that release. With it, every cell of both
files matches. The GDS headers say that the warm-up was written on
2026-07-30 and the puzzle on 2026-08-05, so the authors used an open_pdks
installation from mid-2025.

### Checking the puzzle netlist by simulation

The warm-up has an answer key; the puzzle does not, except
`example_inputs.vcd`, which records the real chip's outputs for two inputs
([10-puzzle-interface.md](10-puzzle-interface.md)). `tools/simulate.py`
replays the recorded inputs into `netlists/puzzle.v` with Icarus Verilog
and the official sky130 cell models, and compares `O` and `success` with
the recording at every falling clock edge, when they are stable.

| Check | Result |
|---|---|
| `netlists/puzzle.v` vs the recording | all 626 output values in 313 clock cycles match, including both `TRY AGAIN` messages |
| The `and3_2` that drives `O[0]` changed to `or3_2` | caught: 302 mismatches |
| One `nand2_2` at (162.38, 10.88) um changed to `and2_2` | **not** caught |
| Nets that change value at least once during the recording | 597 of 716 (83%) |

The recording tests only the behaviour that its two inputs exercise. 119
nets never change: 12 are tie-cell constants, one is `success`, and 20 are
outputs of `dfrtp` flip-flops. So a fifth of the state is not exercised;
those flip-flops probably matter only for a correct input. A change in that
part, such as the `nand2_2` above, cannot show in this test. The cell check
and the warm-up proof of the extractor cover it instead.

The cell models are independent of the Liberty file that the extractor
uses: they come from the same open_pdks build as the library GDS
(`tools/fetch_pdk.sh`).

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
