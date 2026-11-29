# 08 Memory: flip-flops, SRAM, DRAM and caches

A chip stores bits in three main ways: **flip-flops**, **SRAM** and
**DRAM**. They are different circuits, with different speed, density and
design flows.

A **cache** is not a fourth circuit. It is a job: it keeps a copy of
recent data near the processor. Caches are almost always built from SRAM.

## 1. The basic memory: two inverters in a loop

```
   +--[INV]--+
   |         |     if the top node is 1, the bottom node is 0,
   +--[INV]--+     and that keeps the top node at 1
```

Each inverter drives the input of the other, so the loop has two stable
states. It keeps its state while the power is on. Flip-flops and SRAM
both use this loop. DRAM does not.

## 2. Flip-flops

A **flip-flop** stores 1 bit. Its output `Q` is a steady 0 or 1. On the
rising edge of the clock, it copies its input `D` to `Q`. At all other
times it ignores `D` and holds `Q`.

```
 clk   __|--|__|--|__|--|__|--|__
         ^     ^     ^     ^        rising edges: the only moments Q can change
 D     -----|_______|---|__________
 Q     --------|_____|-----|_______
```

It is built in two steps from the inverter loop:

1. **Latch:** add a switch that connects `D` to the loop while the clock
   is 1. The loop follows `D` while the switch is closed, and holds its
   value when the switch opens. A latch is **transparent** for the whole
   time that the clock is high.
2. **Flip-flop:** put two latches in series, open on opposite clock
   levels.

```
 D --> [latch 1: open when clk = 0] --> [latch 2: open when clk = 1] --> Q
        "master"                         "slave"
```

When the clock rises, the master closes and keeps the value of `D` at that
moment, and the slave passes it to `Q`. The two latches are never open
together, so `D` never goes straight through. `Q` changes only at the edge.

Sizes from the sky130 `hd` library (Liberty areas, transistor counts from
the cell SPICE netlists):

| Cell | Function | Transistors | Area |
|---|---|---:|---:|
| `nand2_1` | 2-input NAND, for comparison | 4 | 3.75 um^2 |
| `dlxtp_1` | latch | | 15.01 um^2 |
| `dfxtp_1` | flip-flop, no reset | | 20.02 um^2 |
| `dfrtp_1` | flip-flop with asynchronous reset | 28 | 25.02 um^2 |

**Where flip-flops are used:** pipeline registers, state machines,
counters, small register files. These are places where the logic reads or
writes many bits in the same cycle, because each flip-flop has its own
wires.

**How they get into a design:** synthesis makes them. `always @(posedge
clk)` in Verilog becomes flip-flop cells, which are placed in the rows with
the logic gates.

## 3. SRAM

An **SRAM** (static RAM) cell is the inverter loop with two access
transistors, and no clock logic: 6 transistors ("6T").

```
            word line (WL): selects one row
   ---------+--------------------------+---------
            |                          |
  BL ----[access]----+--[INV]--+----[access]---- BL_bar
                     |         |
                     +--[INV]--+
```

The cells sit in a grid. To read, the memory:

1. turns on one **word line**, which connects one row of cells to the
   column wires;
2. lets each cell pull one of its two **bit lines** down by a small amount;
3. detects that small difference with a **sense amplifier** at the bottom
   of each column.

Shared wires and sense amplifiers make SRAM dense, but you can access only
one row per port in each cycle.

**Density in sky130.** The OpenRAM single-port bit cell
(`sky130_fd_bd_sram__openram_sp_cell`) is 1.20 x 1.58 um = **1.90 um^2**.
That is about one tenth of a `dfxtp_1` flip-flop.

The array also needs **periphery**: address decoders, sense amplifiers,
write drivers and control logic. In a small memory, the periphery is most
of the area. For example, the OpenRAM macro
`sky130_sram_1kbyte_1rw1r_32x256_8` (1 KB, one read/write port and one
read port) is 479.78 x 397.5 um = 190,712 um^2. Its 8192 dual-port bit
cells (3.12 x 1.975 um each) are only about 26% of that. Larger memories
spread the periphery over more bits.

**How SRAM gets into a design:** synthesis does not build it from gates.

1. A **memory compiler** generates a memory block of the size you ask for.
   The fab or an IP vendor supplies the compiler. For sky130, the
   open-source compiler is [OpenRAM](https://github.com/VLSIDA/OpenRAM).
2. The compiler writes the same set of files as a standard cell library,
   for one large block: GDS (layout), LEF (outline and pins), Liberty
   (timing) and a Verilog model.
3. The Verilog **instantiates** the block by name. It is a **macro**.
4. Place & route places the macro first, as a fixed rectangle, and then
   places the standard cells around it.

The bit cell is drawn by hand, often with special design rules that the
fab permits only inside memory arrays.

## 4. DRAM

A **DRAM** (dynamic RAM) cell stores a bit as charge on a capacitor:
1 transistor and 1 capacitor ("1T1C").

```
 word line --+
             |
 bit line --[transistor]--| |-- ground     capacitor charged = 1, empty = 0
```

- **It is very dense:** one transistor per bit.
- **It leaks.** The charge goes away in milliseconds, so the memory must
  **refresh** every row regularly. A DDR4 device, for example, must refresh
  every cell within 64 ms (up to 85 C). The controller sends 8192
  refresh commands in that time, one every 7.8 us
  ([Micron 8Gb DDR4 datasheet](https://classes.engineering.wustl.edu/cse362/images/0/0c/8Gb_DDR4_SDRAM.pdf)).
- **A read destroys the charge,** so the chip writes the row back after
  each read.
- **It needs a special process.** Good capacitors need manufacturing steps
  that a logic process does not have.

So DRAM is almost always on **separate chips**: DDR modules, or HBM stacks
next to a GPU. The logic chip has a **memory controller** (normal logic)
and a **PHY** (a mostly analog IO block) that talk to them.

## 5. Comparison

| | Flip-flop | SRAM | DRAM |
|---|---|---|---|
| Storage | two latches (inverter loops) | one inverter loop | charge on a capacitor |
| Transistors per bit | 20-30 (28 in `dfrtp_1`) | 6 | 1 + a capacitor |
| Keeps data while powered | yes | yes | only with refresh |
| Access | every bit at the same time | one row per port per cycle | one row at a time, slower |
| Density | lowest | medium | highest |
| Process | standard logic | standard logic | special |
| Comes from | synthesis | a memory compiler (macro) | separate chips |

Other kinds, in short:

| Kind | What it is |
|---|---|
| Register file | a small, fast memory with many ports, made from flip-flops or from SRAM cells with extra ports |
| ROM | fixed data, set during manufacture by the presence or absence of a transistor or via in each bit |
| Flash | non-volatile: charge trapped in an insulated gate keeps the bit without power; needs a special process |

## 6. Caches and the memory hierarchy

```
 fastest, smallest                                             slowest, largest
 registers (flip-flops) --> L1 --> L2 --> L3 (SRAM) --> main memory (DRAM) --> storage (flash)
 |---------------------- inside the processor chip ----------------|   |---- separate chips ----|
```

A larger SRAM has longer word lines and bit lines, and long wires are
slow. So one memory cannot be both large and fast. Processors use a stack
of levels. Most accesses hit the small, fast L1. On average, the memory
looks almost as fast as L1 and almost as large as the last level.

### Lines, sets and ways

| Term | Meaning | Typical value |
|---|---|---|
| **Word** | the data that one load or store moves | 8 bytes |
| **Line** (block) | the unit that a cache stores and copies from the next level | 64 bytes |
| **Set** | one row of the cache; an address can go only into one set | |
| **Ways** | the number of slots in each set; a line can go into any of them | 8, 12, 16 |

The cache splits each address into three fields. For a 32 KB cache with
64-byte lines and 8 ways: 32768 / 64 = 512 lines, and 512 / 8 = 64 sets.

```
 address:  |        tag        |  index (6 bits)  |  offset (6 bits)  |
                   |                   |                   +-- the byte in the 64-byte line
                   |                   +-- the set (0..63)
                   +-- stored with the line, to say which address it is

            way 0   way 1   ...   way 7
 set 0    [ line ][ line ]  ...  [ line ]
  ...
 set 63   [ line ][ line ]  ...  [ line ]
```

A lookup reads all the ways of one set at the same time, and compares each
stored tag with the address tag:

```
 index --> read the 8 ways of the set
             |       |              |
           tag 0   tag 1   ...    tag 7
           [ = ]   [ = ]   ...    [ = ]   <-- 8 comparators
             |       |              |
             +-------+---- mux -----+--> the data of the way that matches (a hit)
                                         no match: a miss; get the line from the next level
```

| Ways | Name | Advantage | Disadvantage |
|---|---|---|---|
| 1 | direct-mapped | one comparator: small and fast | two lines with the same index push each other out, even when the rest of the cache is empty |
| 2-16 | set-associative | fewer of those conflicts | more comparators, a wider mux, more power per access |
| all | fully associative | no conflicts | one comparator per line; only for very small structures, for example a TLB |

### How L1, L2 and L3 differ

The levels trade speed for size, and that trade-off changes how each level
is built. AMD Zen 4 is an example
([Wikipedia](https://en.wikipedia.org/wiki/Zen_4) for the sizes,
[Chips and Cheese](https://chipsandcheese.com/p/amds-zen-4-part-2-memory-subsystem-and-conclusion)
for the latencies):

| | L1 | L2 | L3 |
|---|---|---|---|
| Size | 32 KB instructions + 32 KB data | 1 MB, 8 ways | 32 MB per 8-core die |
| Load latency | 4 cycles (data) | 14 cycles | the highest; it depends on which slice holds the line |
| Used by | one core | one core | all cores on the die |

Other differences:

- **L1 is part of the pipeline.** A load needs its data in a few cycles,
  so L1 is split into an instruction cache and a data cache, which work in
  the same cycle. The data cache has several ports, for more than one load
  per cycle.
- **L1 and address translation.** L1 selects the set with the address bits
  inside one 4 KB page (index + offset = 12 bits), because translation does
  not change them. So the lookup starts while the TLB translates the rest.
  This limits L1 to ways x 4 KB. For example, a 32 KB L1 needs
  at least 8 ways.
- **L3 is shared, so it connects the cores.** It helps keep the caches
  **coherent**: when one core writes an address, the other cores must not
  use an old copy. L3 is split into slices, so its latency depends on which
  slice holds the address.
- **Inclusion policy.** An inclusive L3 holds a copy of every line in L1
  and L2. An exclusive or non-inclusive L3 does not, so the total capacity
  is larger. Different processor generations use different policies.
- **Exceptions to the pattern:** AMD 3D V-Cache stacks an extra SRAM die
  on the processor to make L3 larger. IBM POWER processors have used eDRAM
  (DRAM made on the logic die) for L3.

A cache is a design built from the parts in this doc: SRAM macros for the
data and the tags, and flip-flops and gates for the logic that checks for
hits, chooses which line to replace, and talks to the next level.

## 7. For the puzzle

`puzzle.gds` has no memory macros. Its cells are the 69
`sky130_fd_sc_hd__*` standard cell types, 9 via cells, and `INTERNAL_3` and
`INTERNAL_7`, which are single rectangles. So all the state of the puzzle
is in its flip-flops:

| Cell | Reset behaviour |
|---|---|
| `dfrtp_2` | asynchronous reset to 0 |
| `dfstp_2` | asynchronous set to 1 |
| `dfxtp_2` | no reset |

When you recover the netlist, the flip-flops are the state of the circuit,
and the logic between them says how the state changes on each clock edge.
