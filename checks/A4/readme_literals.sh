#!/bin/bash
# A4 probe: feed the README's own literal command examples to the headless
# runner, one script each, and record accept/refuse. Writes only under $OUT.
set -u
S=/work
SVC=$S/target/release/aurora-service
OUT=$S/probes/A4/service-out
while IFS='|' read -r label line; do
  [ -z "$label" ] && continue
  printf '%b\n' "$line" > "$OUT/lit.txt"
  "$SVC" run "$OUT/blank.aurora" "$OUT/lit.txt" > "$OUT/lit.aurora" 2> "$OUT/lit.report.json"
  rc=$?
  code=$(grep -o '"code":"[^"]*"' "$OUT/lit.report.json" | head -1)
  msg=$(grep -o '"message":"[^"]*"' "$OUT/lit.report.json" | head -1 | cut -c1-170)
  echo "$label	exit=$rc	$code	$msg"
done <<'EOF'
alias L (upper case)|L 0,0 10,0
alias rec|rec 0,0 5,4
Wall Height=3.2|Wall Height=3.2 0,0 5,0 ""
Wall h=3 (abbreviated option)|Wall h=3 0,0 5,0 ""
Box h=3 (no Height option on Box)|Box h=3 0,0,0 4,3,0 3
CPlane World|CPlane World
CPlane 3Point (README spelling)|CPlane 3Point 0,0,0 1,0,0 0,1,0
CPlane ThreePoint (code spelling)|CPlane ThreePoint 0,0,0 1,0,0 0,1,0
CPlane Elevation 3|CPlane Elevation 3
CPlane Named (none saved)|CPlane Named
Circle Diameter|Circle 0,0 Diameter 4
Rectangle Center|Rectangle Center 0,0 2,1
Polyline Close|Polyline 0,0 4,0 4,3 Close
Wall Justify=Left|Wall Justify=Left 0,0 5,0 ""
typed polar entry @5<30|Line 0,0 @5<30
typed relative r3,4|Line 0,0 r3,4
mm suffix length|Line 0,0 3500mm,0
Distance|Distance 0,0,0 3,4,12
EOF
