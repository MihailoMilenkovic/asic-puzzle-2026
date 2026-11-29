#!/usr/bin/env bash
# Synthesise warmup/00_source.v to sky130_fd_sc_hd standard cells with Yosys.
#
# Usage: tools/synth_warmup.sh [output.v]
#   Writes the netlist (default: tools/build/warmup_synth.v) and prints the
#   cell statistics. Set YOSYS to use another Yosys binary.
#   The default Yosys (yowasp-yosys) can only open files under the current
#   directory, so the script runs from the repository root, and the output
#   path must be inside the repository.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
repo="$(dirname "$here")"
yosys="${YOSYS:-yowasp-yosys}"
out="$(realpath -m "${1:-$here/build/warmup_synth.v}")"
cd "$repo"

# The sky130 hd Liberty file, typical corner (25 C, 1.8 V), pinned to a
# commit of OpenROAD-flow-scripts. The skywater-pdk-libs repository holds
# only the JSON sources that this file is built from.
lib="$here/sky130_fd_sc_hd__tt_025C_1v80.lib"
lib_url="https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/b5dceb3c08fd30c9a1c5c0587bc6a57e0392080a/flow/platforms/sky130hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
lib_sha256="ec0e1067a35c8bf20b11e58d1e8ac53326067e4dac84a125cc1b917a3518d0d9"

if [[ ! -f "$lib" ]]; then
    curl -fsSL -o "$lib.part" "$lib_url"
    mv "$lib.part" "$lib"
fi
echo "$lib_sha256  $lib" | sha256sum --check --quiet

mkdir -p "$(dirname "$out")"

# The lpflow cells are power-gating cells (isolation, retention). They are
# valid logic functions, so ABC picks them unless it is told not to.
"$yosys" -q -l "${out%.v}.log" -p "
    read_verilog $repo/warmup/00_source.v
    synth -top adder_demo -flatten
    dfflibmap -liberty $lib -dont_use *lpflow*
    abc -liberty $lib -dont_use *lpflow*
    opt_clean -purge
    tee -o ${out%.v}.stat.txt stat -liberty $lib
    write_verilog -noattr $out
"
cat "${out%.v}.stat.txt"
echo "wrote $out"
