# Tools

`gds.ksy` is a [Kaitai Struct](https://kaitai.io/) description of the GDSII
record layer. Each line has a comment that explains it.

| File | Purpose |
|---|---|
| `gds.ksy` | The format description. |
| `compile.js` | Compiles `gds.ksy` to `gds.py`. The npm compiler has no CLI. |
| `dump.py` | Prints the records of a `.gds` file with `gds.py`. |
| `synth_warmup.sh` | Synthesises `warmup/00_source.v` to sky130 cells with Yosys. |
| `equiv_warmup.sh` | Proves that a warm-up netlist is equivalent to `warmup/00_source.v`. |
| `environment.yml` | Conda env with Python, Node.js, the Kaitai runtime and Yosys. |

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

`synth_warmup.sh` downloads the sky130 `hd` Liberty file (12.8 MB) on its
first run and checks its SHA-256. Yosys runs as `yowasp-yosys` (Yosys
compiled to WebAssembly). It can only open files under the current
directory, so the scripts change to the repository root, and their file
arguments must be inside the repository. Set `YOSYS=yosys` to use a native
Yosys instead.
