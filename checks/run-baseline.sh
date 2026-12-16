#!/usr/bin/env bash
# Baseline: build and run the study-end test suite exactly as pinned.
set -u
S=/work
export CARGO_TARGET_DIR="$S/target"
LOG="$S/baseline.log"
cd "$S/study-end" || exit 2
{
  echo "## toolchain"; rustc -vV; cargo -V; sw_vers; uname -m
  echo "## start $(date -u +%FT%TZ)"
} > "$LOG" 2>&1
( time cargo test --locked --workspace --no-fail-fast ) >> "$LOG" 2>&1
rc=$?
echo "## exit $rc end $(date -u +%FT%TZ)" >> "$LOG"
grep -E '^test result:' "$LOG" | awk '{p+=$4; f+=$6; i+=$8} END {print "passed",p,"failed",f,"ignored",i}' >> "$LOG"
tail -3 "$LOG"
