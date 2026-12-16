#!/usr/bin/env bash
# Reviewer probe: replay two boxes at z=3.2 m over the v6 fixture with the
# study-end aurora-service built by probes/A3/build.sh, then compare where the
# IFC and the OBJ put them. Read-only on the extract.
set -uo pipefail
SP=/work
SVC="$SP/target-probes/release/aurora-service"
FIX="$SP/study-end/crate/src/persist/fixtures/v6.aurora"
P="$SP/probes/A3-review"
O="$P/out"
rm -rf "$O"; mkdir -p "$O"
"$SVC" run "$FIX" "$P/script.txt" > "$O/doc.aurora" 2> "$O/run-report.json"; echo "run exit $?"
for to in ifc obj; do
  "$SVC" convert --to "$to" < "$O/doc.aurora" > "$O/export.$to" 2> "$O/convert-$to.err"; echo "convert $to exit $?"
done
"$SP/target-probes/release/examples/dump" "$O/doc.aurora" > "$O/doc.dump" 2>&1; echo "dump exit $?"
echo "--- run report"; cat "$O/run-report.json"; echo
echo "--- IFC proxies and their placements"
grep -n -E "IFCBUILDINGELEMENTPROXY|IFCRELCONTAINEDINSPATIALSTRUCTURE" "$O/export.ifc"
echo "--- dump lines mentioning level/placement"
grep -n -i -E "level|placement|at \(" "$O/doc.dump" | tail -20
