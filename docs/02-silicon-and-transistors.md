# 02 Silicon and transistors

This doc explains the two layers that make a transistor, `diff` and `poly`,
and how a transistor works as a switch.

## Silicon and doping

A chip is built on a thin disc (wafer) of very pure silicon. Pure silicon
conducts poorly. The fab adds small amounts of other atoms (**dopants**) to
change that:

| Doping | Dopant atoms | Charge carriers | Name |
|---|---|---|---|
| n-type | phosphorus, arsenic | extra electrons (negative) | `n`, or `n+` if heavy |
| p-type | boron | "holes", missing electrons (positive) | `p`, or `p+` if heavy |

The wafer starts as lightly doped p-type silicon, the **substrate**.

## Diffusion ("diff")

A **diffusion region** (also "active") is an area at the top surface of the
wafer that the fab dopes heavily. The name is historical: the dopants were
first put in by diffusing them into the silicon at high temperature.

In sky130, `diff` (65/20) marks these areas. Separate implant layers select
the dopant: `nsdm` (93/44) for n+ and `psdm` (94/20) for p+.

**Diff is not a wire.** It is a patch of doped silicon that forms the body of
a transistor.

## Polysilicon ("poly")

On the wafer, the fab grows a very thin insulating layer of silicon dioxide,
the **gate oxide**. On top of it, the fab deposits polycrystalline silicon
("poly") and etches it into narrow lines. In sky130, `poly` (66/20) marks
these lines.

**Poly is a wire.** It conducts, and where it crosses diff, it is the gate of
a transistor.

## The transistor (MOSFET)

Where a poly line crosses a diff patch, the poly blocks the doping under
itself. The diff splits into two islands, the **source** and the **drain**,
with a narrow gap under the poly.

```
                 poly line (the gate)
                    ||
   +----------------||----------------+
   |  left island   ||   right island |   <- one diff patch, cut in two
   |   (source)     ||     (drain)    |
   +----------------||----------------+
                    ^^
            the gap under the poly = the switch
```

### The three connections

A transistor has three connections. Contacts (`[X]`) connect each part up to
a wire on a higher layer:

```
                         wire A (the input, from another gate)
                              |
                             [X]   <- contact: wire A connects to the poly
                              ||
   +--------------------------||--------------------------+
   |   source island          ||          drain island    |
   |        [X]               ||               [X]        |
   +---------|----------------||----------------|---------+
             |                ||                |
        wire to VGND                       wire to Y
       (power, always 0 V)              (the output signal)
```

| Part | Connects to (NMOS example) | Role |
|---|---|---|
| poly (gate) | input wire A | the control input |
| source | VGND | the power side |
| drain | output wire Y | the output |

### The cross-section

```
                     wire A
                       |
          wire VGND    |      wire Y
              |     ___|___      |
              |    | poly  |     |        <- gate, connected to A
              |    |_______|     |
   ___________|____|_oxide_|_____|________   <- oxide: an insulator
  |   n+ island    |  gap  |  n+ island  |
  |   (source)     |  (p)  |  (drain)    |
  |________________|_______|_____________|
                p-type substrate

  current path (only if the channel exists):  VGND -> source -> gap -> drain -> Y
  control path:                                A -> poly (voltage only, no current)
```

## How the control works: voltage, not current

The control signal is the **voltage** on the poly, not a current in it. The
oxide insulates the poly from the silicon, so no current flows from the gate
into the silicon. The poly acts on the silicon only through the oxide, by
its electric field.

For an **NMOS** (n+ islands in p-type silicon):

- **Gate at 0 V:** the gap stays p-type. The two n+ islands are separated.
  The switch is **off**.
- **Gate at VDD (1.8 V in sky130):** the positive voltage pulls electrons up
  into the gap, just under the oxide. They form a thin n-type **channel**
  between the islands. The switch is **on**.

A **PMOS** is the mirror image. It is p+ islands inside an **n-well**
(64/20), an n-doped area in the substrate. It is **on when the gate is 0**
and off when the gate is 1.

When the gate voltage changes, a very small current flows for a moment to
charge the poly line. After that, no current flows in the gate.

## Power and signals

| Kind | Name | Value | Changes? |
|---|---|---|---|
| Power | VPWR | 1.8 V = logic 1 | Never |
| Power | VGND | 0 V = logic 0 | Never |
| Signal | A, B, Y, ... | 0 V or 1.8 V | Yes: this is the data |

- **No one switches power to each transistor.** Power is always on, and every
  gate connects to both power rails.
- **A signal is a voltage on a wire**, not an amount of current.
- **The gate of each transistor connects to a signal wire**: the output of
  another gate, or an input pin of the chip.
- **Current flows only when a signal changes.** A wire and the gates on it
  act as a small capacitor. When a signal changes, current fills or empties
  that capacitor, and then stops. So a chip uses power when bits change.

## In short

- The power path goes through the diff: source, gap, drain.
- The control path is the poly, insulated above the gap.
- The two paths cross at a right angle and do not touch.

Next: [03 CMOS logic](03-cmos-logic.md) uses these switches to build gates.
