#!/usr/bin/env bash
# A2 probe: build driver against the study-end kernel, run fixed cases + seeded sweep, check in Python.
set -euo pipefail
P=/work/probes/A2
export CARGO_TARGET_DIR=/work/target-probes
SEED=${SEED:-20260819}
N=${N:-300}
cargo build --offline --locked --manifest-path "$P/Cargo.toml" 2>&1 | grep -E "^error|Finished" || true
BIN="$CARGO_TARGET_DIR/debug/a2-geometry-oracle-driver"
rm -rf "$P/out"
mkdir -p "$P/out"
"$BIN" "$P/out"
python3 -I "$P/gen_sweep.py" "$SEED" "$N" > "$P/out/sweep_params.txt"
/usr/bin/time -p "$BIN" "$P/out" "$P/out/sweep_params.txt"
python3 -I "$P/check_mesh.py" "$P/out" > "$P/out/report.txt" || echo "check_mesh exit=$?"
python3 -I "$P/check_sweep.py" "$P/out" > "$P/out/sweep_report.txt" || echo "check_sweep exit=$?"
echo done
