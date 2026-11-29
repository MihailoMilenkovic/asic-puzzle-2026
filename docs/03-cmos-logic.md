# 03 CMOS logic

This doc builds logic gates from the transistor switches of
[02](02-silicon-and-transistors.md). It explains why every gate needs both
NMOS and PMOS, and how NOT, NAND and NOR work.

## One rule for reading any gate

A transistor network does not output a value. It only **connects the output Y
to a rail, or not**. Y gets the voltage of the rail that it connects to.

So for each network, ask two questions:

1. **When** does it conduct?
2. **What** does it connect Y to?

## Why one NMOS is not enough

One NMOS between Y and VGND, with its gate on input A:

- **A = 1:** the NMOS is on, so Y connects to VGND. Y = 0.
- **A = 0:** the NMOS is off, so Y connects to **nothing**.

A wire that connects to nothing is **floating**. Its voltage is undefined,
and noise or leakage moves it. The next gate cannot read it. So something
must pull Y up to 1 when A = 0:

```
   VPWR
     |
    [ ? ]   <- connect Y to VPWR when A = 0, disconnect it when A = 1
     |
     +------ Y
     |
   NMOS     <- connects Y to VGND when A = 1
     |
   VGND
```

### Three options for the top part

| Top part | Y when A = 0 | Y when A = 1 | Steady current |
|---|---|---|---|
| nothing | floating | 0 | none |
| resistor | 1 | almost 0 | **always, while Y = 0** |
| NMOS | weak 1, and its gate needs NOT A | 0 | none |
| **PMOS** | **full 1** | **full 0** | **none** |

- **Resistor:** this works, and early chips used it. But while Y = 0, current
  flows all the time from VPWR through the resistor and the NMOS to VGND.
  That wastes power and makes heat.
- **NMOS on top:** its gate needs NOT A, which is what we are trying to
  build. It also passes a **weak 1**. An NMOS stays on only while its gate is
  about one threshold voltage (roughly 0.4-0.5 V) above its source. Here the
  source is Y, so Y stops at about 1.3 V.
- **PMOS on top:** it turns on when A = 0, so the **same wire A** drives both
  transistors. Its source is at VPWR, so it pulls Y up to the full 1.8 V.

### NMOS and PMOS compared

| | NMOS | PMOS |
|---|---|---|
| Islands | n+ in p-type silicon | p+ in an n-well |
| On when the gate is | 1 | 0 |
| Its source connects to | VGND | VPWR |
| Passes a full | **0** | **1** |
| Passes a weak | 1 | 0 |

## The CMOS pattern

Every static CMOS gate has two halves:

```
   VPWR
     |
  [PMOS network]   pulls Y up to 1    (PMOS passes a full 1)
     |
     +----- Y
     |
  [NMOS network]   pulls Y down to 0  (NMOS passes a full 0)
     |
   VGND
```

- For each input combination, **exactly one** network conducts. So Y never
  floats, and no steady current flows from VPWR to VGND.
- The two networks are **mirror images**: where one has transistors in
  series, the other has them in parallel.

## Series and parallel

```
 SERIES: both must be on                PARALLEL: either one is enough

   top                                     top
    |                                    +--+--+
  [S1]                                   |     |
    |                                  [S1]  [S2]
  [S2]                                   |     |
    |                                    +--+--+
  bottom                                  bottom

 connected only if S1 AND S2 are on     connected if S1 OR S2 is on
```

## NOT (inverter)

One transistor in each half:

```
        VPWR
          |
       PMOS(A)      conducts when A = 0  ->  connects Y to 1
          |
          +------ Y
          |
       NMOS(A)      conducts when A = 1  ->  connects Y to 0
          |
        VGND
```

| A | PMOS (to 1) | NMOS (to 0) | Y |
|---|---|---|---|
| 0 | on | off | 1 |
| 1 | off | on | 0 |

Two transistors.

## NAND2: Y = NOT (A AND B)

NMOS in series, PMOS in parallel:

```
          VPWR
        +--+--+
        |     |
     PMOS(A) PMOS(B)     parallel: if A=0 OR B=0 -> Y connects to 1
        |     |
        +--+--+
           +-------- Y
           |
        NMOS(A)          series: only if A=1 AND B=1 -> Y connects to 0
           |
        NMOS(B)
           |
          VGND
```

| A | B | Y | Handled by |
|---|---|---|---|
| 0 | 0 | 1 | PMOS half |
| 0 | 1 | 1 | PMOS half |
| 1 | 0 | 1 | PMOS half |
| 1 | 1 | 0 | NMOS half |

Four transistors.

**The PMOS half is not an OR gate, and the NMOS half is not an AND gate.**

- The PMOS half conducts when A = 0 **or** B = 0, so its condition is
  (NOT A) OR (NOT B). When it conducts, it makes Y = 1.
- The NMOS half conducts when A = 1 **and** B = 1. When it conducts, it makes
  Y = **0**, so it gives NOT (A AND B).

By De Morgan's law, (NOT A) OR (NOT B) = NOT (A AND B). Both halves compute
the same function, NAND. Each half covers the rows of its own output value,
and alone it leaves Y floating on the other rows.

## NOR2: Y = NOT (A OR B)

The mirror of NAND: NMOS in parallel, PMOS in series.

```
          VPWR
           |
        PMOS(A)          series: only if A=0 AND B=0 -> Y connects to 1
           |
        PMOS(B)
           |
           +-------- Y
        +--+--+
        |     |
     NMOS(A) NMOS(B)     parallel: if A=1 OR B=1 -> Y connects to 0
        |     |
        +--+--+
          VGND
```

The PMOS half handles the row `0 0 -> 1`. The NMOS half handles the rows
`0 1`, `1 0` and `1 1 -> 0`. Four transistors.

## Why one stage cannot make AND

To make Y = A AND B in one stage, you would need:

- Y = 1 when A = 1 and B = 1: switches in series from VPWR that close on 1.
  Those are NMOS.
- Y = 0 when A = 0 or B = 0: switches in parallel to VGND that close on 0.
  Those are PMOS.

```
          VPWR
           |
        NMOS(A)     <- NMOS on the 1 side
           |
        NMOS(B)
           |
           +------- Y
        +--+--+
        |     |
     PMOS(A) PMOS(B)   <- PMOS on the 0 side
        |     |
        +--+--+
          VGND
```

The logic is correct, but each transistor is on the side that it is bad at:

| A | B | Y should be | Y actually gets |
|---|---|---|---|
| 1 | 1 | 1 (1.8 V) | about 1.3 V (weak) |
| 0 | x | 0 (0 V) | about 0.5 V (weak) |

A weak value at the input of the next gate turns on both of its halves a
little. Current then flows from VPWR to VGND, the gate switches more slowly,
and noise has less margin. Along a chain of gates, this gets worse at each
step.

So NMOS must be on the 0 side and PMOS on the 1 side. Inputs at 1 then push
the output toward 0, which means **every static CMOS stage inverts**.
[06](06-library-design-and-minimality.md) states this as a proof.

The library builds **AND = NAND + inverter** and **OR = NOR + inverter**.
The inverter costs two transistors and gives a full-strength output.

## Why NAND is preferred over NOR

PMOS transistors are weaker than NMOS transistors of the same size. Holes
move about 2-3 times more slowly than electrons. NOR puts the PMOS
transistors in series, which makes the weak side weaker, so its PMOS
transistors must be wider. NAND puts the strong NMOS transistors in series
instead. So NAND is usually smaller and faster.

Next: [04 Standard cells](04-standard-cells.md) shows which gates a real
library provides.
