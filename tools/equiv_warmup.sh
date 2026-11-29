#!/usr/bin/env bash
# Prove that a sky130 gate-level netlist of the warm-up design is equivalent
# to warmup/00_source.v, with Yosys.
#
# Usage: tools/equiv_warmup.sh <netlist.v>
#   Exits 0 and prints "Induction step proven: SUCCESS!" on success.
#   On failure, exits 1, and the log has the input sequence that makes the
#   two designs differ.
#   Run tools/synth_warmup.sh first: it downloads the Liberty file.
#   Set YOSYS to use another Yosys binary. The default Yosys (yowasp-yosys)
#   can only open files under the current directory, so the script runs from
#   the repository root, and the netlist must be inside the repository.
set -euo pipefail

if [[ $# -ne 1 ]]; then
    echo "usage: $0 <netlist.v>" >&2
    exit 2
fi
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(dirname "$here")"
yosys="${YOSYS:-yowasp-yosys}"
lib="$here/sky130_fd_sc_hd__tt_025C_1v80.lib"
netlist="$(realpath "$1")"
cd "$repo"
log="$here/build/equiv_$(basename "$netlist" .v).log"
mkdir -p "$here/build"

# docs/flow/03-synthesis.md explains each step.
#
# Tap and decap cells have no logic and no Liberty function, so they are
# deleted from the netlist. async2sync models the asynchronous reset as a
# synchronous one, which the SAT solver supports. The miter compares the
# outputs of the two designs, and sat proves by induction that they never
# differ, starting with all flip-flops at 0 (the state after reset).
status=0
"$yosys" -q -l "$log" -p "
    read_verilog $repo/warmup/00_source.v
    prep -top adder_demo -flatten
    async2sync
    rename adder_demo gold
    design -stash gold

    read_liberty -ignore_miss_func $lib
    read_verilog $netlist
    delete adder_demo/t:sky130_fd_sc_hd__tapvpwrvgnd_1 adder_demo/t:sky130_fd_sc_hd__decap_3
    prep -top adder_demo -flatten
    async2sync
    rename adder_demo gate
    design -stash gate

    design -copy-from gold -as gold gold
    design -copy-from gate -as gate gate
    miter -equiv -flatten -make_outputs gold gate miter
    hierarchy -top miter
    sat -verify -tempinduct -prove trigger 0 -set-init-zero -seq 1 -maxsteps 20 miter
" || status=$?
grep -E 'Induction step proven|model found' "$log" || true
exit "$status"
