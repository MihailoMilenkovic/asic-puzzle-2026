# Tools

`gds.ksy` is a [Kaitai Struct](https://kaitai.io/) description of the GDSII
record layer. Each line has a comment that explains it.

| File | Purpose |
|---|---|
| `gds.ksy` | The format description. |
| `compile.js` | Compiles `gds.ksy` to `gds.py`. The npm compiler has no CLI. |
| `dump.py` | Prints the records of a `.gds` file with `gds.py`. |
| `fetch_pdk.sh` | Downloads the sky130 `hd` Liberty file, and the exact library GDS and cell models that made the puzzle, and checks their SHA-256. |
| `synth_warmup.sh` | Synthesises `warmup/00_source.v` to sky130 cells with Yosys. |
| `equiv_warmup.sh` | Proves that a warm-up netlist is equivalent to `warmup/00_source.v`. |
| `extract_netlist.py` | Extracts a gate-level Verilog netlist from a sky130 GDS file with KLayout. |
| `clues.py` | Recomputes the decoded clues of `docs/puzzle-clues.md` from the puzzle files. |
| `analyze_netlist.py` | Cones, next-state equations, constant comparisons and a block map of `netlists/puzzle.v`. |
| `probe_rules.py` | Reads the puzzle's rules out of the netlist by simulation, into `puzzle_rules.json`. |
| `puzzle_blocks.json` | The flip-flops of each block of the puzzle chip, with the evidence. |
| `solve_chip.py` | Finds the input that sets `success`, by SAT on the netlist (with `sat_wrapper.v`). |
| `solve_rules.py` | Solves the Star Battle rules of `puzzle_rules.json` with z3, and checks uniqueness. |
| `run_bits.py` | Sends 121 input bits through the netlist in simulation, and prints `success` and the message. |
| `simulate.py` | Replays the inputs of a VCD file into a netlist with Icarus Verilog, and compares its outputs with the file. |
| `environment.yml` | Conda env with Python, Node.js, the Kaitai runtime, Yosys, KLayout and Icarus Verilog. |

## View in the browser

Open https://ide.kaitai.io/, paste `gds.ksy`, and upload a `.gds` file.

## Run locally

From this directory:

```bash
conda env create -f environment.yml
conda activate kaitai-gds
npm install
npm run compile                        # writes gds.py
python dump.py ../puzzle.gds 30        # print the first 30 records
python dump.py ../warmup/04_final.gds
```

Run `npm run compile` again after each change to `gds.ksy`.

## Synthesis and equivalence (warm-up)

`docs/flow/03-synthesis.md` explains these steps. In the conda env (run `conda env update -f tools/environment.yml` if the env
is older than these scripts):

```bash
tools/synth_warmup.sh                       # writes tools/build/warmup_synth.v
tools/equiv_warmup.sh tools/build/warmup_synth.v
tools/equiv_warmup.sh warmup/01_netlist.v
```

`synth_warmup.sh` runs `fetch_pdk.sh`. On the first run, it downloads the
sky130 `hd` Liberty file (12.8 MB) and a 121 MB archive of the open_pdks
build, from which it keeps the library GDS and the cell Verilog models, and
checks their SHA-256. Yosys runs as `yowasp-yosys` (Yosys
compiled to WebAssembly). It can only open files under the current
directory, so the scripts change to the repository root, and their file
arguments must be inside the repository. Set `YOSYS=yosys` to use a native
Yosys instead.

## Netlist extraction

`docs/07-netlist-recovery.md` explains the method. In the conda env, from the
repository root:

```bash
tools/fetch_pdk.sh
pdk="tools/sky130_fd_sc_hd__tt_025C_1v80.lib tools/sky130_fd_sc_hd.gds"  # two arguments
# Warm-up: extract, compare with the DEF, and prove it equivalent to the source.
python tools/extract_netlist.py warmup/04_final.gds $pdk netlists/warmup.v \
    --def warmup/03_post_place_and_route.def
tools/equiv_warmup.sh netlists/warmup.v
# Puzzle:
python tools/extract_netlist.py puzzle.gds $pdk netlists/puzzle.v
```

The two netlists are committed in `netlists/`. Rerun these commands after
each change to the extractor, and commit the result with the change. The
output is deterministic, so the diff shows only real changes.

The script first compares each cell in the GDS with the library cell of the
same name, and stops if any cell differs. Then it
prints a summary: instance and net counts, the cell check results, nets
with no cell pins, driven nets with no load, and nets with loads but no
driver.

## Simulation against the example recording

`docs/10-puzzle-interface.md` explains the recording. After `fetch_pdk.sh`:

```bash
python tools/simulate.py netlists/puzzle.v example_inputs.vcd
```

The script writes a test bench into `tools/build/` that replays the
recorded inputs, runs it with Icarus Verilog and the official sky130 cell
models, and compares the outputs at every falling clock edge. It exits with
an error and lists the first mismatches if any output differs.

## Analysis of the puzzle netlist

`docs/11-puzzle-structure.md` explains the method. With the conda env and
after `fetch_pdk.sh`:

```bash
python tools/analyze_netlist.py cones                    # every flip-flop's cone
python tools/analyze_netlist.py equations u320 --bit 3   # next-state functions
python tools/analyze_netlist.py constants u1593          # comparisons with constants
python tools/analyze_netlist.py map tools/build/map.png  # the die, by block
python tools/probe_rules.py                              # writes tools/puzzle_rules.json
```

## Solving the puzzle

`docs/12-solving-the-puzzle.md` explains both methods:

```bash
python tools/solve_chip.py --out tools/build/solution_chip.txt     # SAT on the netlist
python tools/solve_rules.py --out tools/build/solution_rules.txt   # constraints on the rules
python tools/run_bits.py --file tools/build/solution_rules.txt     # what the chip prints
```
