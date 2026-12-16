#!/bin/bash
# Count line-anchored #[test] attributes at given commits (read-only git grep).
R=/work/study-repo
for c in "$@"; do
  n=$(git -C "$R" grep -h -c -E '^[[:space:]]*#\[test\]' "$c" -- '*.rs' | awk '{s+=$1} END {print s}')
  d=$(git -C "$R" log -1 --format='%cI %s' "$c" | cut -c1-70)
  echo "$c $n $d"
done
