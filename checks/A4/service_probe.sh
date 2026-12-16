#!/bin/bash
# A4 probe: drive aurora-service (built at study-end-2026-08-19) over the
# persist fixtures v1..v6 and over a scripted headless session.
# Read-only on the extract; writes only under $OUT.
set -u
S=/work
SVC=$S/target/release/aurora-service
BLANK=$S/target-probes/debug/a4-blank-doc
FIX=$S/study-end/crate/src/persist/fixtures
P=$S/probes/A4
OUT=$P/service-out
rm -rf "$OUT"
mkdir -p "$OUT"

echo "## 1. validate fixtures v1..v6"
for v in 1 2 3 4 5 6; do
  "$SVC" validate < "$FIX/v$v.aurora" > "$OUT/validate-v$v.json" 2> "$OUT/validate-v$v.err"
  rc=$?
  echo "v$v exit=$rc in_bytes=$(wc -c < "$FIX/v$v.aurora" | tr -d ' ') report=$(cat "$OUT/validate-v$v.json")"
done

echo
echo "## 2. convert v6 to every output format (twice, for determinism)"
for f in aurora dxf glb ifc obj stl; do
  "$SVC" convert --to "$f" < "$FIX/v6.aurora" > "$OUT/v6.$f" 2> "$OUT/v6.$f.err"
  rc=$?
  "$SVC" convert --to "$f" < "$FIX/v6.aurora" > "$OUT/v6.again.$f" 2>/dev/null
  same=$(cmp -s "$OUT/v6.$f" "$OUT/v6.again.$f" && echo yes || echo no)
  echo "$f exit=$rc bytes=$(wc -c < "$OUT/v6.$f" | tr -d ' ') sha256=$(shasum -a 256 "$OUT/v6.$f" | cut -c1-16) deterministic=$same err=$(head -c 200 "$OUT/v6.$f.err")"
done

echo
echo "## 3. read our own exports back (internal round trip; NOT independent)"
for f in dxf ifc; do
  "$SVC" validate --format "$f" < "$OUT/v6.$f" > "$OUT/v6.$f.validate.json" 2> "$OUT/v6.$f.validate.err"
  rc=$?
  echo "validate --format $f exit=$rc report=$(head -c 600 "$OUT/v6.$f.validate.json") err=$(head -c 200 "$OUT/v6.$f.validate.err")"
  "$SVC" convert --format "$f" --to aurora < "$OUT/v6.$f" > "$OUT/v6.$f.back.aurora" 2> "$OUT/v6.$f.back.err"
  rc=$?
  echo "convert --format $f --to aurora exit=$rc bytes=$(wc -c < "$OUT/v6.$f.back.aurora" | tr -d ' ') err=$(head -c 300 "$OUT/v6.$f.back.err")"
  if [ "$rc" = 0 ]; then
    "$SVC" validate < "$OUT/v6.$f.back.aurora" > "$OUT/v6.$f.back.validate.json"
    echo "   back.aurora validate exit=$? report=$(head -c 400 "$OUT/v6.$f.back.validate.json")"
  fi
done

echo
echo "## 4. scripted headless session over a blank document"
"$BLANK" > "$OUT/blank.aurora"
"$BLANK" levels > "$OUT/levels.aurora"
"$SVC" validate < "$OUT/blank.aurora" > "$OUT/blank.validate.json"; echo "blank validate exit=$? $(cat "$OUT/blank.validate.json")"
"$SVC" run "$OUT/blank.aurora" "$P/day14.txt" > "$OUT/day14.aurora" 2> "$OUT/day14.report.json"
rc=$?
echo "run day14.txt exit=$rc out_bytes=$(wc -c < "$OUT/day14.aurora" | tr -d ' ')"
echo "report: $(cat "$OUT/day14.report.json")"
"$SVC" run "$OUT/blank.aurora" "$P/day14.txt" > "$OUT/day14.again.aurora" 2>/dev/null
echo "run deterministic: $(cmp -s "$OUT/day14.aurora" "$OUT/day14.again.aurora" && echo yes || echo no)"
"$SVC" validate < "$OUT/day14.aurora" > "$OUT/day14.validate.json"; echo "day14 validate exit=$? $(cat "$OUT/day14.validate.json")"
for f in dxf glb ifc obj stl; do
  "$SVC" convert --to "$f" < "$OUT/day14.aurora" > "$OUT/day14.$f" 2> "$OUT/day14.$f.err"
  echo "day14 convert $f exit=$? bytes=$(wc -c < "$OUT/day14.$f" | tr -d ' ') err=$(head -c 200 "$OUT/day14.$f.err")"
done

echo
echo "## 5. one-command scripts: what a headless script can and cannot reach"
while IFS='|' read -r label doc line; do
  [ -z "$label" ] && continue
  printf '%s\n' "$line" > "$OUT/one.txt"
  "$SVC" run "$OUT/$doc" "$OUT/one.txt" > "$OUT/one.aurora" 2> "$OUT/one.report.json"
  rc=$?
  code=$(grep -o '"code":"[^"]*"' "$OUT/one.report.json" | head -1)
  msg=$(grep -o '"message":"[^"]*"' "$OUT/one.report.json" | head -1 | cut -c1-160)
  echo "$label	exit=$rc	$code	$msg"
done <<'EOF'
Line|blank.aurora|Line 0,0 10,0
Polyline|blank.aurora|Polyline 0,0 5,0 5,5 ""
Rectangle|blank.aurora|Rectangle 0,0 5,4
Circle|blank.aurora|Circle 0,0 2
Box|blank.aurora|Box 0,0,0 4,3,0 3
Box Parametric=Yes|blank.aurora|Box Parametric=Yes 0,0,0 4,3,0 3
ExtrudeCrv|blank.aurora|ExtrudeCrv
Move|blank.aurora|Move
Copy|blank.aurora|Copy
Rotate|blank.aurora|Rotate
CPlane|blank.aurora|CPlane Elevation 3
Offset|blank.aurora|Offset
Drape|blank.aurora|Drape
ContourLabel|blank.aurora|ContourLabel
Wall|blank.aurora|Wall Width=0.3 Height=2.8 0,0 8,0 ""
Door|blank.aurora|Door
Window|blank.aurora|Window
Levels|levels.aurora|Levels ""
Distance|blank.aurora|Distance 0,0 3,4
Trim|blank.aurora|Trim
Extend|blank.aurora|Extend
SetProperty|blank.aurora|SetProperty
RecipeEdit|blank.aurora|RecipeEdit
ZoomExtents|blank.aurora|ZoomExtents
Delete|blank.aurora|Delete
Hide|blank.aurora|Hide
Show|blank.aurora|Show
SelAll|blank.aurora|SelAll
SelNone|blank.aurora|SelNone
Undo|blank.aurora|Undo
Redo|blank.aurora|Redo
Units|blank.aurora|Units
Level|blank.aurora|Level
SiteLocation|blank.aurora|SiteLocation
ImportTerrain|blank.aurora|ImportTerrain
Contour|blank.aurora|Contour
Section|blank.aurora|Section
Commands|blank.aurora|Commands
Explode(x reserved)|blank.aurora|x
Param(reserved)|blank.aurora|Param
EOF
echo "## done"
