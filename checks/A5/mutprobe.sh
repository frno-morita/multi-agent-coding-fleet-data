#!/bin/bash
# Mutation-testing cost probe, no cargo-mutants: copy the tag's workspace,
# apply four cargo-mutants-style mutants by hand one at a time, time the
# incremental rebuild + kernel lib test run, record caught/missed.
# The tag extract itself is never touched.
SRC=/work/study-end
P=/work/probes/A5/mut
rm -rf "$P/ws"; mkdir -p "$P/ws"
cp -R "$SRC/Cargo.toml" "$SRC/Cargo.lock" "$SRC/crate" "$SRC/crate-service" "$SRC/crate-wasm" "$P/ws/"
export CARGO_TARGET_DIR="$P/target"
M="$P/ws/Cargo.toml"
t0=$(date +%s)
cargo test --manifest-path "$M" --locked --offline -p aurora-kernel --lib --no-run -q 2>&1 | tail -2
t1=$(date +%s); echo "cold build of kernel lib tests: $((t1-t0)) s"
cargo test --manifest-path "$M" --locked --offline -p aurora-kernel --lib -q 2>&1 | grep -E "^test result"
t2=$(date +%s); echo "unmutated kernel lib test run: $((t2-t1)) s"

mutate() {  # name file line sed-expr
  local name=$1 file=$2 line=$3 expr=$4
  cp "$P/ws/$file" "$P/orig.rs"
  sed -i '' "${line}s/${expr}/" "$P/ws/$file"
  if cmp -s "$P/ws/$file" "$P/orig.rs"; then echo "$name: SED DID NOT APPLY"; return; fi
  local a=$(date +%s)
  cargo test --manifest-path "$M" --locked --offline -p aurora-kernel --lib --no-run -q > "$P/$name.build" 2>&1
  local b=$(date +%s)
  cargo test --manifest-path "$M" --locked --offline -p aurora-kernel --lib -q > "$P/$name.test" 2>&1
  local rc=$? c=$(date +%s)
  local failed=$(grep -E "^test result" "$P/$name.test" | sed -E 's/.* ([0-9]+) failed.*/\1/')
  echo "$name	build $((b-a)) s	test $((c-b)) s	exit $rc	failed_tests ${failed:-?}	$( [ $rc -ne 0 ] && echo CAUGHT || echo MISSED)"
  cp "$P/orig.rs" "$P/ws/$file"
}
mutate M1_area_plan_div_to_mul crate/src/model/quantities.rs 598 'sum.abs() \/ 2.0/sum.abs() * 2.0'
mutate M2_boxes_apart_or_to_and crate/src/kernel/topo/validate.rs 998 '] || max_b/] \&\& max_b'
mutate M3_adjacent_in_ring_or_to_and crate/src/kernel/topo/validate.rs 2286 '== j || (j/== j \&\& (j'
mutate M4_euler_minus_rings_to_plus crate/src/kernel/topo/validate.rs 261 '- self.rings as i64/+ self.rings as i64'
echo "done $(date -u +%FT%TZ)"
