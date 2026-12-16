#!/bin/bash
# Source-based coverage of the study-end tag's host test suite, no installs:
# rustc 1.97.1 -C instrument-coverage + Apple CLT llvm-profdata/llvm-cov (Apple LLVM 21).
# Read-only on the source tree: artefacts go to $P only.
SRC=/work/study-end
P=/work/probes/A5/cov
mkdir -p "$P/prof"
rm -f "$P"/prof/*.profraw
export CARGO_TARGET_DIR="$P/target"
export RUSTFLAGS="-C instrument-coverage"
export LLVM_PROFILE_FILE="$P/prof/%p-%m.profraw"
date -u +"## start %FT%TZ"
cargo test --manifest-path "$SRC/Cargo.toml" --locked --offline -p aurora-kernel --no-fail-fast 2>&1 \
  | grep -E "^test result:|^error|FAILED|panicked" > "$P/test-summary.txt"
echo "cargo exit ${PIPESTATUS[0]}"
date -u +"## tests done %FT%TZ"
awk '/^test result:/{p+=$4; f+=$6; i+=$8} END{print "passed",p,"failed",f,"ignored",i}' "$P/test-summary.txt"
xcrun llvm-profdata merge -sparse "$P"/prof/*.profraw -o "$P/merged.profdata" || exit 2
# every test executable cargo built (lib, integration, example tests)
OBJS=()
for f in $(cargo test --manifest-path "$SRC/Cargo.toml" --locked --offline -p aurora-kernel --no-run --message-format=json 2>/dev/null \
            | python3 -I -c 'import sys,json
for l in sys.stdin:
    try: m=json.loads(l)
    except Exception: continue
    if m.get("reason")=="compiler-artifact" and m.get("executable") and m.get("profile",{}).get("test"): print(m["executable"])'); do
  OBJS+=(-object "$f")
done
echo "objects: $(( ${#OBJS[@]} / 2 ))"
xcrun llvm-cov report "${OBJS[@]:1}" -instr-profile="$P/merged.profdata" \
  -ignore-filename-regex='(\.cargo/registry|/rustc/|/library/)' > "$P/report.txt"
xcrun llvm-cov export "${OBJS[@]:1}" -instr-profile="$P/merged.profdata" -summary-only \
  -ignore-filename-regex='(\.cargo/registry|/rustc/|/library/)' > "$P/summary.json"
tail -3 "$P/report.txt"
date -u +"## end %FT%TZ"
