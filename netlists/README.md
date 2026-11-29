# Extracted netlists

Gate-level Verilog netlists that `tools/extract_netlist.py` extracts from
the GDS files. Do not edit them: `tools/README.md` has the commands that
regenerate them.

| File | From | Checked |
|---|---|---|
| `warmup.v` | `warmup/04_final.gds` | all 18 cell types identical to the library GDS; proven equivalent to `warmup/00_source.v`; all 84 nets identical to the DEF |
| `puzzle.v` | `puzzle.gds` | all 69 cell types identical to the library GDS; each net has one driver or is an input port; a simulation with the inputs of `example_inputs.vcd` matches all its recorded outputs |

Net names come from the port labels, or from the pin that drives the net
(`u118_X` is the `X` output of instance `u118`). Each instance has a
comment with its position in um, which maps it to the regions of
`layout.png`. The GDS has no other names.
