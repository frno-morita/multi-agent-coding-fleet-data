#!/bin/bash
# Export the merged kernel coverage profile as lcov and compute production-only coverage.
SRC=/work/study-end
P=/work/probes/A5/cov
H=/work/probes/A5
export CARGO_TARGET_DIR="$P/target"
export RUSTFLAGS="-C instrument-coverage"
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
xcrun llvm-cov export -format=lcov "${OBJS[@]:1}" -instr-profile="$P/merged.profdata" \
  -ignore-filename-regex='(\.cargo/registry|/rustc/|/library/)' > "$P/kernel.lcov"
python3 -I "$H/cov_prod.py" "$P/kernel.lcov" "$SRC/crate/src" "$P/prod_by_file.tsv"
