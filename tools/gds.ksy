# A Kaitai Struct description of the GDSII record layer.
# A .ksy file is YAML. Kaitai compiles it into a parser class.
#
# Browse: open https://ide.kaitai.io/, paste this file, and upload a .gds file.
# Python: ksc -t python gds.ksy && pip install kaitaistruct
#         then Gds.from_file("puzzle.gds").records
#
# Scope: this file splits the stream into records and decodes LAYER,
# DATATYPE, XY and the name strings. Other bodies stay raw bytes.
# Reference: Calma "GDS II Stream Format Manual", Release 6.0 (1987).

# --- meta: settings for the whole file -----------------------------------
meta:
  id: gds          # Name of the format. The generated class is "Gds".
  endian: be       # Read all multi-byte integers big-endian, as GDS requires.

# --- seq: what the top level of the file contains, in order ---------------
seq:
  - id: records              # One field, named "records".
    type: record             # Each item has the user-defined type "record".
    repeat: until            # Read items in a loop until a condition is true.
    repeat-until: _.rectype == rec_type::endlib
                             # "_" is the item just read. Stop after ENDLIB.

# --- types: user-defined structures ---------------------------------------
types:

  # One GDS record: a 4-byte header, then a body.
  record:
    seq:
      - id: len              # Bytes 0-1 of the record.
        type: u2             # Unsigned 16-bit integer.
                             # The length of the whole record, header included.
      - id: rectype          # Byte 2: which record this is.
        type: u1             # Unsigned 8-bit integer.
        enum: rec_type       # Show the number as a name from "rec_type" below.
      - id: datatype         # Byte 3: the kind of data in the body.
        type: u1             # 0 = none, 2 = int16, 3 = int32, 5 = real8, 6 = string.
      - id: body             # The rest of the record.
        size: len - 4        # Its size comes from the "len" field read above.
                             # Kaitai reads exactly this many bytes, so an
                             # unknown record type is skipped safely.
        type:
          switch-on: rectype # Select the body layout from the record type.
          cases:
            'rec_type::layer': s2_body       # LAYER holds one int16.
            'rec_type::datatype': s2_body    # DATATYPE holds one int16.
            'rec_type::xy': xy_body          # XY holds a list of points.
            'rec_type::libname': str_body    # LIBNAME holds a string.
            'rec_type::strname': str_body    # STRNAME: the name of a cell.
            'rec_type::sname': str_body      # SNAME: the cell an SREF places.
                             # Any other record type: "body" stays raw bytes.

  # A body that holds one signed 16-bit integer.
  s2_body:
    seq:
      - id: value
        type: s2             # Signed 16-bit integer.

  # A body that holds an ASCII string.
  str_body:
    seq:
      - id: value
        type: str            # A string field.
        size-eos: true       # It fills the body to its end ("end of stream").
        encoding: ASCII      # GDS strings are ASCII.
        pad-right: 0         # Remove the trailing NUL byte that GDS adds to
                             # give a string an even length.

  # A body that holds a list of (x, y) points.
  xy_body:
    seq:
      - id: points
        type: point          # Each item is a "point" (defined below).
        repeat: eos          # Read points until the body ends.
                             # 8 bytes per point: a 44-byte XY record has a
                             # 40-byte body, so it holds 5 points.

  # One coordinate pair, in database units (in puzzle.gds, 1 unit = 1 nm).
  point:
    seq:
      - id: x
        type: s4             # Signed 32-bit integer.
      - id: y
        type: s4

# --- enums: names for numeric codes ----------------------------------------
# The numbers are the record type codes from the GDSII spec, Release 6.
# A code outside this list comes back as a plain integer.
enums:
  rec_type:
    0x00: header       # Stream version number.
    0x01: bgnlib       # Start of the library, with timestamps.
    0x02: libname      # Library name.
    0x03: units        # Two 8-byte reals: user and metre size of a DB unit.
    0x04: endlib       # End of the library (and of the file).
    0x05: bgnstr       # Start of a structure (a cell).
    0x06: strname      # Name of that structure.
    0x07: endstr       # End of the structure.
    0x08: boundary     # Start of a polygon element.
    0x09: path         # Start of a path (wire) element.
    0x0a: sref         # Start of a single cell instance.
    0x0b: aref         # Start of an array of cell instances.
    0x0c: text         # Start of a text label element.
    0x0d: layer        # Layer number of the element.
    0x0e: datatype     # Datatype number of the element.
    0x0f: width        # Width of a path.
    0x10: xy           # Coordinates of the element.
    0x11: endel        # End of the element.
    0x12: sname        # Name of the cell that an SREF or AREF places.
    0x13: colrow       # Columns and rows of an AREF.
    0x14: textnode     # Not used (obsolete).
    0x15: node         # Start of a node (electrical net) element.
    0x16: texttype     # Text type number of a TEXT element.
    0x17: presentation # Font and alignment of a TEXT element.
    0x18: spacing      # Not used (obsolete).
    0x19: string       # The text of a TEXT element.
    0x1a: strans       # Reflection and absolute-angle flags of a transform.
    0x1b: mag          # Magnification of a transform.
    0x1c: angle        # Rotation angle of a transform.
    0x1d: uinteger     # Not used (obsolete).
    0x1e: ustring      # Not used (obsolete).
    0x1f: reflibs      # Names of the reference libraries.
    0x20: fonts        # Names of the text font files.
    0x21: pathtype     # End style of a path: 0 flush, 1 round, 2 half-width, 4 custom.
    0x22: generations  # Number of old structure copies to keep.
    0x23: attrtable    # Name of the attribute definition file.
    0x24: styptable    # Not used (unreleased feature).
    0x25: strtype      # Not used (unreleased feature).
    0x26: elflags      # Template and external-data flags of an element.
    0x27: elkey        # Not used (unreleased feature).
    0x28: linktype     # Not used (unreleased feature).
    0x29: linkkeys     # Not used (unreleased feature).
    0x2a: nodetype     # Node type number of a NODE element.
    0x2b: propattr     # Attribute number of a property.
    0x2c: propvalue    # Value of a property.
    0x2d: box          # Start of a box element.
    0x2e: boxtype      # Box type number of a BOX element.
    0x2f: plex         # Plex number of an element.
    0x30: bgnextn      # Start extension of a PATHTYPE 4 path.
    0x31: endextn      # End extension of a PATHTYPE 4 path.
    0x32: tapenum      # Tape number of a multi-reel stream.
    0x33: tapecode     # Tape code of a multi-reel stream.
    0x34: strclass     # Calma internal use.
    0x35: reserved     # Reserved.
    0x36: format       # Archive or filtered format type.
    0x37: mask         # Layer and datatype list of a filtered format.
    0x38: endmasks     # End of the MASK list.
    0x39: libdirsize   # Number of pages in the library directory.
    0x3a: srfname      # Name of the sticks rules file.
    0x3b: libsecur     # Access control list of the library.
