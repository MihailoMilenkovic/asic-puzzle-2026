# 04 Netlists: `01_netlist.v` and `02_netlist_with_power_rails.v`

## `01` is the netlist after place & route

The repository `README.md` calls `01` the synthesised netlist, but its
content shows that it was written **after** place & route:

| Evidence | Added by |
|---|---|
| 93 `tapvpwrvgnd_1` cells named `TAP_TAPCELL_ROW_*` | floorplan (tap insertion) |
| 58 `decap_3` cells named `PHY_EDGE_ROW_*` | floorplan (row end caps) |
| 3 `clkbuf_16` cells and nets `clknet_0_clk`, `clknet_1_0__leaf_clk`, ... | clock tree synthesis |
| The same 230 instances as `COMPONENTS 230` in the DEF | |
| The same connection list for each of the 84 nets as in the DEF | |

So `01` is what the P&R tool wrote at the end, without power pins. It is
still a valid logic netlist: `tools/equiv_warmup.sh` proves it equivalent to
`00_source.v`.

## Reading a netlist line

```verilog
sky130_fd_sc_hd__dfrtp_2 \sr_a/_16_  (.CLK(clknet_1_1__leaf_clk),
    .D(\sr_a/_00_ ),
    .RESET_B(rst_n),
    .Q(\a_reg[0] ));
```

| Part | Meaning |
|---|---|
| `sky130_fd_sc_hd__dfrtp_2` | the cell type, from the library |
| `\sr_a/_16_` | the instance name. `\` starts an escaped identifier, which may contain `/`. `sr_a/` shows that it came from the `sr_a` module of the source. |
| `.CLK(clknet_1_1__leaf_clk)` | pin `CLK` connects to the net `clknet_1_1__leaf_clk`, a leaf of the clock tree |
| `.Q(\a_reg[0] )` | the output drives bit 0 of `a_reg` |

## `02` adds the power pins

`02` has the same 230 instances, the same types and the same signal
connections as `01`. It only adds power connections:

```verilog
sky130_fd_sc_hd__dfrtp_2 \sr_a/_16_  (.CLK(clknet_1_1__leaf_clk),
    .D(\sr_a/_00_ ),
    .RESET_B(rst_n),
    .VGND(VGND),
    .VNB(VGND),
    .VPB(VPWR),
    .VPWR(VPWR),
    .Q(\a_reg[0] ));
```

| Pin | Connects to | Meaning |
|---|---|---|
| `VPWR` | 1.8 V | the source side of the PMOS transistors |
| `VGND` | 0 V | the source side of the NMOS transistors |
| `VPB` | 1.8 V | the n-well under the PMOS transistors (their "body") |
| `VNB` | 0 V | the p-substrate under the NMOS transistors |

137 cells get all four pins. The 93 tap cells get only `VPWR` and `VGND`.

A logic simulation does not need power pins, because power is always on.
A layout-versus-schematic check (LVS) needs them, because the layout really
has these connections, and LVS compares every connection.

Next: [05 Place and route](05-place-and-route.md).
