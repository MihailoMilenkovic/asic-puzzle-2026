# GDS Kaitai tools

`gds.ksy` is a [Kaitai Struct](https://kaitai.io/) description of the GDSII
record layer. Each line has a comment that explains it.

| File | Purpose |
|---|---|
| `gds.ksy` | The format description. |
| `compile.js` | Compiles `gds.ksy` to `gds.py`. The npm compiler has no CLI. |
| `dump.py` | Prints the records of a `.gds` file with `gds.py`. |
| `environment.yml` | Conda env with Python, Node.js and the Kaitai runtime. |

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
