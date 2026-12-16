#!/bin/bash
# Re-execute the already-built kernel unit-test binary from the baseline build
# (no recompilation), with cwd = package root as cargo does, to get a second
# outcome list and a warm wall-clock. Output: rerun_kernel_lib.log
S=/work
O=$S/probes/A1
BIN=$S/target/debug/deps/aurora-afdd659db7137c9a
cd "$S/study-end/crate" || exit 9
{
  echo "## uptime before: $(uptime)"
  echo "## start $(date -u +%FT%TZ)"
  /usr/bin/time -p "$BIN" 2>&1
  echo "## exit $?"
  echo "## uptime after: $(uptime)"
} > "$O/rerun_kernel_lib.log" 2>&1
