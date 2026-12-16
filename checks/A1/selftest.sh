#!/bin/bash
# Run the coordination selftest (CI job `scripts`, step `task.sh selftest`)
# at the tag, on a private copy of the tree, sandboxed under a private TMPDIR.
# CARGO_TARGET_DIR is unset so the synthetic crates build as they would on CI.
S=/work
O=$S/probes/A1
mkdir -p "$O/tmp"
unset CARGO_TARGET_DIR
export TMPDIR="$O/tmp"
export AURORA_PROGRESS=1
{
  echo "## bash: $(command -v bash) $(bash --version | head -1)"
  echo "## shellcheck: $(shellcheck --version | sed -n 2p)"
  echo "## uptime: $(uptime)"
  echo "## start $(date -u +%FT%TZ)"
  /usr/bin/time -p bash "$O/tree/scripts/task_selftest.sh"
  echo "## exit $?"
  echo "## end $(date -u +%FT%TZ)"
} > "$O/selftest.log" 2>&1
