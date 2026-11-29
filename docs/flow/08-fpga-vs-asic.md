# 08 FPGA vs ASIC

Both start from the same Verilog. They differ at **synthesis**, when the
tool asks which building blocks it has:

- **ASIC:** the blocks are standard cells, and you **make new silicon** with
  exactly the cells and wires that the design needs.
- **FPGA:** the silicon **already exists**. It is a fixed grid of
  programmable blocks and programmable wires. You set **configuration bits**
  that say what each block does and which wires connect.

## Where the flows split

```
                         same RTL (Verilog)
                                |
              +-----------------+------------------+
              | ASIC                               | FPGA
              v                                    v
  synthesis to standard cells          synthesis to FPGA primitives
  (Liberty: nand2, dfrtp, a31o, ...)   (LUTs, flip-flops, carry chains,
              |                         DSP blocks, block RAM)
              v                                    v
  place & route: CREATE cell positions  place & route: CHOOSE existing
  and DRAW new metal wires              blocks and existing switches
              |                                    |
              v                                    v
  GDS -> masks -> fab (months)          bitstream -> load into chip (seconds)
              |                                    |
  a new chip, fixed forever             the same chip, reprogrammable
```

## Inside an FPGA

The main block is the **LUT** (lookup table). A k-input LUT is a memory
with 2^k bits. The inputs are its address:

```
 4-input LUT = 16 configuration bits

  inputs A B C D --> address (0..15) --> read 1 of 16 stored bits --> output
                                            ^
                      the bitstream writes these 16 bits: the truth table
```

Because it stores a complete truth table, one LUT can make **any** function
of its k inputs. Modern FPGAs use LUTs with 4 to 6 inputs.

A **logic block** groups a few LUTs with flip-flops and fast carry logic for
adders. Thousands of logic blocks sit in a grid, with routing between them:

```
  [LB]--sw--[LB]--sw--[LB]      LB = logic block (LUTs + flip-flops + carry)
   |         |         |        sw = switch box: transistor switches, each
  sw        sw        sw             set on or off by a configuration bit
   |         |         |
  [LB]--sw--[LB]--sw--[BRAM]    plus hard blocks: block RAM, DSP multipliers,
                                    clock managers, high-speed IO
```

In most FPGAs, the configuration bits are SRAM cells spread over the chip.
The **bitstream** is the file that sets all of them. The FPGA loads it at
power-up, usually from a flash memory.

An FPGA is itself an ASIC. The vendor designs it once with the ASIC flow,
and every customer configures it.

## The warm-up design, mapped both ways

| RTL | ASIC (sky130, `01_netlist.v`) | FPGA (typical) |
|---|---|---|
| `a + b` | `nand2`, `xor2`, `a31o`, ... cells | LUTs + the dedicated carry chain |
| `val == 496` | a tree of AND- and NOR-type cells | a few 6-input LUTs |
| flip-flops with `en` | `dfrtp` + `mux2` ([03](03-synthesis.md)) | the logic block flip-flops, which have a built-in clock enable, so no mux |
| `clk` to 16 flip-flops | a tree of `clkbuf_16` cells, built by CTS | a global clock network that is already in the chip |
| wires | new metal shapes on met1-met5 | closed switches in the existing routing |

## Trade-offs

| | ASIC | FPGA |
|---|---|---|
| Time to a working design | months: fab, packaging, test | minutes to hours: compile and load |
| Cost to start | high: masks and tools | low: a board and vendor tools |
| Cost per unit at high volume | low | high |
| Speed, area, power | best | worse: logic goes through generic LUTs and switches |
| Change after manufacture | no: a new tapeout | yes, any time |
| Analog and custom circuits | yes | only what the chip already has |

Kuon and Rose measured the gap between a 90 nm FPGA and 90 nm standard-cell
ASICs ([FPGA 2006][kuon06]). For circuits with only logic and flip-flops,
the FPGA needed on average **40x the area**. Hard multipliers and block RAM
reduced that to as little as 21x. The critical-path delay ratio was
**roughly 3 to 4**, and the dynamic power ratio was **about 12x**. The
journal version of the paper (IEEE TCAD, 2007) revised the area figures to
35x and 18x. The numbers are from 90 nm, but the size of the gap is still a
useful guide.

So designs are often **prototyped and verified on FPGAs**, and move to an
ASIC when volume, speed or power justify the cost.

## Tools

| | ASIC | FPGA |
|---|---|---|
| Commercial | Synopsys, Cadence, Siemens ([07](07-tool-landscape.md)) | AMD Vivado, Altera Quartus, Lattice Radiant and Diamond, Microchip Libero |
| Open source | Yosys -> OpenROAD -> Magic / KLayout | Yosys -> nextpnr -> device bitstream tools (Project IceStorm for Lattice iCE40, Project Trellis for Lattice ECP5, and others) |

Yosys does both. For an ASIC, its last mapping step targets a Liberty file
(`abc -liberty`). For an FPGA, a device command targets that device's LUTs
and primitives (`synth_ice40`, `synth_ecp5`, `synth_xilinx`, ...).

## Verilog differences

The same Verilog mostly works for both. A few things differ:

- **Initial values** (`reg x = 1;`) work on an FPGA, because the bitstream
  sets the initial value of each flip-flop. They do not work on an ASIC,
  where flip-flops power up in a random state. The warm-up uses `rst_n` for
  this reason.
- **Memories:** on an FPGA, an array becomes block RAM. On an ASIC, it
  needs an SRAM macro from a memory compiler, or many flip-flops.
- **Vendor primitives** (PLLs, DSP blocks, IO buffers) are instantiated by
  name, so that code is specific to one vendor.
- **Clock gating and latches** are normal in ASIC design. FPGA tools
  discourage them.

For the puzzle: the rebuilt netlist will instantiate `sky130_fd_sc_hd__*`
cells by name. It simulates with the sky130 cell models, and it would not
synthesise for an FPGA without changes.

[kuon06]: https://www.cl.cam.ac.uk/research/srg/han/ACS-P35/readinglist/kuonfpga06.pdf
