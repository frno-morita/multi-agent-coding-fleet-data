#!/usr/bin/env bash
# Build the demread probe against the study-end kernel and diff its reading of
# the committed sample DEM against a stdlib reading of the same file.
set -euo pipefail
SP=/work
export CARGO_TARGET_DIR="$SP/target-probes"
P="$SP/probes/A3"
ASC="$SP/study-end/src/lib/aurora/sample-site.asc"
cargo build --offline --release --manifest-path "$P/dxfread/Cargo.toml" --bin demread 2>&1 | tail -1
echo "== kernel"; "$CARGO_TARGET_DIR/release/demread" "$ASC"
echo "== stdlib"; python3 -I "$P/asc_stdlib.py" "$ASC"
