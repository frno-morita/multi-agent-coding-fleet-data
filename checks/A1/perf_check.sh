#!/bin/bash
# `pnpm perf:core:check` at the tag, spelled as cargo (package.json), plus
# --locked --offline. --check only READS crate/examples/perf/baseline.tsv
# (path is CARGO_MANIFEST_DIR-relative), so the tree stays untouched.
S=/work
R=$S/study-end
O=$S/probes/A1
export CARGO_TARGET_DIR=$S/target
{
  echo "## hw: $(sysctl -n machdep.cpu.brand_string) ncpu=$(sysctl -n hw.ncpu) mem=$(sysctl -n hw.memsize)"
  echo "## os: $(sw_vers -productVersion) $(uname -r) $(uname -m)"
  rustc -V
  echo "## uptime before build: $(uptime)"
  echo "## build start $(date -u +%FT%TZ)"
  /usr/bin/time -p cargo build --locked --offline --release --manifest-path "$R/Cargo.toml" -p aurora-kernel --example perf-baseline
  echo "## build exit $?"
  echo "## uptime before run: $(uptime)"
  echo "## run start $(date -u +%FT%TZ)"
  /usr/bin/time -l "$CARGO_TARGET_DIR/release/examples/perf-baseline" --check
  echo "## run exit $?"
  echo "## uptime after run: $(uptime)"
  echo "## end $(date -u +%FT%TZ)"
} > "$O/perf_check.log" 2>&1
