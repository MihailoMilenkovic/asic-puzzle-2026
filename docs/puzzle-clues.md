# Puzzle clues

A log of every clue found in the puzzle files: where it is, the raw data,
how it was decoded, and what we think it means. `tools/clues.py` recomputes
the decoded clues from the files.

The decoding is exact. The meaning is our interpretation, and the
"Certainty" column says how sure we are of it.

## Summary

| # | Where | Clue | Theme |
|---:|---|---|---|
| 1 | `example_inputs.vcd`, the inputs | "The night s" + "ky awaits  " = **"The night sky awaits"** | stars |
| 2 | `puzzle.gds`, below the die | Morse code: **PER ARENAM AD ASTRA**, "through the sand to the stars" | stars, silicon |
| 3 | `example_inputs.vcd`, the `$date` | `Sat Dec 31 23:59:60 2016`: the last leap second | time, astronomy |
| 4 | `example_inputs.vcd`, the `$version` | "Leave no stone unturned! But for this file, consider looking at it in a waveform viewer instead." | look everywhere |
| 5 | `example_inputs.vcd`, the outputs | both example inputs get `TRY AGAIN` on `O` | a correct input gives another message |
| 6 | `puzzle.gds` and `warmup/04_final.gds`, met2 | three broken concentric rings: the Jane Street logo | none (in both files) |

## 1. The example inputs spell a sentence

**Raw data.** Each attempt in `example_inputs.vcd` sends 121 bits on `I`,
one per clock while `enable` is 1
([10-puzzle-interface.md](10-puzzle-interface.md)).

**Decoding.** The chip has a bit counter (0 to 10) and a character counter
(0 to 10), so the 121 bits are 11 words of 11 bits. In each word, bits 0 to
6 are a 7-bit ASCII code, lowest bit first; bits 7 to 10 are 0 in both
attempts.

| Attempt | Text | Message on `O` |
|---:|---|---|
| 1 | `"The night s"` | `TRY AGAIN` |
| 2 | `"ky awaits  "` | `TRY AGAIN` |

Together: **"The night sky awaits"**.

**Meaning.** The examples are deliberately wrong inputs ("not the correct
inputs", says the README), but they are readable English, so the input is
most likely text. The 4 extra bits per character are unexplained: 7 data
bits + 4 check bits is the size of a Hamming(11,7) error-correcting code.

**Certainty.** The decoding to text: certain (every character is a common
ASCII character). That the 4 extra bits are check bits: a hypothesis.

**Later finding.** The input is an 11 x 11 Star Battle grid, not text
([11-puzzle-structure.md](11-puzzle-structure.md)). The example inputs are
ASCII drawn into the grid's rows: a message from the authors, but not a valid
grid (a valid row has exactly 2 stars). The Hamming hypothesis was wrong.

## 2. Morse code below the die

**Raw data.** `INTERNAL_3` and `INTERNAL_7` are single rectangles on layer
200/0, which no sky130 process step uses. They are placed 36 times in one
row at y = -52.72 um, outside the die (the die starts at y = 0). There are
two widths, 1.38 um and 4.14 um.

![The strip below the die: the line at the top is the bottom edge of the die](images/puzzle-morse.png)

**Decoding.** Morse code has fixed ratios, and all of them match:

| Morse rule | Units | On the die |
|---|---:|---|
| dot | 1 | 1.38 um wide |
| dash | 3 | 4.14 um wide |
| gap inside a letter | 1 | 1.38 um |
| gap between letters | 3 | 4.14 um |
| gap between words | 7 | 9.66 um |

```
 .--.  .  .-.   /  .-  .-.  .  -.  .-  --   /  .-  -..   /  .-  ...  -  .-.  .-
  P    E   R       A    R   E   N   A   M      A    D       A    S   T   R   A
```

**Meaning.** Latin: *per* "through", *arenam* "sand" (the form of *arena*
after *per*; the English "arena" comes from the sand floor of Roman
amphitheatres), *ad* "to", *astra* "the stars": **"through the sand to the
stars"**. It is a play on the motto *per aspera ad astra*, "through
hardships to the stars". Sand is the raw material of silicon chips.

**Certainty.** The Morse decoding: certain. The play on words: very likely.
That sand means silicon: our interpretation.

## 3. The leap second

**Raw data.** The VCD header has `$date Sat Dec 31 23:59:60 2016 $end`.
Simulators normally write the real date of the run here.

**Meaning.** 23:59:60 UTC on 2016-12-31 was a real leap second, the last
one so far. Leap seconds are added because the Earth's rotation, measured
against the stars, drifts away from atomic time. So it fits the star theme,
and it may also point to something about time or dates.

**Certainty.** That the date was chosen on purpose: very likely (second 60
does not exist on a normal day). What it means for the puzzle: unknown.

## 4. "Leave no stone unturned"

**Raw data.** The VCD `$version` field: "Leave no stone unturned! But for
this file, consider looking at it in a waveform viewer instead."

**Meaning.** The authors hid things in the files (clues 2 and 3 are
examples), and the waveforms are worth looking at closely. Clue 1 came from
looking at the input waveform.

**Certainty.** That it is a hint to look everywhere: certain.

## 5. `TRY AGAIN`

**Raw data.** After each attempt, when `enable` falls, `O` shows one ASCII
character per clock: `TRY AGAIN`, then 0. `success` stays 0.

**Meaning.** The "output generator" block writes a message that depends on
the result; a correct input should make `success` 1 and write another
message, which is probably the answer.

**Certainty.** The decoding: certain. That a correct input changes the
message: likely.

## 6. The Jane Street logo

![The met2 drawing in puzzle.gds](images/puzzle-met2-logo.png)

**Raw data.** Three groups of met2 shapes (596, 470 and 300 squares) at
x, y = 35 to 52 um, connected to nothing. The warm-up GDS has the same three
groups.

**Meaning.** The Jane Street logo, drawn in metal. Because the warm-up has it
too, it is a signature, not a clue for this puzzle.

**Certainty.** Certain.

## Open questions

Answered since:

- **Text or rules?** Rules. The chip checks a Star Battle puzzle on an
  11 x 11 grid ([11-puzzle-structure.md](11-puzzle-structure.md)); the
  correct grid makes the chip print `(* TWO STARS *)`
  ([12-solving-the-puzzle.md](12-solving-the-puzzle.md)).
- **The 4 extra bits per character** are columns 7 to 10 of the grid, not
  check bits.

Still open:

- Does the leap second mean anything beyond the star theme?
- The Jane Street blog post that the README links to has not been read yet.
