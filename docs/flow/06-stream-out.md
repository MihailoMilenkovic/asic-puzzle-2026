# 06 Stream out: `04_final.gds`

The last step converts the DEF into GDS. In the open-source flow, Magic or
KLayout does this ("streaming out"). The tool merges the DEF with the full
layout of each cell from the cell GDS:

| In the DEF | In the GDS |
|---|---|
| a component (`add0/_32_ sky130_fd_sc_hd__nand2_2 PLACED ...`) | an `SREF` to the cell `sky130_fd_sc_hd__nand2_2`, with the same position and orientation |
| a routed segment (`met1 ( 32430 58650 ) ( 33350 * )`) | a `PATH` or `BOUNDARY` on layer 68/20 |
| a via | an `SREF` to a via cell, for example `VIA_M1M2_PR` |
| a pin | a pin shape and a `TEXT` label, for example `A` on met3 |
| the cell LEF boxes | replaced by the real transistors and wiring of each cell |

[../01-gds-format.md](../01-gds-format.md) and
[../05-sky130-pdk.md](../05-sky130-pdk.md) explain the GDS records and
layers.

## What is lost

The DEF says which pins each net connects:

```
- a_reg\[0\] ( sr_a/_16_ Q ) ( sr_a/_09_ A1 ) ( sr_a/_08_ A0 ) ...
```

The GDS has only the shapes. It has no nets, no net names and no instance
names: an `SREF` has no name field. The cells and their positions survive,
and the connectivity survives only as overlapping metal.

```
 forward:  source --synthesis--> netlist --P&R--> DEF --stream out--> GDS
 puzzle:                         netlist <-------- rebuild connectivity -- GDS
```

So the puzzle runs the last steps backwards.
[../07-netlist-recovery.md](../07-netlist-recovery.md) explains how. The
warm-up gives the answer key for that step: a netlist rebuilt from
`04_final.gds` must have the same connections as the `NETS` of the DEF,
and the same cells as `01_netlist.v`. `tools/equiv_warmup.sh` then proves it
against `00_source.v`.
