# The ASIC flow, step by step (warm-up)

These notes follow the warm-up design through each step of the flow that
made it, from Verilog to GDS. Each doc explains one step and quotes the
warm-up file that the step produced.

```
 PDK files ---------------------------------------------------------------+
   Liberty .lib    tech LEF + cell LEF               cell GDS             |
       |                  |                              |                |
       v                  v                              v                v
 00_source.v --Yosys--> netlist --OpenROAD--> 03_*.def --Magic/KLayout--> 04_final.gds
  (RTL)       synthesis          place & route  |         stream out
                                                +--> 01_netlist.v
                                                +--> 02_netlist_with_power_rails.v
```

| Doc | Step | Warm-up file | Tool | PDK files used |
|---|---|---|---|---|
| [01 PDK inputs](01-pdk-inputs.md) | the inputs of every step | sky130 files | | all |
| [02 RTL](02-rtl.md) | the design | `00_source.v` | | none |
| [03 Synthesis](03-synthesis.md) | RTL to cells | (we run it) | Yosys + ABC | Liberty |
| [04 Netlists](04-netlists.md) | the netlists after P&R | `01`, `02` | OpenROAD | |
| [05 Place and route](05-place-and-route.md) | cells to positions and wires | `03_post_place_and_route.def` | OpenROAD | tech LEF, cell LEF |
| [06 Stream out](06-stream-out.md) | DEF to GDS | `04_final.gds` | Magic or KLayout | cell GDS |

Context, outside the warm-up flow:

| Doc | Question it answers |
|---|---|
| [07 Tool landscape](07-tool-landscape.md) | Which formats do tools share, and how do Synopsys, Cadence, Vivado, Quartus and Yosys differ? |
| [08 FPGA vs ASIC](08-fpga-vs-asic.md) | Where does the FPGA flow split from the ASIC flow? |

## What is checked, and what is inferred

Checked by running tools on the warm-up files:

- Our own synthesis of `00_source.v` is **proven equivalent** to the source
  (`tools/equiv_warmup.sh`).
- `01_netlist.v` is **proven equivalent** to `00_source.v`.
- `01` and `02` have the same 230 instances and the same signal connections.
  `02` only adds power pins.
- The connection list of each of the 84 nets in the DEF is the same as in
  `01`.

Inferred, not checked:

- The flow was **OpenLane** (Yosys, then OpenROAD, then Magic or KLayout).
  The files do not name their tools. The inference comes from the instance
  and net names (`TAP_TAPCELL_ROW_*`, `PHY_EDGE_ROW_*`, `clknet_*`), which
  are typical of OpenROAD.

## Run it yourself

`tools/README.md` explains how to run synthesis and the equivalence check.
