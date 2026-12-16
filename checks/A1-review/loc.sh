#!/bin/bash
# Rough physical line counts per area at the tag (read-only), to size what the gate executes.
SE=/work/study-end
count() { find "$@" -type f 2>/dev/null | xargs cat 2>/dev/null | wc -l; }
echo "crate/src rs:        $(count "$SE/crate/src" -name '*.rs')"
echo "crate-service/src:   $(count "$SE/crate-service/src" -name '*.rs')"
echo "crate-wasm/src rs:   $(count "$SE/crate-wasm/src" -name '*.rs')"
echo "crate-wasm wgsl:     $(count "$SE/crate-wasm" -name '*.wgsl')"
echo "src svelte+ts:       $(find "$SE/src" -type f \( -name '*.svelte' -o -name '*.ts' \) | xargs cat | wc -l)"
echo "web test files:      $(find "$SE/src" "$SE/tests" -type f \( -name '*.test.ts' -o -name '*.spec.ts' \) 2>/dev/null | wc -l)"
ls "$SE/crate-wasm/src"
grep -n 'cfg(target_arch' "$SE/crate-wasm/src/lib.rs" | head
