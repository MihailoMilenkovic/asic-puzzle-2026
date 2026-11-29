#!/usr/bin/env bash
# Download the sky130_fd_sc_hd files that the tools need, and check them.
#
# Usage: tools/fetch_pdk.sh
#   Downloads each file into tools/ if it is missing or is not the pinned
#   version, and checks its SHA-256.
#
#   sky130_fd_sc_hd__tt_025C_1v80.lib  timing and function of each cell,
#       typical corner (25 C, 1.8 V), from a pinned commit of
#       OpenROAD-flow-scripts.
#   sky130_fd_sc_hd.gds  the layout of every cell, from the ciel build of
#       open_pdks 8afc8346 (2025-07-14). That build pins the hd library at
#       commit 892688b of fossi-foundation/skywater-pdk-libs-sky130_fd_sc_hd,
#       the version that made puzzle.gds and warmup/04_final.gds: every cell
#       in both files is identical to it. The release is one 121 MB archive;
#       only the GDS file is kept.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
orfs="https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/b5dceb3c08fd30c9a1c5c0587bc6a57e0392080a/flow/platforms/sky130hd"
ciel="https://github.com/fossi-foundation/ciel-releases/releases/download/sky130-8afc8346a57fe1ab7934ba5a6056ea8b43078e71/sky130_fd_sc_hd.tar.zst"

# is_pinned <file> <sha256>: true if the file exists and has that checksum.
is_pinned() {
    [[ -f "$1" ]] && echo "$2  $1" | sha256sum --check --quiet --status
}

# check <file> <sha256>: fail with a message if the checksum differs.
check() {
    echo "$2  $1" | sha256sum --check --quiet
}

lib="$here/sky130_fd_sc_hd__tt_025C_1v80.lib"
lib_sha256="ec0e1067a35c8bf20b11e58d1e8ac53326067e4dac84a125cc1b917a3518d0d9"
if ! is_pinned "$lib" "$lib_sha256"; then
    curl -fsSL -o "$lib.part" "$orfs/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
    mv "$lib.part" "$lib"
fi
check "$lib" "$lib_sha256"

gds="$here/sky130_fd_sc_hd.gds"
gds_sha256="c0cce10fedffd4f5b3eb4c95bbefd2b035c33bfb9264d35c8495743b3b852911"
if ! is_pinned "$gds" "$gds_sha256"; then
    archive="$here/build/sky130_fd_sc_hd.tar.zst"
    mkdir -p "$here/build"
    curl -fsSL -o "$archive.part" "$ciel"
    mv "$archive.part" "$archive"
    check "$archive" "17047505cfff30841bf53960b8cbf9e7c79b2a3bbb2ebec0bb254eb441e4ce1e"
    zstd -dc "$archive" | tar -xO sky130A/libs.ref/sky130_fd_sc_hd/gds/sky130_fd_sc_hd.gds > "$gds.part"
    mv "$gds.part" "$gds"
    rm "$archive"
fi
check "$gds" "$gds_sha256"
