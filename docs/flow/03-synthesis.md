# 03 Synthesis

Synthesis turns RTL into a **netlist of library cells**. Here the tool is
Yosys, with ABC for the logic mapping, and the library is sky130 `hd`.

## The tools and the library

- **Yosys** reads the Verilog, finds the operations and the flip-flops, and
  runs the steps below.
- **ABC** is a separate open-source logic synthesis program from the
  Berkeley Logic Synthesis and Verification group. Yosys includes a copy
  (`yosys-abc`) and calls it for one job: to change the generic logic
  gates into real library cells. ABC handles only the combinational logic.
  Yosys maps the flip-flops itself.
- **`sky130_fd_sc_hd`** is the library: the `sky130` process, `fd` supplied
  by the foundry, `sc` standard cells, `hd` high density (small cells). The
  sky130 PDK has other libraries for the same process, for example `hs`
  (high speed) and `lp` (low power). `hd` is the usual default in OpenLane,
  and `puzzle.gds` uses it too. Synthesis knows the library only from its
  Liberty file ([01](01-pdk-inputs.md)).

The warm-up files do not include the raw output of synthesis (see
[04](04-netlists.md)), so we run it ourselves:

```bash
tools/synth_warmup.sh                                # writes tools/build/warmup_synth.v
tools/equiv_warmup.sh tools/build/warmup_synth.v     # proves it equals 00_source.v
```

The Yosys commands in `tools/synth_warmup.sh`:

```
read_verilog warmup/00_source.v
synth -top adder_demo -flatten                    # stages 1-2 below
dfflibmap -liberty <lib> -dont_use *lpflow*       # stage 3
abc -liberty <lib> -dont_use *lpflow*             # stage 4
opt_clean -purge
stat -liberty <lib>
write_verilog -noattr tools/build/warmup_synth.v
```

## The stages, with real cell counts

```
 stage 1: RTL blocks     stage 2: generic gates   stage 3: map flip-flops   stage 4: map logic
 1 $add                  13 $_AND_ 11 $_NAND_      16 dfrtp_1                 16 dfrtp_1
 1 $eq                    4 $_XOR_  4 $_XNOR_      17 $_MUX_                  16 mux2_1
 2 $adffe (8 bits each)  16 $_DFFE_PN0P_           + the same generic gates   + 18 logic cells
                          ...                                                 = 50 cells
```

### Stage 1: RTL blocks

Yosys parses the Verilog and makes one abstract block per operation:

| Yosys cell | From | Meaning |
|---|---|---|
| `$add` | `a + b` | an adder of any width |
| `$eq` | `val == 9'd496` | an equality comparator |
| `$adffe` (x2) | the two `always` blocks | 8-bit flip-flops with **a**synchronous reset and **e**nable |

### Stage 2: generic gates

`synth` breaks each block into generic one-bit gates (`$_AND_`, `$_XOR_`,
...), optimises them, and makes one-bit flip-flops. `$_DFFE_PN0P_` means a
flip-flop with enable: **P**ositive clock edge, **N**egative (active-low)
reset to **0**, **P**ositive enable. There are 16 of them, 8 per shift
register. Nothing here depends on sky130 yet.

### Stage 3: map the flip-flops (`dfflibmap`)

`dfflibmap` looks for a Liberty cell that matches each flip-flop type. The
closest match for `$_DFFE_PN0P_` is `dfrtp`: **D f**lip-flop, **r**eset,
**t**rue output, **p**ositive edge. sky130 `hd` has no flip-flop with both an
asynchronous reset and an enable. So Yosys builds the enable as a
multiplexer in front of `D`:

```
            +-----+
 new bit ---|1    |
            | MUX |--- D [dfrtp] Q ---+--> register bit
 Q ---------|0    |                   |
            +--S--+                   |
               en      ^--------------+   (en = 0: keep Q)
```

That is why the generic `$_MUX_` count goes from 1 to 17, and why the
warm-up netlist has 16 `mux2` cells.

### Stage 4: map the logic (`abc`)

ABC works in three steps:

1. **Convert.** It rewrites the logic as an **AIG** (And-Inverter Graph):
   only 2-input AND gates and inverters. Any logic function can be made
   this way, so every design has the same simple form.
2. **Optimise.** It replaces parts of the graph with smaller equivalent
   parts, and it makes long chains of gates shorter.
3. **Map.** It reads each cell's `function`, area and delay from the
   Liberty file. Then it covers the graph with cells: it finds pieces of
   the graph that compute the same function as a cell, and it picks the
   set of cells with the lowest total cost. Our run uses area as the cost.

```
 carry = ab + ac + bc, as an AIG          covered by one Liberty cell

 a --+--[AND]--+                          a --+
 b --+          +--[OR]--+                     |
 a --+--[AND]--+          +--[OR]--> carry b --+--[maj3]--> carry
 c --+                    |                    |
 b --+--[AND]-------------+               c --+
 c --+
 (in a real AIG, each OR is an AND with inverted inputs and output)
```

The Verilog never names a cell. ABC finds them in the Liberty file. Some
results:

```verilog
sky130_fd_sc_hd__dfrtp_1 _67_ (.CLK(clk), .D(_11_), .Q(a_reg[0]), .RESET_B(rst_n));
sky130_fd_sc_hd__mux2_1  _33_ (.A0(\add0.b [6]), .A1(\add0.b [5]), .S(en), .X(_15_));
sky130_fd_sc_hd__maj3_1  _47_ (.A(a_reg[2]), .B(\add0.b [2]), .C(_19_), .X(_21_));
```

`maj3` is the **majority** function: its output is 1 when at least two
inputs are 1. That is exactly the carry of a full adder, so ABC used it in
the adder.

The final cells:

| Count | Cell | | Count | Cell |
|---:|---|---|---:|---|
| 16 | `dfrtp_1` | | 2 | `nand4_1` |
| 16 | `mux2_1` | | 1 each | `a2111oi_0`, `a21oi_1`, `a31o_1`, `and2_0`, `and3_1`, `maj3_1`, `nor2_1`, `nor3_1`, `o21ai_0`, `or2_0`, `xor2_1` |
| 3 | `xnor2_1` | | | |
| 2 | `nand2_1` | | | |

Total area: 700.672 um^2, of which 57% is flip-flops.

## Why our result differs from the warm-up

The warm-up's `01_netlist.v` has 73 logic cells (plus 3 clock buffers),
all of drive strength `_2`. Ours has 50 cells, mostly of strength `_0` and
`_1`. Both are proven equivalent to `00_source.v`. The difference comes from
the settings:

- **Cost:** our ABC run minimises area. A real flow gives ABC a clock period
  and optimises for delay, which uses more and bigger cells.
- **Allowed cells:** real flows pass a "don't use" list. Without
  `-dont_use *lpflow*`, ABC chose `lpflow_inputiso1p_1`, a power-gating
  isolation cell, only because its function fit. The warm-up flow probably
  also restricted the drive strengths, since all its cells are `_2`. This is
  inferred from the netlist, not checked.
- **Place & route changes the netlist:** it adds tap, decap and clock buffer
  cells, and can resize cells (see [04](04-netlists.md)).

The general point: the same RTL gives many correct netlists. That is why
flows check each step with an **equivalence check**, not by comparing
netlists line by line.

## The equivalence check

`tools/equiv_warmup.sh` proves with Yosys that a netlist computes the same
function as `00_source.v`, for every input sequence:

1. Read the source as the **gold** design, and the netlist (with the
   Liberty cell functions) as the **gate** design.
2. Flatten both, and split multi-bit nets into bits, so that register names
   match (`a_reg` in the source, `\a_reg[0]` in `01`).
3. `equiv_make` pairs signals with the same name. `equiv_simple` and
   `equiv_induct` prove each pair equal, using induction over clock cycles.

| Netlist | Result |
|---|---|
| `tools/build/warmup_synth.v` | 17 of 17 points proven |
| `warmup/01_netlist.v` | 26 of 26 points proven |
| `01` with one `nand2` changed to `and2` | fails: 26 points unproven |

The last row shows that the check is real: it fails on a broken netlist.

Limits: the check models the asynchronous reset as a synchronous one
(`async2sync`), and it ignores tap and decap cells, which have no logic.

Next: [04 Netlists](04-netlists.md).
