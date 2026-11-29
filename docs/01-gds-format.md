# 01 GDS format

GDSII Stream Format ("GDS") is a binary file of records. It describes the
shapes of a chip layout, one layer at a time. Calma defined it in the 1970s.
No standards body owns it; everyone works from Calma's manual.

## Specifications

| Source | Kind | Notes |
|---|---|---|
| [Calma GDS II Stream Format Manual, Release 6.0 (1987)][calma6] | Official manual | Scanned with an OCR text layer, so search works. Section 5.0 "Stream Syntax" (PDF pages 34-35) has the BNF grammar. The OCR has errors, for example "Syr.nbol" for "Symbol". |
| [SPIE Handbook of Microlithography, section 2.9][spie] | Summary | 12 pages of clean text. Section 2.9.5 (PDF page 9) has the same BNF. It writes `BNGSTR` for `BGNSTR`. |
| [Calma Release 5.1 (1984)][calma5] | Older manual | |

The successor format, OASIS (SEMI P39), is a formal standard. It does not
define GDS.

## Record framing

Every record has a 4-byte header and then a body. All values are big-endian.

```
+--------+--------+--------+--------+---------------------------
|  length (u16)   | rectype| datatype|  body (length - 4 bytes)
+--------+--------+--------+--------+---------------------------
```

- `length` is the size of the whole record, header included.
- `rectype` says which record it is (`0x08` = BOUNDARY, `0x10` = XY, ...).
- `datatype` says how to read the body:

| datatype | Body |
|---|---|
| 0 | no data |
| 1 | bit array (16 bits) |
| 2 | int16 values |
| 3 | int32 values |
| 5 | 8-byte reals (not IEEE: excess-64, base 16) |
| 6 | ASCII string, padded with NUL to an even length |

## Grammar

The records form a nested sequence. This is a shortened form of the BNF in
the manual:

```
<stream>    ::= HEADER BGNLIB [LIBDIRSIZE] [SRFNAME] [LIBSECUR] LIBNAME
                [REFLIBS] [FONTS] [ATTRTABLE] [GENERATIONS] [<FormatType>]
                UNITS {<structure>}* ENDLIB
<structure> ::= BGNSTR STRNAME [STRCLASS] {<element>}* ENDSTR
<element>   ::= {<boundary> | <path> | <SREF> | <AREF> | <text> | <node> | <box>}
                {<property>}* ENDEL
<boundary>  ::= BOUNDARY [ELFLAGS] [PLEX] LAYER DATATYPE XY
<path>      ::= PATH [ELFLAGS] [PLEX] LAYER DATATYPE [PATHTYPE] [WIDTH]
                [BGNEXTN] [ENDEXTN] XY
<SREF>      ::= SREF [ELFLAGS] [PLEX] SNAME [<strans>] XY
<AREF>      ::= AREF [ELFLAGS] [PLEX] SNAME [<strans>] COLROW XY
<text>      ::= TEXT [ELFLAGS] [PLEX] LAYER TEXTTYPE [PRESENTATION]
                [PATHTYPE] [WIDTH] [<strans>] XY STRING
<strans>    ::= STRANS [MAG] [ANGLE]
```

## What the records mean

| GDS stores | Meaning |
|---|---|
| `UNITS` | Two reals: the user unit per database unit, and the database unit in metres. All coordinates are int32 multiples of the database unit. |
| Structure (`BGNSTR` ... `ENDSTR`) | A **cell**: a named group of shapes and instances. |
| `BOUNDARY` | A polygon, as a closed list of points. |
| `PATH` | A centre line plus a width. It is shorthand for a polygon, not a "wire" with endpoints. |
| `SREF`, `AREF` | An instance (or an array of instances) of another cell, with offset, rotation, mirror and magnification. This is the hierarchy. |
| `TEXT` | A string at a point on a layer, for example a pin name. |
| `LAYER`, `DATATYPE` | Two integers. The PDK's layer map gives them a meaning (see [05](05-sky130-pdk.md)). |

GDS does **not** store:

- **Connectivity.** No nets and no pins as objects. Two shapes are connected
  only if they overlap on layers that connect.
- **Devices.** No transistor objects. A transistor is where poly crosses diff
  (see [02](02-silicon-and-transistors.md)).
- **Materials.** No thickness, resistance or material names. Only layer numbers.

So a GDS file is a stack of 2-D drawings, one per mask layer, plus a cell
hierarchy and some labels. The circuit is implicit in which shapes overlap.

## The first records of `puzzle.gds`

```
offset  len  record    datatype  value
     0    6  HEADER    int16     600            <- stream version 6
     6   28  BGNLIB    int16     timestamps
    34    8  LIBNAME   string    "LIB"
    42   20  UNITS     real8     0.001, 1e-9    <- 1 DB unit = 1 nm; user unit = 1 um
    62   28  BGNSTR    int16     timestamps
    90   14  STRNAME   string    "INTERNAL_7"
   104    4  BOUNDARY  none
   108    6  LAYER     int16     200
   114    6  DATATYPE  int16     0
   120   44  XY        int32     (0,0) (0,2720) (4140,2720) (4140,0) (0,0)
   164    4  ENDEL     none
   168    4  ENDSTR    none
```

The whole file has 136,936 records and 81 cells. The top cell `puzzle`
holds all 9,875 instances.

## Tools

- `tools/gds.ksy` decodes the record layer. Open it in the
  [Kaitai Web IDE](https://ide.kaitai.io/) with a `.gds` file to see the
  bytes and the parsed records side by side.
- [KLayout](https://www.klayout.de/) and [gdstk](https://github.com/heitzmann/gdstk)
  read GDS into a layout database with the hierarchy.

### Kaitai Struct and ANTLR

Both generate parsers from a grammar file. ANTLR parses text: a lexer makes
tokens, and the parser selects rules with lookahead. Kaitai parses binary:
it reads fields in order, and values that it already read (a length, a type
code) decide what comes next. GDS records carry their own length and type,
so Kaitai fits the record layer well. The nesting of records into elements
and cells (the BNF above) is a token grammar, which a short loop over the
records handles.

[calma6]: https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/calma/GDS_II_Stream_Format_Manual_6.0_Feb87.pdf
[calma5]: https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/calma/GDS_II_Stream_Format_5.1_Aug84.pdf
[spie]: https://www.klayout.de/forum/uploads/editor/v2/k4lfi69nrv9k.pdf
