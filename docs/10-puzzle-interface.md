# 10 The puzzle's interface and the example recording

What the chip's pins do, as far as `example_inputs.vcd` shows. The README
says that the inputs in that file are "not the correct inputs to make
`success` go high".

## The pins

From the port labels in `puzzle.gds` and the extracted netlist
(`netlists/puzzle.v`):

| Pin | Direction | Width | Role |
|---|---|---:|---|
| `clk` | input | 1 | clock; the flip-flops act on its rising edge |
| `rst_n` | input | 1 | reset, active low (`_n`) |
| `enable` | input | 1 | 1 while input bits are sent |
| `I` | input | 1 | the input data, one bit per clock |
| `O[7:0]` | output | 8 | the output data, one byte per clock |
| `success` | output | 1 | 1 when the input was correct |
| `VPWR`, `VGND` | supply | | 1.8 V and ground |

## The example recording

`example_inputs.vcd` is a VCD file (value change dump): a text list of the
times at which each pin changes. Its header has a hint from the authors:
*"Leave no stone unturned! But for this file, consider looking at it in a
waveform viewer instead."*

The clock period is 10 ns. The file has two attempts with the same
structure:

```
 time (ns)  0   30  40                          1250 1255    1345   1560 1600                   2810 2815    2905  3120
 rst_n      ____|""""""""""""""""""""""""""""""""""""""""""""""""""|__|""""""""""""""""""""""""""""""""""""""""""""""""""
 enable     ________|""" 121 clock cycles """|_________________________|""" 121 clock cycles """|____________
 I                  <---- 121 input bits ---->                         <---- 121 input bits ---->
 O                                             T R Y _ A G A I N                                  T R Y _ A G A I N
 success    0 all the time
```

1. **Reset.** `rst_n` is 0 for 30 ns.
2. **Input.** `enable` is 1 for 121 clock cycles. In each cycle the test
   bench puts one bit on `I`; the chip reads it at the rising clock edge.
3. **Output.** When `enable` goes back to 0, the chip writes a message on
   `O`, one byte per clock, and then 0.
4. The second attempt repeats this with other bits.

So the puzzle wants a 121-bit input. Both example inputs get the message
`TRY AGAIN`, and `success` stays 0.

## Reading the output

`O[7:0]` is 8 pins. At each moment, each pin is 0 or 1, so together they
are an 8-bit number (a byte, 0 to 255), with `O[7]` as the highest bit. The
VCD file records the byte each time it changes:

```
#1255000            time in ps: 1255 ns
b1010100 %          "%" is O (defined in the header); its value is binary 1010100
1!                  "!" is clk: it rises at the same time
```

VCD leaves out leading zeros, so `b1010100` is `01010100` = 84. In ASCII,
the standard table of character codes, 84 is `T`:

| Time (ns) | `O[7:0]` | Decimal | ASCII |
|---:|---|---:|:-:|
| 1255 | `01010100` | 84 | `T` |
| 1265 | `01010010` | 82 | `R` |
| 1275 | `01011001` | 89 | `Y` |
| 1285 | `00100000` | 32 | space |
| 1295 | `01000001` | 65 | `A` |
| 1305 | `01000111` | 71 | `G` |
| 1315 | `01000001` | 65 | `A` |
| 1325 | `01001001` | 73 | `I` |
| 1335 | `01001110` | 78 | `N` |
| 1345 | `00000000` | 0 | end |

The chip only drives 8 pins. Something outside, here the test bench,
samples them at each clock edge, and reading the bytes as ASCII is our
interpretation. The block that makes the bytes is the "output generator"
in `layout.png`. With the correct input, it should write another message:
the answer.

## Simulating the netlist with the recording

`tools/simulate.py` replays the recorded inputs into a netlist and checks
that its outputs match the recording
([07-netlist-recovery.md](07-netlist-recovery.md) has the results for
`netlists/puzzle.v`).
