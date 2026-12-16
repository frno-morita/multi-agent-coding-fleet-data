#!/bin/bash
# Reconstruct what `shellcheck scripts/*.sh` (CI's command) reports at selected CI-run SHAs,
# using read-only git (ls-tree + show) into private temp dirs. shellcheck 0.11.0 locally;
# CI's apt version is unknown, so this is a reconstruction, not CI's own output.
R=/work/study-repo
W=/work/probes/A1-review/sc
mkdir -p "$W"
echo "shellcheck $(shellcheck --version | sed -n 2p)"
for sha in "$@"; do
  d="$W/$sha/scripts"; rm -rf "$W/$sha"; mkdir -p "$d"
  for f in $(git -C "$R" ls-tree --name-only "$sha" scripts/ | grep -E '\.sh$'); do
    git -C "$R" show "$sha:$f" > "$W/$sha/$f"
  done
  out=$(cd "$W/$sha" && shellcheck -f gcc scripts/*.sh 2>&1); rc=$?
  codes=$(printf '%s\n' "$out" | grep -oE '^[^:]+:[0-9]+:[0-9]+: [a-z]+: .*\[SC[0-9]+\]' | sed -E 's/^scripts\/([^:]+):([0-9]+):[0-9]+: ([a-z]+): .*\[(SC[0-9]+)\]$/\1:\2 \3 \4/' | tr '\n' ';')
  echo "$sha exit=$rc $codes"
done
