#!/bin/bash
# A4-review: an 8 m wall, Width=0.3, Height=2.8 (analytic 6.72 m3) and a
# 4.25 x 3.1 x 3 box (analytic 39.525 m3) typed at growing offsets from the
# origin; every export format written; OBJ checked by the scout's oracle; the
# STL checked by a tiny stdlib binary-STL volume reader.
set -u
S=/work
SVC=$S/target/release/aurora-service
BLANK=$S/probes/A4/service-out/blank.aurora
W=$S/probes/A4-review/farwall
mkdir -p "$W"
for off in ${OFFS:-0 100000 600000 6500000}; do
  printf 'Wall Width=0.3 Height=2.8 %s,%s %s,%s ""\nBox %s.5,%s.5,0 %s.75,%s.6,0 3\n' \
    "$off" "$off" "$((off + 8))" "$off" "$((off + 20))" "$off" "$((off + 24))" "$((off + 3))" > "$W/s-$off.txt"
  "$SVC" run "$BLANK" "$W/s-$off.txt" > "$W/s-$off.aurora" 2> "$W/s-$off.report.json"
  echo "offset=$off run=$? $(grep -o '"outcome":"[^"]*"' "$W/s-$off.report.json")"
  for f in obj stl glb ifc dxf; do
    "$SVC" convert --to "$f" < "$W/s-$off.aurora" > "$W/s-$off.$f" 2> "$W/s-$off.$f.err"
    printf '  %s exit=%s bytes=%s\n' "$f" "$?" "$(wc -c < "$W/s-$off.$f" | tr -d ' ')"
  done
  python3 -I "$S/probes/A4/obj_check.py" "$W/s-$off.obj" | sed -n '2,3p'
  python3 -I "$S/probes/A4-review/stl_vol.py" "$W/s-$off.stl"
done
