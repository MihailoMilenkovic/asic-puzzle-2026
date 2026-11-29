# 07 Tool landscape

The warm-up uses open-source tools. Industry uses commercial tools for the
same steps. The tools differ, but they share file formats, so one flow can
mix tools from different vendors.

## Shared formats

| Format | Origin | Describes |
|---|---|---|
| Verilog, SystemVerilog, VHDL | IEEE standards | RTL and netlists |
| Liberty (`.lib`) | Synopsys | cell function, timing and power ([01](01-pdk-inputs.md)) |
| LEF / DEF | Cadence | cell outlines and layers / the placed and routed design ([05](05-place-and-route.md)) |
| SDC | Synopsys | timing constraints: clock period, input and output delays |
| SPEF | IEEE | the resistance and capacitance of routed wires, for timing |
| GDSII, OASIS | Calma / SEMI | the final layout ([../01-gds-format.md](../01-gds-format.md)) |

## Tools for each step

| Step | Commercial | Open source |
|---|---|---|
| Synthesis | Synopsys Design Compiler, Fusion Compiler; Cadence Genus | Yosys + ABC |
| Place & route | Cadence Innovus; Synopsys IC Compiler II, Fusion Compiler | OpenROAD |
| Static timing analysis | Synopsys PrimeTime; Cadence Tempus | OpenSTA |
| Parasitic extraction | Synopsys StarRC; Cadence Quantus | OpenRCX, Magic |
| DRC / LVS signoff | Siemens Calibre; Synopsys IC Validator; Cadence Pegasus | Magic, KLayout, Netgen |
| Equivalence checking | Synopsys Formality; Cadence Conformal | Yosys (`equiv_*`), eqy |
| Simulation | Synopsys VCS; Cadence Xcelium; Siemens Questa | Icarus Verilog, Verilator |

**Who supplies what:**

- **The fab** (for example TSMC, Samsung, Intel Foundry, GlobalFoundries,
  SkyWater) supplies the PDK: layers, design rules, SPICE models, and the
  DRC/LVS rule decks for the signoff tools. For advanced nodes, fabs
  usually certify specific tool versions.
- **Standard cell libraries** come from the fab or from IP vendors, for
  example Arm.
- **The design company** licenses the EDA tools and runs the flow. Fabs do
  not usually run synthesis.

## Synopsys, Cadence, Vivado, Quartus and Yosys

| Tool | Made by | Targets | Scope |
|---|---|---|---|
| Synopsys | EDA company | ASICs; FPGAs with Synplify | A full suite, from synthesis to signoff and simulation |
| Cadence | EDA company | ASICs; analog and custom layout (Virtuoso); PCB | A full suite, from synthesis to signoff and simulation |
| Vivado | AMD (formerly Xilinx) | AMD FPGAs only | One program for the full FPGA flow: synthesis, P&R, timing, bitstream, simulator, IP |
| Quartus | Altera | Altera FPGAs only | The same idea as Vivado, for Altera FPGAs |
| Yosys | YosysHQ, open source | ASICs (Liberty) and many FPGAs | Synthesis only, as a scriptable framework |

- Synopsys and Cadence sell to people who **make chips**, for any fab.
- Vivado and Quartus come from **FPGA vendors**, so that you can use their
  chips. Only the vendor knows the internal structure and bitstream format
  of its devices.
- Yosys does one step for many targets. Other open tools do the rest
  (OpenROAD and nextpnr for place & route, Icarus and Verilator for
  simulation, SymbiYosys for formal checks).

## Is the Verilog the same for every tool?

Mostly. All of them read the same standard languages. The differences are
in four places:

**1. Language support.** The commercial tools support almost all
synthesisable SystemVerilog. Yosys supports Verilog-2005 well, but only part
of SystemVerilog. For the rest, people convert the code first (`sv2v`) or
use a frontend plugin (for example `yosys-slang`).

**2. Inference.** A tool must recognise a pattern before it can use special
hardware for it. Each tool documents its own templates:

```verilog
// Vivado infers block RAM from this; an ASIC flow builds it from flip-flops,
// unless you instantiate an SRAM macro instead.
reg [7:0] mem [0:1023];
always @(posedge clk) begin
    if (we) mem[addr] <= din;
    dout <= mem[addr];
end
```

**3. Attributes and primitives.** These work only with one tool or target:

```verilog
(* ram_style = "block" *) reg [7:0] mem [0:1023];   // Vivado attribute
BUFG clk_buf (.I(clk_in), .O(clk));                 // Xilinx primitive
sky130_fd_sc_hd__nand2_2 u1 (.A(a), .B(b), .Y(y));  // sky130 cell
```

**4. Constraints.** Clock periods, IO timing and pin locations are not in
the Verilog. They are in a separate file:

| Tools | Format |
|---|---|
| Synopsys, Cadence, OpenROAD | SDC (Tcl), for example `create_clock -period 10 [get_ports clk]` |
| Vivado | XDC: SDC plus Xilinx commands, for example pin locations |
| Quartus | SDC for timing, `.qsf` for pins and settings |
| Yosys | no timing constraints; timing analysis is done later, in OpenSTA |

The tools also differ in **quality of results**. The commercial ASIC
synthesisers are timing-driven: they use the Liberty delays and the clock
constraint, restructure logic on critical paths, size gates, and use
placement information. On large designs, their results usually beat
Yosys + ABC on timing and area.

So teams keep the core RTL portable, and put the target-specific parts
(clocks, RAMs, IO, constraints) in small wrapper files. One design can then
go to an FPGA prototype and to an ASIC.

## What the warm-up flow leaves out

The warm-up flow is a complete digital flow at its simplest. A production
chip adds these steps:

| Step | What it adds |
|---|---|
| Functional verification | simulation and formal proofs that the RTL is correct; often the largest part of a project |
| Design for test (DFT) | scan chains through the flip-flops, so that the fab can test each chip |
| Equivalence checking | proof after each tool step that the netlist still matches the RTL |
| Timing closure | iteration until every path meets the clock period in every corner |
| Power integrity | checks for supply voltage drop (IR drop) and wire wear (electromigration) |
| Antenna fixes | diode cells on long wires, which collect charge during manufacture; `puzzle.gds` has `sky130_fd_sc_hd__diode_2` cells |
| Metal fill | dummy metal for an even density during polishing |

It also changes with the node and the type of block:

- **Advanced nodes** (FinFET, 7 nm and below): multi-patterning (a layer is
  split over several masks), many more design rules, and more corners.
- **Analog, RF, IO pads, PLLs:** drawn mostly by hand (full custom), without
  synthesis.
- **SRAM:** made by a memory compiler from a fixed bit cell.
- **At the fab, after tapeout:** mask data preparation, including optical
  proximity correction (OPC), which reshapes polygons so that they print
  correctly.
