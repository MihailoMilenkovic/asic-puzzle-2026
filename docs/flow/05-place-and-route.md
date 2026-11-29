# 05 Place and route: `03_post_place_and_route.def`

Place & route (P&R) decides **where every cell goes and where every wire
runs**. In the open-source flow, the tool is OpenROAD. It reads the netlist,
the tech LEF and the cell LEF, and writes a **DEF** file.

DEF (Design Exchange Format, from Cadence) is text. All coordinates are in
units of 1/1000 um:

```
UNITS DISTANCE MICRONS 1000 ;
DIEAREA ( 0 0 ) ( 100000 100000 ) ;           <- 100 um x 100 um
```

The warm-up DEF has these sections, in this order:

| Section | Count | Content |
|---|---:|---|
| `ROW` | 29 | rows of cell sites |
| `TRACKS` | 12 | routing grids, one X and one Y per layer |
| `VIAS` | 4 | via stacks used by the power grid |
| `NONDEFAULTRULES` | 1 | wider wires for the clock |
| `COMPONENTS` | 230 | placed cells |
| `PINS` | 8 | chip pins |
| `SPECIALNETS` | 2 | power: VPWR, VGND |
| `NETS` | 84 | signal nets, with their connections and routes |

The steps below follow the order in which P&R runs.

## 1. Floorplan: rows and tracks

```
ROW ROW_0 unithd 10120 10880 N  DO 173 BY 1 STEP 460 0 ;
ROW ROW_1 unithd 10120 13600 FS DO 173 BY 1 STEP 460 0 ;
```

- A row has 173 **sites** of type `unithd`, each 0.46 um wide. A cell is a
  whole number of sites wide.
- Rows are 2.72 um apart (13600 - 10880 = 2720), which is the `hd` cell
  height.
- Every second row is **flipped** (`FS`). So two rows share each power rail,
  as [../04-standard-cells.md](../04-standard-cells.md) shows.

```
TRACKS X 170 DO 294 STEP 340 LAYER met1 ;
TRACKS X 230 DO 217 STEP 460 LAYER met2 ;
TRACKS X 340 DO 147 STEP 680 LAYER met3 ;
```

Tracks are the grid lines that the router puts wires on. Higher metal layers
have wider pitches: 0.34 um on met1, 0.46 um on met2, 0.68 um on met3. The
tech LEF defines these pitches.

## 2. Pins and tap cells

```
- A + NET A + DIRECTION INPUT + USE SIGNAL
    + LAYER met3 ( -300 -300 ) ( 300 300 )
    + PLACED ( 300 41140 ) N ;
```

Each signal pin is a 0.6 um square on met3 at the edge of the die. `A`,
`B`, `clk`, `en` and `rst_n` are on the left edge (x = 0.3 um), and `S` is on
the right edge.

Tap cells (`TAP_TAPCELL_ROW_*`) are placed at regular intervals in each row.
They connect the n-well and the substrate to power, so that the wells keep
a fixed voltage.

## 3. Power grid

```
- VGND ( PIN VGND ) ( * VNB ) ( * VGND ) + USE GROUND
  + ROUTED met1 480 + SHAPE FOLLOWPIN ( 10120 87040 ) ( 89700 87040 )
  NEW met1 480 + SHAPE FOLLOWPIN ( 10120 81600 ) ( 89700 81600 )
  ...
```

| Shape | Layer | Width | Count (both nets) | Role |
|---|---|---|---:|---|
| `FOLLOWPIN` | met1 | 0.48 um | 30 | the rails along the rows; each cell's power pins touch them |
| `STRIPE` | met4 | 2 um | 5 | vertical straps |
| `STRIPE` | met5 | 2 um | 5 | horizontal straps |
| `STRIPE` | met1-met4 | 0 | many | the via stacks between rails and straps |

`( * VNB ) ( * VGND )` means "the `VNB` and `VGND` pins of every component".
The straps carry current from the power pins to the rails with low
resistance.

## 4. Placement

```
- add0/_32_ sky130_fd_sc_hd__nand2_2 + PLACED ( 80960 27200 ) N ;
- sr_a/_16_ sky130_fd_sc_hd__dfrtp_2 + PLACED ( 29900 70720 ) N ;
```

Each cell gets a position (its lower-left corner) and an orientation. The
placer keeps connected cells close together, so that the wires are short.
`N` is normal, and `FS` is flipped, to match a flipped row.

## 5. Clock tree

`clk` drives 16 flip-flops, and they must all see the clock edge at nearly
the same time. A long single wire would reach the near flip-flops first. So
clock tree synthesis (CTS) builds a balanced tree of buffers:

```
clk --> clkbuf_0_clk --+--> clkbuf_1_0__f_clk --> clknet_1_0__leaf_clk --> 8 flip-flops
                       +--> clkbuf_1_1__f_clk --> clknet_1_1__leaf_clk --> 8 flip-flops
```

```
- clkbuf_0_clk sky130_fd_sc_hd__clkbuf_16 + SOURCE TIMING + PLACED ( 31740 48960 ) N ;
```

`+ SOURCE TIMING` marks a cell that the tool added for timing. It was not in
the synthesised netlist. The clock nets use `CTS_NDR_0`, a non-default rule
with wider spacing (for example 0.28 um on met1, twice the normal), to
reduce noise from neighbouring wires.

## 6. Routing

```
- a_reg\[0\] ( sr_a/_16_ Q ) ( sr_a/_09_ A1 ) ( sr_a/_08_ A0 ) ( add0/_70_ B ) ( add0/_36_ A2 ) ( add0/_32_ B ) + USE SIGNAL
  + ROUTED met1 ( 32430 58650 ) ( 33350 * )
    NEW met2 ( 33350 45390 ) ( * 58650 )
    NEW met2 ( 81650 28390 ) ( 82110 * )
    ...
```

- The first line is the **connectivity**: the flip-flop output `Q` drives
  five inputs. This is the netlist information.
- The `ROUTED` and `NEW` lines are the **geometry**: wire centre lines on
  each layer. `*` repeats the previous coordinate, so `( 32430 58650 )
  ( 33350 * )` is a horizontal wire, and `( 33350 45390 ) ( * 58650 )` is a
  vertical one.
- Each layer has a preferred direction, and the layers alternate. In this
  DEF, met1 has 259 horizontal and 75 vertical segments, met2 has 212
  vertical and 18 horizontal, and met3 has 36 horizontal and 5 vertical.

Route segments by layer, over all signal nets:

| li1 | met1 | met2 | met3 | met4 |
|---:|---:|---:|---:|---:|
| 268 | 650 | 275 | 49 | 3 |

## 7. Fill

Many flows end by filling the empty sites with filler or decap cells. This
DEF has none: its only physical cells are the 93 tap cells and the 58
row-end decaps (`PHY_EDGE_ROW_*`) from the floorplan. The DEF marks these
151 cells `+ SOURCE DIST`, which means a physical cell that connects only to
power.

Next: [06 Stream out](06-stream-out.md).
