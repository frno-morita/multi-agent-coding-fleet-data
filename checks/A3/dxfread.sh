#!/usr/bin/env bash
# Build the dxfread probe against the study-end kernel by path, then read
# (1) Aurora's own DXF export and (2) a hand-written mm-unit DXF.
set -euo pipefail
SP=/work
export CARGO_TARGET_DIR="$SP/target-probes"
P="$SP/probes/A3"
cargo build --offline --release --manifest-path "$P/dxfread/Cargo.toml" 2>&1 | tail -2
BIN="$CARGO_TARGET_DIR/release/a3-dxfread"
echo "== own export"; "$BIN" "$P/out/export.dxf" | cut -c1-220
echo "== handmade"; "$BIN" "$P/handmade.dxf" | cut -c1-260
