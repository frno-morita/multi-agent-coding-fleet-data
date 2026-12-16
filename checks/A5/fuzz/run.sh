#!/bin/bash
# Fixed-budget dependency-free fuzz of the tag's three byte-level front doors.
H=/work/probes/A5/fuzz
TAG=/work/study-end
export CARGO_TARGET_DIR=/work/target-probes
SECS=${SECS:-60}
t0=$(date +%s)
cargo build --offline --manifest-path "$H/Cargo.toml" -q 2>&1 | grep -E "^error" | head
echo "build $(( $(date +%s) - t0 )) s"
BIN="$CARGO_TARGET_DIR/debug/a5-fuzz-probe"
for t in dxf dem aurora; do
  "$BIN" "$t" "$SECS" 0x5eed0f4c9abcdef1 "$TAG" "$H/out"
  echo "exit $? ($t)"
done
