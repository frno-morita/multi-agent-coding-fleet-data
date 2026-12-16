#!/bin/bash
# For each frozen .aurora fixture at the tag: every commit that touched it
# (following renames), and the blob hash at the tag. Read-only git.
G=/work/study-repo
T=study-end-2026-08-19
for v in 1 2 3 4 5 6; do
  p=crate/src/persist/fixtures/v$v.aurora
  echo "== v$v  blob@tag=$(git -C "$G" rev-parse "$T:$p")  bytes=$(git -C "$G" cat-file -s "$T:$p")"
  git -C "$G" log "$T" --follow --format='   %h %ad %s' --date=short -- "$p" | cut -c1-120
done
