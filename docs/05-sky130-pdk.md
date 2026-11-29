# 05 The sky130 PDK

## What a PDK is

A **Process Design Kit** is the package that a fab gives to designers, so
that they can make chips in that fab's process. It contains:

| Part | What it says | Use for the puzzle |
|---|---|---|
| Layer map | GDS number <-> layer name and purpose | Reading the layers of `puzzle.gds` |
| Design rules | Minimum widths, spacings and overlaps | Explains shape sizes; not needed to read the design |
| Device models | SPICE models of the transistors | Only for analog simulation |
| Standard cell libraries | Ready-made gates: GDS, LEF outline, Liberty timing, Verilog model | The function and pins of each cell in `puzzle.gds` |
| Tool setup files | Tech files for Magic, KLayout, Netgen, OpenROAD | Extracting a netlist from the GDS |

**sky130** is SkyWater's 130 nm CMOS process. Google and SkyWater released
it in 2020 as the first fully open-source PDK, so all of these parts are
public. `puzzle.gds` uses its `sky130_fd_sc_hd` library: the library's cell
and via names appear in the file, and its cells are 2.72 um tall.

## Masks: why GDS is a list of layers

The fab builds the chip in many steps. For each step it uses a
**photomask** that shows where to dope, etch or deposit material. Each GDS
layer becomes one mask, or a mask is computed from several layers. That is
why GDS is "polygons per layer number": it is a drawing of the masks. The
physics is in the fab process, not in the file.

## The layer stack

```
  met5   72/20   thick top metal (power distribution)
   | via4 71/44
  met4   71/20
   | via3 70/44
  met3   70/20
   | via2 69/44
  met2   69/20
   | via  68/44
  met1   68/20   power rails and short wires
   | mcon 67/44
  li1    67/20   local interconnect: wiring inside a cell (specific to sky130)
   | licon1 66/44
  poly 66/20 / diff 65/20   the transistors
  ---------------------------------- silicon wafer
```

A contact or via is a small square on its own layer. Where it overlaps the
layer below and the layer above, it connects them. This is how a net moves
between layers.

## Datatypes

The second number of a layer pair is its **purpose**:

| Datatype | Purpose |
|---|---|
| 20 | drawing (the real shapes), on most layers |
| 44 | drawing, on cut and implant layers (contacts, vias, implants) |
| 16 | pin shapes |
| 5 | labels (text) |

## Layers in `puzzle.gds`

Names are from the official [layer table][layers]. "Count" is the number of
GDS elements on that layer.

| Layer | Name | Purpose | Count | Role |
|---|---|---|---:|---|
| 64/20 | nwell | drawing | 69 | n-well, where PMOS transistors go |
| 64/16, 64/5 | nwell | pin, label | 71, 71 | |
| 64/59 | pwell | label | 71 | |
| 122/16 | pwell | pin | 71 | |
| 65/20 | diff | drawing | 215 | active area, opposite type to the well: transistor source and drain |
| 65/44 | tap | drawing | 2 | active area, same type as the well: connects a well to power |
| 66/20 | poly | drawing | 358 | transistor gates and short wires |
| 66/44 | licon1 | drawing | 2,085 | contact from diff, tap or poly up to li1 |
| 66/15 | poly | short | 2 | marks an intended short |
| 67/20 | li1 | drawing | 619 + 7 paths | local interconnect |
| 67/16, 67/5 | li1 | pin, label | 568, 521 | cell pins and pin names (`A`, `B`, `Y`, ...) |
| 67/44 | mcon | drawing | 1,251 | contact from li1 to met1 |
| 68/20 | met1 | drawing | 49 + 3,835 paths | metal 1 |
| 68/16, 68/5 | met1 | pin, label | 140, 140 | pins and names, for example `VPWR` and `VGND` |
| 68/44 | via | drawing | 8 | met1 to met2 |
| 69/20 | met2 | drawing | 1,371 + 2,421 paths | metal 2 |
| 69/44 | via2 | drawing | 6 | met2 to met3 |
| 70/20 | met3 | drawing | 45 + 868 paths | metal 3 |
| 70/16, 70/5 | met3 | pin, label | 13, 13 | pins and names |
| 70/44 | via3 | drawing | 6 | met3 to met4 |
| 71/20 | met4 | drawing | 16 + 47 paths | metal 4 |
| 71/44 | via4 | drawing | 1 | met4 to met5 |
| 72/20 | met5 | drawing | 19 + 18 paths | metal 5 |
| 71/16, 71/5 | met4 | pin, label | 12, 2 | pins and names |
| 72/16, 72/5 | met5 | pin, label | 18, 2 | pins and names |
| 78/44 | hvtp | drawing | 70 | high-Vt PMOS implant |
| 93/44 | nsdm | drawing | 70 | n+ source/drain implant |
| 94/20 | psdm | drawing | 70 | p+ source/drain implant |
| 95/20 | npc | drawing | 76 | nitride poly cut, under licon1 on poly |
| 81/4 | areaid.sc | identifier | 69 | marks a standard cell area |
| 81/23 | areaid.de | identifier | 1 | marks a diode |
| 83/44 | text | label | 73 | general text |
| 235/4 | prBndry | boundary | 1 | place-and-route boundary |
| 200/0 | not in the sky130 table | | 2 | not identified |
| 236/0 | not in the sky130 table | | 68 | not identified |

Most metal is on met1 and met2. The few vias on `68/44` and up are because
most vias are **cells**: the layout places `VIA_M1M2_PR` 3,154 times and
`VIA_L1M1_PR_MR` 2,696 times as instances. Each count above is per cell definition, so
a via cell's shapes count once, however often the cell is placed.

## Links

Read in this order:

1. [PDK documentation][docs]
2. [Layer table][layers]: the decoder for the GDS layer numbers.
3. [Rules summary](https://skywater-pdk.readthedocs.io/en/main/rules/summary.html)
4. [Device details](https://skywater-pdk.readthedocs.io/en/main/rules/device-details.html):
   cross-sections of the transistors.
5. [Periphery rules](https://skywater-pdk.readthedocs.io/en/main/rules/periphery.html):
   the full design rules, for reference.
6. [The `hd` standard cell library](https://skywater-pdk.readthedocs.io/en/main/contents/libraries/sky130_fd_sc_hd/README.html):
   one page per cell, with schematic, layout and function. Start with
   `inv_1` and `nand2_1`.
7. [Library source](https://github.com/google/skywater-pdk-libs-sky130_fd_sc_hd):
   GDS, LEF and Verilog for each cell.
8. [PDK repository](https://github.com/google/skywater-pdk)
9. [open_pdks](https://github.com/RTimothyEdwards/open_pdks): builds the
   tool setup files, such as the Magic and KLayout tech files.
10. [volare](https://github.com/efabless/volare): downloads a ready-built
    sky130 PDK.

[docs]: https://skywater-pdk.readthedocs.io/en/main/
[layers]: https://skywater-pdk.readthedocs.io/en/main/rules/layers.html
