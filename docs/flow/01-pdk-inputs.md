# 01 PDK inputs

Verilog does not know about any PDK. Each tool in the flow gets files from
the PDK, and those files tie the design to sky130. With another library and
other LEF files, the same Verilog becomes a different chip.

## The files and who reads them

| File | Describes | Read by |
|---|---|---|
| **Liberty** (`.lib`) | each cell's pins, Boolean function, area, delay, power | synthesis, timing analysis |
| **Tech LEF** | metal layers, wire widths, routing track pitches, via rules | place & route |
| **Cell LEF** | each cell's size, pin shapes and blocked areas, without the transistors | place & route |
| **Cell GDS** | each cell's full layout | stream out |
| **Verilog models** | each cell's behaviour | simulation |
| **SPICE models** | transistor behaviour | characterization, analog simulation |

The two LEF files split the information: the tech LEF describes the process
(layers and rules), and the cell LEF describes each cell as a box with pins.
Place & route does not need the transistors. It only needs to know where a
cell's pins are and where it must not route.

## Liberty

Liberty is a text format created by Synopsys. Almost every synthesis and
timing tool reads it. This is the real `nand2_2` entry from the sky130 `hd`
typical-corner file (shortened):

```
library ("sky130_fd_sc_hd__tt_025C_1v80") {
    time_unit : "1ns";
    voltage_unit : "1V";
    capacitive_load_unit(1.0000000000, "pf");
    operating_conditions ("tt_025C_1v80") {
        voltage : 1.8000000000;
        temperature : 25.000000000;
    }
    ...
    cell ("sky130_fd_sc_hd__nand2_2") {
        area : 6.2560000000;                      /* um^2 */
        cell_footprint : "sky130_fd_sc_hd__nand2";
        cell_leakage_power : 0.0024596230;
        pin ("A") {
            direction : "input";
            capacitance : 0.0044310000;           /* pF */
        }
        pin ("B") { ... }
        pin ("Y") {
            direction : "output";
            function : "(!A) | (!B)";             /* used by synthesis */
            timing () {
                related_pin : "A";
                timing_sense : "negative_unate";  /* see docs/06 */
                cell_rise ("del_1_7_7") {
                    index_1("0.0100000000, 0.0230506000, ..., 1.5000000000");   /* input slope, ns */
                    index_2("0.0005000000, 0.0014486300, ..., 0.2957250000");   /* output load, pF */
                    values("0.0234042000, 0.0272961000, ..., 1.0430288000", \  /* delay, ns */
                           ...);
                }
                ...
```

- `function` is what synthesis uses to choose cells.
- `timing_sense : "negative_unate"` is the property from
  [../06-library-design-and-minimality.md](../06-library-design-and-minimality.md):
  a rising input can only make the output fall.
- Each delay table is 7 x 7: delay as a function of input slope and output
  load. Timing tools interpolate in it.
- `cell_footprint` groups the drive strengths of one function (`nand2_1`,
  `nand2_2`, `nand2_4`), so that a tool can swap one for another.

This file has 428 cells.

### How Liberty files are made

Nobody writes the numbers by hand. A **characterization** tool runs many
SPICE simulations of each cell's transistor netlist, one for each
combination of input slope and output load, and records the delay, output
slope, power and input capacitance. The commercial tools are Cadence
Liberate and Synopsys SiliconSmart.

### Corners

Cell speed depends on process variation, supply voltage and temperature
(PVT). So a library has one Liberty file per **corner**. The file names say
which corner each one is:

| Name | Process | Temperature | Voltage |
|---|---|---|---|
| `tt_025C_1v80` | typical | 25 C | 1.80 V |
| `ss_100C_1v60` | slow | 100 C | 1.60 V |
| `ff_n40C_1v76` | fast | -40 C | 1.76 V |

A design must meet its timing in every corner that it supports. The sky130
`hd` library has 16 corners.

## Where to get the files

- The sky130 `hd` library repository
  ([skywater-pdk-libs-sky130_fd_sc_hd](https://github.com/google/skywater-pdk-libs-sky130_fd_sc_hd))
  holds the cell GDS, LEF and Verilog models. Its timing data is in JSON
  source files (`timing/*.lib.json`), not in finished `.lib` files.
- Finished `.lib` files come from builds of the PDK:
  [open_pdks](https://github.com/RTimothyEdwards/open_pdks),
  [volare](https://github.com/efabless/volare), or the sky130 platform of
  [OpenROAD-flow-scripts](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts).
  `tools/fetch_pdk.sh` downloads the typical-corner file from a pinned
  commit of OpenROAD-flow-scripts, and the cell GDS file from the open_pdks
  build that made the puzzle
  ([../07-netlist-recovery.md](../07-netlist-recovery.md)).
