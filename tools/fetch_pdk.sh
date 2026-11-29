#!/usr/bin/env bash
# Download the sky130_fd_sc_hd files that the tools need, and check them.
#
# Usage: tools/fetch_pdk.sh
#   Downloads each file into tools/ if it is missing, then checks its SHA-256.
#   Both files come from the same pinned commit of OpenROAD-flow-scripts. The
#   skywater-pdk-libs repository has the cell GDS files one by one, and only
#   the JSON sources that the Liberty file is built from.
#
#   sky130_fd_sc_hd__tt_025C_1v80.lib  timing and function of each cell,
#                                      typical corner (25 C, 1.8 V)
#   sky130_fd_sc_hd.gds                the layout of every cell
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
base="https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/b5dceb3c08fd30c9a1c5c0587bc6a57e0392080a/flow/platforms/sky130hd"

# fetch <file name> <path under $base> <sha256>
fetch() {
    local file="$here/$1"
    if [[ ! -f "$file" ]]; then
        curl -fsSL -o "$file.part" "$base/$2"
        mv "$file.part" "$file"
    fi
    echo "$3  $file" | sha256sum --check --quiet
}

fetch sky130_fd_sc_hd__tt_025C_1v80.lib lib/sky130_fd_sc_hd__tt_025C_1v80.lib \
    ec0e1067a35c8bf20b11e58d1e8ac53326067e4dac84a125cc1b917a3518d0d9
fetch sky130_fd_sc_hd.gds gds/sky130_fd_sc_hd.gds \
    15240e34c50e42419336c0f3f498aaeac1e1e403c62134c0eee088225b69dc13
