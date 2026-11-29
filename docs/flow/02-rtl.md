# 02 RTL: `00_source.v`

The warm-up starts as **RTL** (register-transfer level) Verilog. RTL says
what values the registers hold and how they change on each clock edge. It
says nothing about gates, transistors or geometry.

## The design

```
 A --> [ shift register sr_a ] --a_reg[7:0]--+
                                             +--> [ adder8 ] --sum[8:0]--> [ == 496 ] --> S
 B --> [ shift register sr_b ] --b_reg[7:0]--+
         (clk, rst_n, en)
```

Each clock cycle with `en = 1` shifts one bit of `A` into `a_reg` and one bit
of `B` into `b_reg`. `S` is 1 when `a_reg + b_reg == 496`.

## The two kinds of logic

**Sequential logic** (state that changes on a clock edge):

```verilog
always @(posedge clk or negedge rst_n) begin
    if (!rst_n)
        parallel_out <= 8'b0;                               // asynchronous reset
    else if (en)
        parallel_out <= {parallel_out[6:0], serial_in};     // shift left by one
end
```

- `posedge clk`: the register updates on a rising clock edge.
- `or negedge rst_n`: the reset acts immediately, without waiting for the
  clock. This is an **asynchronous** reset, active low (`_n`).
- `<=` is a non-blocking assignment: every register takes its new value at
  the same moment, from the old values.
- When `en = 0`, the register keeps its value.

**Combinational logic** (output depends only on the current inputs):

```verilog
assign sum = a + b;               // 8-bit + 8-bit -> 9-bit sum
assign eq  = (val == 9'd496);     // compare with the constant 496
```

## Synthesisable Verilog

Verilog can also describe things that are not hardware, for example
`#10` delays, `$display`, or file reading in a test bench. **Synthesisable**
Verilog is the subset that maps to gates and flip-flops:

| Construct | Becomes |
|---|---|
| `always @(posedge clk)` with `<=` | flip-flops |
| `assign`, or `always @(*)` | combinational gates |
| `+`, `==`, `?:`, `&`, `|` | adders, comparators, muxes, gates |
| `#10`, `$display`, `initial` (on an ASIC) | nothing: ignored, or an error |

The warm-up uses a reset, not an `initial` value. On an ASIC, flip-flops
power up in a random state, so a reset is the only way to set them.

Next: [03 Synthesis](03-synthesis.md) turns this into sky130 cells.
