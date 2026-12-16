#!/bin/bash
# The three non-test Rust legs of `task.sh done` / CI `core` job, at the tag,
# exactly as package.json (`lint:core`) and ci.yml spell them, plus
# --locked --offline. Read-only on the tree; artefacts go to CARGO_TARGET_DIR.
S=/work
R=$S/study-end
O=$S/probes/A1
export CARGO_TARGET_DIR=$S/target
L=$O/lint_legs.log
{
  echo "## toolchain"; rustc -V; cargo -V; cargo clippy -V; cargo fmt --version
  echo "## uptime: $(uptime)"

  echo "## leg fmt start $(date -u +%FT%TZ)"
  cargo fmt --manifest-path "$R/Cargo.toml" --all --check
  echo "## leg fmt exit $?"

  echo "## leg clippy-host start $(date -u +%FT%TZ)"
  /usr/bin/time -p cargo clippy --locked --offline --manifest-path "$R/Cargo.toml" --workspace --all-targets -- -D warnings
  echo "## leg clippy-host exit $?"

  echo "## leg clippy-wasm32 start $(date -u +%FT%TZ)"
  /usr/bin/time -p cargo clippy --locked --offline --manifest-path "$R/Cargo.toml" --workspace --target wasm32-unknown-unknown -- -D warnings
  echo "## leg clippy-wasm32 exit $?"
  echo "## end $(date -u +%FT%TZ)"
} > "$L" 2>&1
