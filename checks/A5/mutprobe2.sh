#!/bin/bash
# Second batch of hand-applied cargo-mutants-style mutants (semantic sites),
# reusing the workspace copy and warm target from mutprobe.sh.
P=/work/probes/A5/mut
export CARGO_TARGET_DIR="$P/target"
M="$P/ws/Cargo.toml"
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
mutate M4_euler_minus_rings_to_plus crate/src/kernel/topo/validate.rs 262 '- self.rings as i64/+ self.rings as i64'
mutate M5_area3d_div_to_mul crate/src/model/quantities.rs 576 'sum.length() \/ 2.0/sum.length() * 2.0'
mutate M6_twice_signed_area_body_to_zero crate/src/kernel/topo/validate.rs 2170 '^    (0..ring.len())/    if true { return 0.0; } (0..ring.len())'
mutate M7_self_cross_guard_lt_to_le crate/src/kernel/topo/validate.rs 2270 'ring.len() < 4/ring.len() <= 4'
echo "done $(date -u +%FT%TZ)"
