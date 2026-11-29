# 06 Library design and minimality

Two questions:

- How do library designers choose the set of cells?
- Can we prove that a circuit uses the minimum number of gates?

Short answers: the cell set is chosen by **measurement**, not by proof.
Some properties are provable, but a general proof of "minimal" is possible
only for small functions.

## How a cell set is chosen

It is a cost/benefit decision, made with benchmarks.

**Benefit of a new cell:** run logic synthesis on many benchmark designs,
with and without the cell, and measure area, delay and power. A cell such as
`a21oi` stays in the library because synthesis uses it often, and it saves
transistors and delay compared with separate gates.

**Cost of a new cell:**

- Someone draws its layout by hand. It must pass the design rules (DRC) and
  match its schematic (LVS).
- It must be **characterized**: delay and power are simulated for many input
  slopes, output loads, temperatures and supply voltages. This produces the
  Liberty timing files.
- Each drive strength (`_1`, `_2`, `_4`, ...) repeats this work.
- More cells make the synthesis tool's search larger.

**Physical limits:** many transistors in series make a stage slow, so
libraries usually stop at 3-4 inputs per stage. A wider function becomes
several stages.

The result is usually a few hundred cells: a few dozen logic functions, each
in several drive strengths. After that point, each extra cell improves real
designs by less and less.

## What is provable

### One static CMOS stage can only make a negative unate function

This follows from the full-swing rule in [03](03-cmos-logic.md): NMOS on
the 0 side, PMOS on the 1 side.

1. The NMOS network connects Y to 0, and an NMOS turns on with a 1. So when
   an input changes from 0 to 1, the NMOS network can only conduct **more**.
2. The PMOS network is its mirror, so it can only conduct **less**.
3. So when an input changes from 0 to 1, Y can only go from 1 to 0, never
   from 0 to 1.

A function with this property for every input is **monotone decreasing** in
each input, or **negative unate**. AND increases when an input goes from 0 to
1, so **no single full-swing static CMOS stage can make AND**. It needs at
least two stages.

NOT, NAND, NOR, AOI and OAI are negative unate. XOR is not unate in either
direction, so it also needs more than one stage, or an inverted copy of an
input.

### The transistor count of one stage

If a negative unate function can be written with each input used **once**
(for example `NOT((A AND B) OR C)`), a series-parallel stage builds it with
exactly 2 transistors per input. That is the minimum for one stage, because
each input must control at least one NMOS and one PMOS.

### The minimum number of gates: only for small functions

Finding the smallest circuit for a function is the **minimum circuit size
problem**. No efficient algorithm is known for it, and complexity theory
treats it as a hard problem.

For small functions, computers can find the exact minimum:

- Knuth computed provably optimal circuits for all Boolean functions of 4
  inputs in *The Art of Computer Programming*, Vol. 4A, section 7.1.2.
- **Exact synthesis** tools ask a SAT solver "is there a circuit with k
  gates?" and increase k until the answer is yes. [ABC][abc] and
  [mockturtle][mockturtle] implement this. It works up to about 5-8 inputs.

Real designs have thousands of inputs and state bits, so synthesis tools use
heuristics, and no one can prove that the result is minimal.

### "Minimal" depends on the cost

| Cost | Minimise |
|---|---|
| Area | number of transistors |
| Delay | number of stages on the longest path |
| Power | number of signal changes |

These costs conflict. A bigger, faster circuit is better on the critical
path, and a smaller, slower one is fine elsewhere. That is one reason that a
library has each function in several sizes.

## Summary

| Question | Answer |
|---|---|
| Is the cell set chosen by proof? | No. By benchmark measurements and engineering cost. |
| Can one static CMOS stage make AND? | No. One stage can only make negative unate functions. |
| Is a one-stage cell minimal in transistors? | Yes, for functions that use each input once: 2 per input. |
| Can we prove the minimum gate count? | Only for small functions, by exact search. |

## What this means for the puzzle

Synthesis maps the logic to the library with heuristics, so the netlist is
not the smallest possible circuit. Expect cells that the tool chose for area
or timing, not for clarity: for example `a31o` cells, inverted inputs, and
buffers on long wires.

[abc]: https://github.com/berkeley-abc/abc
[mockturtle]: https://github.com/lsils/mockturtle
