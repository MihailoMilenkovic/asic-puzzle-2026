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

"$here/fetch_pdk.sh"
lib="$here/sky130_fd_sc_hd__tt_025C_1v80.lib"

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
