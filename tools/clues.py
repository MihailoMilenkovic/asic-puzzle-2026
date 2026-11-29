"""Recompute the decoded clues of docs/puzzle-clues.md from the puzzle files.

Usage: python clues.py   (from any directory; reads the files at the repository root)

Prints:
  1. the VCD header text (date and version);
  2. the input bits of each attempt in example_inputs.vcd, as 11 characters
     of 11 bits (bits 0-6 = 7-bit ASCII, lowest bit first; bits 7-10 extra);
  3. the message on O after each attempt;
  4. the rectangles below the die in puzzle.gds, decoded as Morse code.
"""

import re
from pathlib import Path

import klayout.db as db

from simulate import Change, read_vcd, value_at

ROOT = Path(__file__).resolve().parent.parent
MORSE = {
    ".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F",
    "--.": "G", "....": "H", "..": "I", ".---": "J", "-.-": "K", ".-..": "L",
    "--": "M", "-.": "N", "---": "O", ".--.": "P", "--.-": "Q", ".-.": "R",
    "...": "S", "-": "T", "..-": "U", "...-": "V", ".--": "W", "-..-": "X",
    "-.--": "Y", "--..": "Z",
}  # fmt: skip


def attempts(changes: dict[str, list[Change]]) -> list[tuple[int, int]]:
    """Each attempt as (start, end) in ps: from a fall of rst_n to the next one."""
    starts = [c.time for c in changes["rst_n"] if c.value == "0"]
    end = max(c.time for cs in changes.values() for c in cs)
    return list(zip(starts, starts[1:] + [end]))


def input_bits(changes: dict[str, list[Change]], start: int, end: int) -> str:
    """The value of I just before each rising clock edge with enable = 1."""
    bits = ""
    for edge in (c.time for c in changes["clk"] if c.value == "1"):
        if start <= edge < end and value_at(changes["enable"], edge - 1) == "1":
            bits += value_at(changes["I"], edge - 1)
    return bits


def message(changes: dict[str, list[Change]], start: int, end: int) -> str:
    """The non-zero values of O in an attempt, as ASCII."""
    values = [
        int(c.value, 2)
        for c in changes["O"]
        if start <= c.time < end and "x" not in c.value
    ]
    return "".join(chr(v) for v in values if v)


def morse() -> str:
    """Decode the INTERNAL_* rectangles below the die. A dot is one unit wide
    (the narrowest mark), a dash three; a gap of three units ends a letter,
    and a gap of seven ends a word."""
    layout = db.Layout()
    layout.read(str(ROOT / "puzzle.gds"))
    top = layout.top_cell()
    marks = sorted(
        (i.dbbox().left, i.dbbox().right)
        for i in top.each_inst()
        if layout.cell(i.cell_index).name.startswith("INTERNAL_")
    )
    unit = min(right - left for left, right in marks)
    code, previous = "", None
    for left, right in marks:
        if previous is not None:
            gap = round((left - previous) / unit)
            code += " / " if gap >= 7 else " " if gap >= 3 else ""
        code += "-" if round((right - left) / unit) == 3 else "."
        previous = right
    words = [
        " ".join(MORSE[letter] for letter in word.split()) for word in code.split(" / ")
    ]
    return f"{code}\n  = {' '.join(w.replace(' ', '') for w in words)}"


def main() -> None:
    vcd = ROOT / "example_inputs.vcd"
    header = vcd.read_text().split("$enddefinitions")[0]
    for field in ("date", "version"):
        found = re.search(rf"\${field}\s+(.*?)\s+\$end", header, re.S)
        print(f"VCD ${field}: {found.group(1) if found else '(none)'}")

    changes = read_vcd(vcd).changes
    for n, (start, end) in enumerate(attempts(changes), 1):
        bits = input_bits(changes, start, end)
        print(f"\nattempt {n}: {len(bits)} input bits")
        text = ""
        for k in range(0, len(bits), 11):
            word = bits[k : k + 11]
            value = sum(int(b) << i for i, b in enumerate(word[:7]))
            text += chr(value)
            print(
                f"  char {k // 11:2d}: bits 0-6 {word[:7]} = {value:3d} {chr(value)!r}  bits 7-10 {word[7:]}"
            )
        print(f"  input as text: {text!r}")
        print(f"  message on O:  {message(changes, start, end)!r}")

    print(f"\nMorse code below the die:\n  {morse()}")


if __name__ == "__main__":
    main()
