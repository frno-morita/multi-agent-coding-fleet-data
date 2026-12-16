#!/usr/bin/env bash
# PROTOTYPE (angle A1) -- re-execute the agents' own gate at the study-end tag
# and write one TSV row per leg plus the raw logs. Intended home in the paper
# repo: scripts/replicate_gate.sh, outputs under analysis/gate-replication/<host>-<date>/.
#
# Usage: replicate_gate.sh <code-repo> <out-dir>
# Needs: git, rustup toolchain 1.97.1 with clippy+rustfmt+wasm32-unknown-unknown,
#        shellcheck (any version; recorded), bash, python3 (stdlib only).
# Installs nothing. Cargo runs --locked against the tag's Cargo.lock; add
# --offline if the registry cache is already warm.
set -u
CODE=${1:?code repo}; OUT=${2:?out dir}
TAG=study-end-2026-08-19
TC=${AURORA_TOOLCHAIN:-1.97.1}
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
TREE=$OUT/tree; rm -rf "$TREE"; mkdir -p "$TREE"
git -C "$CODE" archive "$TAG" | tar -x -C "$TREE"
export CARGO_TARGET_DIR=$OUT/target
C="cargo +$TC"
{
  echo "tag	$(git -C "$CODE" rev-parse "$TAG^{commit}")"
  echo "date_utc	$(date -u +%FT%TZ)"
  echo "host	$(uname -srm)"
  echo "cpu	$( (sysctl -n machdep.cpu.brand_string 2>/dev/null || grep -m1 'model name' /proc/cpuinfo | cut -d: -f2) | sed 's/^ *//')"
  echo "rustc	$($C --version 2>/dev/null; rustc +"$TC" -V)"
  echo "shellcheck	$(shellcheck --version 2>/dev/null | sed -n 2p)"
} > "$OUT/env.tsv"
printf 'leg\tcommand\texit\twall_s\n' > "$OUT/legs.tsv"
leg() { # leg <name> <cmd...>
  local name=$1; shift; local t0 t1 rc
  t0=$(date +%s)
  ( cd "$TREE" && "$@" ) > "$OUT/$name.log" 2>&1; rc=$?
  t1=$(date +%s)
  printf '%s\t%s\t%s\t%s\n' "$name" "$*" "$rc" "$((t1 - t0))" >> "$OUT/legs.tsv"
}
leg tests        $C test --locked --workspace --no-fail-fast
leg tests_rerun  $C test --locked --workspace --no-fail-fast      # flakiness: second, warm run
leg clippy_host  $C clippy --locked --workspace --all-targets -- -D warnings
leg fmt          $C fmt --all --check
leg clippy_wasm  $C clippy --locked --workspace --target wasm32-unknown-unknown -- -D warnings
leg shellcheck   bash -c 'shellcheck scripts/*.sh'
leg selftest     env TMPDIR="$OUT" AURORA_PROGRESS=1 bash scripts/task_selftest.sh
# Per-target counts from cargo's own 'test result:' lines, for both runs.
for r in tests tests_rerun; do
  python3 -I "$(dirname "$0")/per_binary.py" "$OUT/$r.log" > "$OUT/$r.targets.tsv"
done
# Per-test outcome identity between the two runs (order-insensitive).
for r in tests tests_rerun; do grep -E '^test .* \.\.\. ' "$OUT/$r.log" | sort > "$OUT/$r.outcomes"; done
diff "$OUT/tests.outcomes" "$OUT/tests_rerun.outcomes" > "$OUT/outcome.diff"; echo "outcome_diff_lines	$(wc -l < "$OUT/outcome.diff")" >> "$OUT/env.tsv"
cat "$OUT/legs.tsv"
