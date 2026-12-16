#!/usr/bin/env bash
# Produce every export the study-end CLI can write, from one scripted document.
# Usage: bash make-exports.sh   (after build.sh)
set -uo pipefail
SP=/work
SVC="$SP/target-probes/release/aurora-service"
FIX="$SP/study-end/crate/src/persist/fixtures/v6.aurora"
P="$SP/probes/A3"
O="$P/out"
rm -rf "$O"; mkdir -p "$O"

"$SVC" run "$FIX" "$P/script.txt" > "$O/doc.aurora" 2> "$O/run-report.json"
echo "run exit $?"
"$SVC" validate < "$O/doc.aurora" > "$O/validate.json"
echo "validate exit $?"
for to in aurora dxf glb ifc obj stl; do
  "$SVC" convert --to "$to" < "$O/doc.aurora" > "$O/export.$to" 2> "$O/convert-$to.err"
  echo "convert $to exit $? bytes $(wc -c < "$O/export.$to")"
done
"$SVC" convert --to ifc --layers per-class < "$O/doc.aurora" > "$O/export.per-class.ifc" 2>/dev/null
echo "convert ifc per-class exit $?"
# Determinism: a second conversion must be byte-identical.
for to in dxf glb ifc obj stl; do
  "$SVC" convert --to "$to" < "$O/doc.aurora" | cmp -s - "$O/export.$to" && echo "deterministic $to" || echo "NONDETERMINISTIC $to"
done
# .aurora re-encode identity, twice.
"$SVC" convert --to aurora < "$O/export.aurora" > "$O/reencode2.aurora"
cmp "$O/doc.aurora" "$O/export.aurora" && echo "aurora re-encode identical to run output"
cmp "$O/export.aurora" "$O/reencode2.aurora" && echo "aurora re-encode is a fixed point"
# Re-running the same script over the same fixture is byte-identical.
"$SVC" run "$FIX" "$P/script.txt" 2>/dev/null | cmp -s - "$O/doc.aurora" && echo "run is deterministic"
# DXF and IFC inputs, as the service treats them.
"$SVC" convert --to dxf --format dxf < "$O/export.dxf" > /dev/null 2> "$O/dxf-to-dxf.err"; echo "dxf->dxf exit $? : $(head -1 "$O/dxf-to-dxf.err")"
"$SVC" validate --format dxf < "$O/export.dxf" > "$O/validate-dxf.json"; echo "validate own dxf exit $?"
"$SVC" validate --format ifc < "$O/export.ifc" > "$O/validate-ifc.json" 2>&1; echo "validate own ifc exit $?"
cd "$O" && shasum -a 256 doc.aurora export.*
