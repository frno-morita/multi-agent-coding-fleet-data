#!/bin/bash
# Independent recount of test numbers at the tag extract (read-only).
SE=/work/study-end
LOG=/work/baseline.log
echo "anchored #[test]: $(grep -rE '^[[:space:]]*#\[test\]' --include='*.rs' "$SE" | wc -l)"
echo "raw occurrences: $(grep -ro '#\[test\]' --include='*.rs' "$SE" | wc -l)"
echo "non-anchored lines:"
grep -rn '#\[test\]' --include='*.rs' "$SE" | grep -vE '^[^:]+:[0-9]+:[[:space:]]*#\[test\]' | sed "s|$SE/||" | cut -c1-80
for d in crate/src crate/tests crate/examples crate-service/src crate-wasm/src crate-wasm/tests; do
  printf '%s %s\n' "$d" "$(grep -rE '^[[:space:]]*#\[test\]' --include='*.rs' "$SE/$d" 2>/dev/null | wc -l)"
done
echo "other test attrs (tokio/wasm_bindgen_test/test_case/rstest/proptest):"
grep -rnE '#\[(tokio::test|wasm_bindgen_test|test_case|rstest|quickcheck)|proptest!' --include='*.rs' "$SE" | wc -l
echo "should_panic: $(grep -rE '#\[should_panic' --include='*.rs' "$SE" | wc -l)"
echo "ignore attrs: $(grep -rnE '^[[:space:]]*#\[ignore' --include='*.rs' "$SE" | wc -l)"
echo "--- libtest result lines in baseline.log"
grep -E '^test result:' "$LOG" | awk '{p+=$4; f+=$6; i+=$8} END {print "lines",NR,"passed",p,"failed",f,"ignored",i}'
echo "ok lines: $(grep -cE '^test .* \.\.\. ok$' "$LOG")"
echo "FAILED lines: $(grep -cE '^test .* \.\.\. FAILED$' "$LOG")"
grep -E '^test .* \.\.\. ignored' "$LOG"
echo "--- features in manifests"
grep -nA8 '^\[features\]' "$SE/crate/Cargo.toml" "$SE/crate-wasm/Cargo.toml" "$SE/crate-service/Cargo.toml"
echo "--- cfg(feature) occurrences in rust sources"
grep -rnE 'cfg\(.*feature' --include='*.rs' "$SE/crate" "$SE/crate-service" "$SE/crate-wasm" | wc -l
echo "--- rust-toolchain files / rust-version"
ls "$SE"/rust-toolchain* 2>&1
grep -rn 'rust-version' "$SE/Cargo.toml" "$SE/crate/Cargo.toml" "$SE/crate-wasm/Cargo.toml" "$SE/crate-service/Cargo.toml"
echo "--- naga/wgpu in Cargo.lock"
grep -A1 -E '^name = "(naga|wgpu|geotiff-reader)"' "$SE/Cargo.lock"
