#!/bin/bash
# A4-review: a 4 x 3 x 3 box (analytic 36 m3) typed at growing distances from
# the origin (site scale: SWEREF99-like northings are ~6.5e6 m), replayed by
# aurora-service run, exported to OBJ, checked by the scout's stdlib oracle.
set -u
S=/work
SVC=$S/target/release/aurora-service
BLANK=$S/probes/A4/service-out/blank.aurora
W=$S/probes/A4-review/far
mkdir -p "$W"
for off in 0 1000 100000 600000 6500000; do
  x2=$((off + 4)); y2=$((off + 3))
  printf 'Box %s,%s,0 %s,%s,0 3\n' "$off" "$off" "$x2" "$y2" > "$W/box-$off.txt"
  "$SVC" run "$BLANK" "$W/box-$off.txt" > "$W/box-$off.aurora" 2> "$W/box-$off.report.json"
  rc=$?
  "$SVC" convert --to obj < "$W/box-$off.aurora" > "$W/box-$off.obj" 2>/dev/null
  rc2=$?
  echo "offset=$off run=$rc obj=$rc2 report=$(head -c 200 "$W/box-$off.report.json")"
  python3 -I "$S/probes/A4/obj_check.py" "$W/box-$off.obj" | sed -n 2p
done
