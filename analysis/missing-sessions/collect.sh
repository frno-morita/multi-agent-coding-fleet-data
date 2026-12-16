#!/usr/bin/env bash
# Derive telemetry rows for trial sessions that the 582-row corpus lacks, with the study's own
# collector (scripts/agent_stats.sh at the study-end commit). Only its session selection is replaced.
#
#   collect.sh <northern-lights clone> <opencode.db> <output dir>
#
# Reads the clone through `git archive` and the database read-only; works in a temporary folder.
# Only numbers, ids and session titles leave the database (the collector's own privacy rule).
set -euo pipefail
REPO="$1"; DB="$2"; OUT="$3"; REV=e0324546
W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
mkdir -p "$OUT" "$W/study" "$W/split"
git -C "$REPO" archive "$REV" scripts/agent_stats.sh .aurora | tar -x -C "$W/study"
git -C "$W/study" init -q
awk '/^  ids="\$\(q "SELECT id/ { print "  ids=\"$(cat \"$AURORA_IDS\")\""; skip = 1 }
     skip { if (/ORDER BY time_created;/) skip = 0; next } { print }' \
  "$W/study/scripts/agent_stats.sh" > "$W/study/scripts/collect_patched.sh"
grep -q 'AURORA_IDS' "$W/study/scripts/collect_patched.sh"
ROWS="$W/study/.aurora/stats.d"; cp -R "$ROWS" "$W/all"

# Main sessions of the trial, 5-19 August 2026 (UTC). The last condition is the benchmark session
# that Appendix C already excludes by name.
sqlite3 -readonly "$DB" "SELECT id || '|' || time_updated || '|' || date(time_created/1000,'unixepoch')
  FROM session WHERE parent_id IS NULL
   AND (directory LIKE '%/northern-lights%' OR directory LIKE '%/aurora-work/%')
   AND time_created >= strftime('%s','2026-08-05')*1000 AND time_created < strftime('%s','2026-08-20')*1000
   AND id <> 'ses_fe6851689ffef4QOU1VnGg5KSZ' ORDER BY time_created;" > "$W/main"
: > "$W/missing.ids"; : > "$W/split.ids"; : > "$W/days"
while IFS='|' read -r id upd day; do
  if [ ! -e "$ROWS/$id.tsv" ]; then echo "$id|$upd" >> "$W/missing.ids"; echo "$day missing" >> "$W/days"
  else echo "$day in_corpus" >> "$W/days"
    if awk '$1 == "tool_question_s" && $2 == "-" { f = 1 } END { exit !f }' "$ROWS/$id.tsv"; then echo "$id|$upd" >> "$W/split.ids"; fi
  fi
done < "$W/main"

table() { # table <dir of rows> <ids file>: one TSV, columns in the collector's order
  local first=1 id
  while IFS='|' read -r id _; do
    [ "$first" = 1 ] && { cut -f1 "$1/$id.tsv" | paste -s -; first=0; }
    cut -f2- "$1/$id.tsv" | paste -s -
  done < "$2"
}
run() { AURORA_IDS="$2" bash "$W/study/scripts/collect_patched.sh" --backfill --db "$DB" --out "$1"; }
if [ -s "$W/missing.ids" ]; then run "$W/all" "$W/missing.ids"; fi
if [ -s "$W/split.ids" ]; then run "$W/split" "$W/split.ids"; fi
table "$W/all" "$W/missing.ids" > "$OUT/missing.tsv"
table "$W/split" "$W/split.ids" > "$OUT/timesplit.tsv"
{ printf 'date\tin_corpus\tmissing\n'
  awk '{ n[$1 " " $2]++; d[$1] = 1 } END { for (x in d) printf "%s\t%d\t%d\n", x, n[x " in_corpus"], n[x " missing"] }' "$W/days" | sort
} > "$OUT/days.tsv"
cat "$OUT/days.tsv"
echo "missing rows: $(wc -l < "$W/missing.ids" | tr -d ' '); rows without a time split: $(wc -l < "$W/split.ids" | tr -d ' ')"
