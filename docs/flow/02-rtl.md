# 02 RTL: `00_source.v`

The warm-up starts as **RTL** (register-transfer level) Verilog. RTL says
what values the registers hold and how they change on each clock edge. It
says nothing about gates, transistors or geometry.

This doc reads the full file, one module at a time. Then it follows the
design through ten clock cycles.

## Verilog describes hardware, not steps

A program in Python or C runs one line after the other. Verilog is
different: each part of the file describes a **piece of hardware**, and all
the pieces exist at the same time and work in parallel.

```
 Python                               Verilog
 ------                               -------
 x = a + b    # runs, then ends       assign x = a + b;   // an adder circuit;
 y = x * 2    # runs after line 1     assign y = x * 2;   // both exist at once
                                                          // and always work
```

- The order of the `assign` lines does not matter. Each one is a circuit
  with wires to its inputs and outputs.
- A **wire** always carries the value that its source puts on it.
- A **register** (flip-flop) holds a value. It takes a new value only on a
  clock edge.

So "running" a Verilog design means: the clock ticks, every register takes
its new value at the same moment, and the logic between the registers then
computes new values for the next tick.

## The design

The file has four modules. `adder_demo` is the top module, and it uses the
other three:

```
                  adder_demo
 +-------------------------------------------------------------------+
 |                                                                   |
 |  A --> [ shift_register sr_a ] --a_reg[7:0]--+                    |
 |                                              +--> [ adder8 add0 ] |
 |  B --> [ shift_register sr_b ] --b_reg[7:0]--+          |         |
 |          ^ clk, rst_n, en                           sum[8:0]      |
 |                                                         v         |
 |                                          [ comparator496 cmp0 ] --+--> S
 +-------------------------------------------------------------------+
```

In words:

1. Each clock cycle with `en = 1`, the design shifts one bit of `A` into
   `a_reg` and one bit of `B` into `b_reg`.
2. An adder computes `a_reg + b_reg` all the time.
3. `S` is 1 when that sum is exactly 496.

## Module 1: `shift_register`

```verilog
module shift_register (
    input  wire       clk,
    input  wire        rst_n,
    input  wire        en,
    input  wire        serial_in,
    output reg  [7:0]  parallel_out
);
```

A `module` is a hardware block with named **ports**. Each port has a
direction (`input` or `output`) and a type:

- `wire` is a connection. Something else drives its value.
- `reg` is a signal that an `always` block assigns. In this module it
  becomes flip-flops. (`reg` does not always mean a flip-flop. It means
  "assigned in an `always` block".)
- `[7:0]` makes an 8-bit **vector**. Bit 7 is the most significant bit
  (MSB) and bit 0 is the least significant bit (LSB). A port without a
  range is 1 bit.

So the block has four 1-bit inputs and one 8-bit output.

```verilog
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            parallel_out <= 8'b0;
        else if (en)
            parallel_out <= {parallel_out[6:0], serial_in};
    end
endmodule
```

This `always` block describes 8 flip-flops and the logic in front of them.

| Code | Meaning |
|---|---|
| `@(posedge clk ...)` | the block acts on a rising clock edge (0 to 1) |
| `... or negedge rst_n` | it also acts when `rst_n` falls (1 to 0), without a clock edge |
| `if (!rst_n)` | `!` is NOT. When `rst_n` is 0, reset. The `_n` suffix means "active when low" |
| `8'b0` | a literal: 8 bits wide, binary, value 0 |
| `<=` | a **non-blocking** assignment: all registers update together, from the old values |
| `else if (en)` | shift only when `en` is 1 |
| no final `else` | when `en` is 0, the register keeps its value |

The shift uses **concatenation**. `{x, y}` puts the bits of `x` and `y`
side by side into one vector, with `x` on the left (the high bits):

```
 parallel_out[6:0] = the low 7 bits of the old value
 {parallel_out[6:0], serial_in} = those 7 bits, then the new bit at the right

   old:  b7 b6 b5 b4 b3 b2 b1 b0
                \  \  \  \  \  \  \
   new:  b6 b5 b4 b3 b2 b1 b0 serial_in      (b7 falls off the left end)
```

Each clock edge shifts the register one place to the left. After 8 edges,
the register holds the last 8 bits, and the **first** bit sent is in bit 7.
So you send a number **MSB first**.

Because the reset is in the sensitivity list (`negedge rst_n`), it is an
**asynchronous** reset. The flip-flops clear as soon as `rst_n` goes to 0.
This is why synthesis picks the sky130 `dfrtp` cell: a D flip-flop with an
asynchronous reset ([03](03-synthesis.md)).

## Module 2: `adder8`

```verilog
module adder8 (
    input  wire [7:0] a,
    input  wire [7:0] b,
    output wire [8:0] sum
);
    assign sum = a + b;
endmodule
```

- `assign` describes **combinational** logic. The output depends only on
  the current inputs. There is no clock and no memory.
- `sum` is 9 bits wide. The largest sum of two 8-bit numbers is
  255 + 255 = 510, and 510 needs 9 bits. If `sum` had only 8 bits, the
  carry out of bit 7 would be lost.
- `+` does not say how to add. Synthesis chooses the gates.

## Module 3: `comparator496`

```verilog
module comparator496 (
    input  wire [8:0] val,
    output wire       eq
);
    assign eq = (val == 9'd496);
endmodule
```

- `9'd496` is a literal: 9 bits wide, written in decimal (`d`), value 496.
- `==` gives 1 bit: 1 if the two values are equal, 0 if not.
- 496 in binary is `1_1111_0000`. So `eq` is 1 only when bits 8 to 4 of
  `val` are 1 and bits 3 to 0 are 0. Synthesis turns this into AND- and
  NOR-type gates, not a general comparator.

## Module 4: `adder_demo`, the top module

```verilog
module adder_demo (
    input  wire clk,
    input  wire rst_n,
    input  wire A,
    input  wire B,
    output wire S,
    input  wire en
);
    wire [7:0] a_reg, b_reg;
    wire [8:0] sum;
```

The ports of the top module become the chip's pins: `clk`, `rst_n`, `A`,
`B`, `en` and `S`. The `wire` lines declare internal connections between the
blocks.

```verilog
    shift_register sr_a (
        .clk(clk), .rst_n(rst_n), .en(en),
        .serial_in(A), .parallel_out(a_reg)
    );

    shift_register sr_b (
        .clk(clk), .rst_n(rst_n), .en(en),
        .serial_in(B), .parallel_out(b_reg)
    );
```

These lines are **instances**. Each one puts a copy of a module into the
design:

- `shift_register` is the module, and `sr_a` is the name of this copy.
- `.serial_in(A)` connects the port `serial_in` of the copy to the signal
  `A` of the top module. This is a **named port connection**.
- `sr_a` and `sr_b` are two separate copies, so the design has
  2 x 8 = **16 flip-flops**. Both copies share `clk`, `rst_n` and `en`.

```verilog
    adder8 add0 (
        .a(a_reg), .b(b_reg), .sum(sum)
    );

    comparator496 cmp0 (
        .val(sum), .eq(S)
    );
endmodule
```

The adder reads both registers, and the comparator drives the output pin
`S` directly.

The instance names stay in the later files. In `01_netlist.v` and the DEF,
the cells have names such as `sr_a/_16_` and `add0/_32_`: the instance name,
then a number that synthesis gave the cell.

## Ten clock cycles

This example sends 250 on `A` and 246 on `B`, MSB first. 250 + 246 = 496,
so `S` must become 1 after the eighth bit.

| Number | Binary (MSB first) |
|---|---|
| 250 | `1111 1010` |
| 246 | `1111 0110` |

Each row shows the inputs just before a rising clock edge, and the values
just after it. A simulation of `00_source.v` gave these values.

| Edge | `A` | `B` | `en` | `a_reg` (binary) | `b_reg` (binary) | `a_reg` | `b_reg` | `sum` | `S` |
|---:|:-:|:-:|:-:|---|---|---:|---:|---:|:-:|
| reset | | | | `00000000` | `00000000` | 0 | 0 | 0 | 0 |
| 1 | 1 | 1 | 1 | `00000001` | `00000001` | 1 | 1 | 2 | 0 |
| 2 | 1 | 1 | 1 | `00000011` | `00000011` | 3 | 3 | 6 | 0 |
| 3 | 1 | 1 | 1 | `00000111` | `00000111` | 7 | 7 | 14 | 0 |
| 4 | 1 | 1 | 1 | `00001111` | `00001111` | 15 | 15 | 30 | 0 |
| 5 | 1 | 0 | 1 | `00011111` | `00011110` | 31 | 30 | 61 | 0 |
| 6 | 0 | 1 | 1 | `00111110` | `00111101` | 62 | 61 | 123 | 0 |
| 7 | 1 | 1 | 1 | `01111101` | `01111011` | 125 | 123 | 248 | 0 |
| 8 | 0 | 0 | 1 | `11111010` | `11110110` | 250 | 246 | **496** | **1** |
| 9 | 1 | 0 | **0** | `11111010` | `11110110` | 250 | 246 | 496 | 1 |
| 10 | 0 | 1 | 1 | `11110100` | `11101101` | 244 | 237 | 481 | 0 |

What the table shows:

- **Edges 1 to 8:** each edge moves every bit one place to the left and puts
  the new bit at the right.
- **Edge 8:** both registers are full, the sum is 496, and `S` goes to 1.
  `S` changes a short time after the clock edge, without waiting for the
  next edge, because the adder and the comparator are combinational. The
  delay is the time that the signals need to go through the gates.
- **Edge 9:** `en` is 0, so the registers keep their values. The inputs `A`
  and `B` have no effect.
- **Edge 10:** one more shift. Bit 7 of each register falls off, the sum
  changes to 481, and `S` goes back to 0.
- After edge 10, setting `rst_n` to 0 clears both registers immediately,
  without a clock edge. Then `S` is 0.

There is one more thing to see. During the shifts, intermediate sums appear
on `sum`, for example 248 after edge 7. If an intermediate sum were 496, `S`
would be 1 for that cycle too. The design does not say when a "real" answer
is ready. The user of the chip must count 8 shifts.

## The hardware that this file describes

| Verilog | Hardware |
|---|---|
| 2 instances of `shift_register` | 16 flip-flops with asynchronous reset, and enable logic |
| `a + b` | an 8-bit adder with a 9-bit result |
| `val == 9'd496` | a 9-input AND-type gate tree, with some inputs inverted |
| the module ports | 6 pins |

[03 Synthesis](03-synthesis.md) shows how Yosys turns each row of this
table into sky130 cells.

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

## Syntax used in this file

| Syntax | Meaning |
|---|---|
| `module name ( ports ); ... endmodule` | a hardware block |
| `input wire`, `output reg` | port direction and type |
| `[7:0]` | an 8-bit vector, bit 7 on the left |
| `8'b0`, `9'd496` | literals: width, `'`, base (`b` binary, `d` decimal, `h` hex), value |
| `x[6:0]` | a part of a vector: bits 6 down to 0 |
| `{x, y}` | concatenation: `x` in the high bits, `y` in the low bits |
| `assign y = ...;` | combinational logic, always active |
| `always @(posedge clk ...)` | logic that acts on a clock edge |
| `<=` | non-blocking assignment, for registers |
| `!x`, `==` | logical NOT, equality |
| `mod inst ( .port(signal), ... );` | an instance of `mod` named `inst` |

Next: [03 Synthesis](03-synthesis.md) turns this into sky130 cells.
