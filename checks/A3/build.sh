#!/usr/bin/env bash
# Build the study-end aurora-service binary and the kernel's dump/check examples
# from the read-only extract, into the shared probe target dir. --locked --offline:
# the pinned Cargo.lock is the only dependency source; nothing is fetched.
set -euo pipefail
SP=/work
export CARGO_TARGET_DIR="$SP/target-probes"
M="$SP/study-end/Cargo.toml"
rustc --version
cargo --version
cargo build --locked --offline --release --manifest-path "$M" -p aurora-service --bin aurora-service
cargo build --locked --offline --release --manifest-path "$M" -p aurora-kernel --example dump --example check
ls -la "$CARGO_TARGET_DIR/release/aurora-service" "$CARGO_TARGET_DIR/release/examples/dump" "$CARGO_TARGET_DIR/release/examples/check"
