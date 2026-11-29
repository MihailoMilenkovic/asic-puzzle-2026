# 11 The structure of the puzzle chip

What each part of `netlists/puzzle.v` does, and how we found it. The answer
in one line: **the chip checks a Star Battle puzzle**. The 121 input bits
are an 11 x 11 grid, and `success` is 1 only if the grid has 2 stars in each
row, each column and each of 11 regions, with no two stars touching.

[12-solving-the-puzzle.md](12-solving-the-puzzle.md) uses these rules to
solve it.

## The method

No single step gives the answer. Each step gives the next one a starting
point: watch the behaviour to form a guess, then read the exact logic to
confirm it.

| Step | Technique | Tool | What it gave |
|---|---|---|---|
| 1 | **Simulate** the example inputs; record all 92 flip-flops in every cycle | `simulate.py` | a raster of the state: some bits count, some shift, some "stick" |
| 2 | **Read groups of flip-flops as numbers**, in the bit order that counts | (by hand) | a bit counter and a character counter, each 0 to 10: 11 rows of 11 bits |
| 3 | **Cones**: walk back from each flip-flop's `D` input to the flip-flops that feed it | `analyze_netlist.py cones` | what depends on what; families of flip-flops |
| 4 | **Next-state equations** in algebraic normal form (XOR of ANDs), per phase | `analyze_netlist.py equations` | exact formulas: counters, shift register, a linear checksum |
| 5 | **Comparisons with constants**: nets that are 1 for exactly one combination of their inputs | `analyze_netlist.py constants` | the 7 constant comparisons that decide `success` |
| 6 | **Probes**: inputs with one or two 1 bits, in simulation | `probe_rules.py` | the columns, the 11 regions, the touch rule |

### Cones

A flip-flop takes a new value at each clock edge: the value of its `D`
input, which a **cone** of gates computes from other flip-flops and the
input pins. `analyze_netlist.py cones` lists each cone's size and sources.

### Equations from truth tables

A cone with up to 16 sources is evaluated for every combination of its
sources at once (a Python int is a vector of bits, one per combination), and
the result is written in **algebraic normal form**: an XOR of AND terms, for
example `n1 ^ I&n0`. Degree 1 (no AND terms) means a linear function, as in a
CRC. The puzzle has two phases, while the bits arrive (`enable = 1`,
`done = 0`) and after the last bit; the tool prints them separately, which
removes `enable` and `done` from the formulas. `--bit N` also fixes the bit
counter.

### Constants without memory

The chip has no RAM or ROM. A constant is built into the logic: "`x == 22`"
is an AND of the bits of `x`, with the 0 bits inverted. In a truth table it
is a net that is 1 for exactly one combination of its inputs, and that
combination is the constant. `analyze_netlist.py constants` lists such nets.

### Probes

Some rules are easier to observe than to read: a counter that counts the
stars of a region does not say which cells the region has. `probe_rules.py`
sends inputs with a single 1 bit at each of the 121 cells, and records which
counter flip-flop changes: cells that change the same counter are counted
together. It writes the result to `tools/puzzle_rules.json`.

## The blocks

![Every cell of the netlist at its position on the die, coloured by block](images/puzzle-chip-map.png)

`tools/puzzle_blocks.json` lists the flip-flops of each block, in bit order,
with the evidence. `analyze_netlist.py map` draws this map: a gate gets the
block whose cones contain it, or "shared" if several blocks use it.

| Block | Flip-flops | What it does |
|---|---:|---|
| bit counter `b` | 4 | the column of the current bit, 0 to 10 |
| character counter `c` | 4 | the row of the current bit, 0 to 10 |
| done flag | 1 | set after the 121st bit |
| previous-row shift register | 12 | keeps the last 12 input bits |
| touch flag | 1 | set if two stars are neighbours |
| star counter `n` | 8 | the number of 1 bits in the whole input |
| row check | 3 | counts the stars of the current row; flags a row without exactly 2 |
| region counters | 22 | 11 two-bit counters, one per region |
| column counters | 22 | 11 two-bit counters, one per column |
| checksum LFSR `s` | 8 | an 8-bit hash of all 121 bits |
| output generator | 4 | writes the message on `O` after the input |
| final check | 3 | sets `success` once, one cycle after `done` |

```
 I --+--> previous-row shift register --> touch flag ----------------------+
     +--> star counter, row check ---------------------------------------+ |
     +--> region counters (which counter: from b and c) -----------------+-+--> final check --> success
     +--> column counters (which counter: b) ----------------------------+
     +--> checksum LFSR ----------------------------> output generator -----------> O[7:0]
 b, c: where the current bit is in the grid
```

## The evidence, block by block

**Counters.** `--bit` and the raster both show the bit counter counting
0 to 10 and the character counter stepping when it wraps. In the equations,
`b1&b3&!b0&!b2` (binary 1010) is `b == 10`.

**Shift register.** In the input phase, `next(u905) = I`,
`next(u901) = u905`, and so on: each takes the previous bit.

**Star counter.** `next(n0) = n0 ^ I`, `next(n1) = n1 ^ I&n0`,
`next(n2) = n2 ^ I&n0&n1`, ...: bit k toggles when `I` and all lower bits are
1, which is a binary counter of 1 bits.

**Row check.** With `--bit 3` (inside a row), `row_count0` and
`row_count1` count the 1 bits of the row, 0, 1, 2, then 3 and stay. With
`--bit 10` (the last bit) they reset to 0, and `row_error` is set unless the
row has exactly 2 ones. It never clears.

**Checksum LFSR.** In the input phase all 8 equations have degree 1:
`next(s0) = I ^ s3 ^ s4 ^ s5 ^ s7` and `next(s(k+1)) = s(k)`. Four of its
flip-flops reset to 1, so it starts at `0xA5`. After `done` it keeps
stepping for the output generator. It is not compared with anything.

**Final check.** `constants u1593` finds 7 comparisons with constants in the
cone of `success`, together 53 bits. Cut at those comparisons, the equation
is:

```
 when done & !u1592 (one cycle):  next(success) = all 7 comparisons & !touch
 otherwise:                       success keeps its value
```

Read as numbers, the comparisons require: star counter = 22, `row_error` =
0, and every region and column counter = 2 (in each two-bit counter, the high
bit 1 and the low bit 0).

**Columns, regions, touching.** `probe_rules.py`: each single 1 bit changes
exactly one column counter and one region counter. The 11 column counters
cover exactly the 11 columns. The 11 region counters cover 11 connected,
irregular areas of 4 to 28 cells. Of the 24 cells within 2 of a star, exactly
the 8 neighbours set the touch flag.

## The rules

| Rule | Checked by |
|---|---|
| 2 stars in each row | row check (`row_error` must stay 0) |
| 2 stars in each column | column counters |
| 2 stars in each region | region counters |
| no two stars touch, also diagonally | touch flag |
| (22 stars in total) | star counter; follows from the row rule |

The regions, as read by the probe (`tools/puzzle_rules.json`):

```
 A A A A A B B C D D E
 A A F A A B C C D D E
 A A F B B B B C C D E
 A A F B G G G E C C E
 F A F B G E E E E E E
 F F F B G G G E H H H
 B B B B B B G E H I I
 B J J J G G G E H I I
 B J J K E E E E H I I
 B B J K K E E E H H H
 B J J K E E E E E E E
```

These are the rules of **Star Battle**, the logic puzzle. It fits the clues
([puzzle-clues.md](puzzle-clues.md)): "The night sky awaits" and *ad astra*.

## Run it

```bash
python tools/analyze_netlist.py cones
python tools/analyze_netlist.py equations u1163 u320 --bit 3
python tools/analyze_netlist.py constants u1593
python tools/analyze_netlist.py map tools/build/chip_map.png
python tools/probe_rules.py            # rewrites tools/puzzle_rules.json
```

## Not done

The plan's step 3e, Verilog for each block proven equivalent to its gates,
is not done. The rules are checked instead by the probes and by the two
independent solutions in [12-solving-the-puzzle.md](12-solving-the-puzzle.md),
which agree.
