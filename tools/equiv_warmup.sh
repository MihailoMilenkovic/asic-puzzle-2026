#!/usr/bin/env bash
# Prove that a sky130 gate-level netlist of the warm-up design is equivalent
# to warmup/00_source.v, with Yosys.
#
# Usage: tools/equiv_warmup.sh <netlist.v>
#   Exits 0 and prints "Equivalence successfully proven!" on success.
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

# Both sides are flattened and their multi-bit nets split into single bits,
# so that register and net names match whatever naming style the netlist
# uses. async2sync models the asynchronous reset as a synchronous one, which
# the equivalence passes support.
#
# Tap and decap cells have no logic and no Liberty function, so they are
# deleted from the netlist before the check.
"$yosys" -q -l "$log" -p "
    read_verilog $repo/warmup/00_source.v
    prep -top adder_demo -flatten
    splitnets
    async2sync
    rename adder_demo gold
    design -stash gold

    read_liberty -ignore_miss_func $lib
    read_verilog $netlist
    delete adder_demo/t:sky130_fd_sc_hd__tapvpwrvgnd_1 adder_demo/t:sky130_fd_sc_hd__decap_3
    prep -top adder_demo -flatten
    splitnets
    async2sync
    rename adder_demo gate
    design -stash gate

    design -copy-from gold -as gold gold
    design -copy-from gate -as gate gate
    equiv_make gold gate equiv
    hierarchy -top equiv
    equiv_simple -seq 5
    equiv_induct -seq 5
    equiv_status -assert
"
# shellcheck disable=SC2016  # "$equiv" is a literal Yosys cell type.
grep -E 'Found [0-9]+ \$equiv|Of those|successfully' "$log"
