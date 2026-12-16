#!/usr/bin/env bash
# Repeat the author-written checks behind Tables 8 and 9 of the paper, and compare
# each result with the paper. One command, from a fresh copy:
#
#     bash run.sh
#
# Options:
#     --work DIR          where to build and write (default: a new temporary folder)
#     --study-repo REPO   folder or address of the study repository
#                         (default: https://github.com/frno-morita/3d-cad-demo.git)
#     --fuzz-seconds N    time for each of the two fuzzed importers (default 10; the
#                         paper's run used 60)
#     --tests             also run the fleet's own test suite
#
# Needs git, Python 3.9 or later, and Rust; the paper used rustc 1.97.1, which is
# chosen by itself when rustup has it. Cargo downloads the crates that the lock files
# pin, about 100 of them. The run takes a few minutes, and the work folder, 1.3 GB, is
# kept; nothing else is written except Cargo's own cache. The exit code is 0 only if
# every result is the one in the paper.
set -euo pipefail

COMMIT=e0324546157106608d14cd1a1e1d8b0703c694a0  # study-end-2026-08-19
REPO=https://github.com/frno-morita/3d-cad-demo.git
WORK= FUZZ=10 TESTS=no
while [ $# -gt 0 ]; do
  case "$1" in
    --work) WORK=$2; shift 2 ;;
    --study-repo) REPO=$2; shift 2 ;;
    --fuzz-seconds) FUZZ=$2; shift 2 ;;
    --tests) TESTS=yes; shift ;;
    *) sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
  esac
done
for tool in git python3 cargo; do
  command -v "$tool" >/dev/null || { echo "missing: $tool" >&2; exit 2; }
done
if command -v rustup >/dev/null && rustup toolchain list | grep -q '^1\.97\.1'; then
  export RUSTUP_TOOLCHAIN=1.97.1
fi

KIT=$(cd "$(dirname "$0")" && pwd)
PROBES=$KIT/..                                       # in the data package
[ -d "$PROBES/A2" ] || PROBES=$KIT/../probes-20261202  # in the paper's repository
if [ -n "$WORK" ]; then mkdir -p "$WORK"; else WORK=$(mktemp -d "${TMPDIR:-/tmp}/fleet-checks.XXXXXX"); fi
WORK=$(cd "$WORK" && pwd -P)
[ -z "$(ls -A "$WORK")" ] || { echo "not empty: $WORK" >&2; exit 2; }
OUT=$WORK/results; mkdir -p "$OUT" "$WORK/probes" "$WORK/study-end"
step() { printf '%4ds  %s\n' "$SECONDS" "$*"; }
run() {  # run NAME COMMAND...: keep the output; a check that finds something exits 1
  local name=$1; shift
  "$@" > "$OUT/$name.txt" 2> "$OUT/$name.err" || echo "exit $?" >> "$OUT/$name.err"
}
build() {
  cargo build --quiet --locked "$@" > "$OUT/build.log" 2>&1 || { tail -40 "$OUT/build.log" >&2; exit 1; }
}

step "work folder $WORK, $(rustc --version)"
step "study repository at the study-end commit"
git clone --quiet --no-checkout "$REPO" "$WORK/study.git"
git -C "$WORK/study.git" archive "$COMMIT" | tar -x -C "$WORK/study-end"

# The checks of December, without their old output, pointed at the work folder.
python3 -I - "$PROBES" "$KIT" "$WORK" <<'PY'
import re, shutil, sys
from pathlib import Path
probes, kit, work = map(Path, sys.argv[1:])
old = re.search(r"^P=(.*)/probes/A2$", (probes / "A2/run.sh").read_text(), re.M)[1]
for part in ("A2/Cargo.toml", "A2/Cargo.lock", "A2/src", "A2/gen_sweep.py", "A2/check_mesh.py", "A2/check_sweep.py",
             "A2-review/membership.py", "A2-review/oblique", "A3/make-exports.sh", "A3/script.txt", "A3/inspect.py",
             "A4/blank-doc", "A4/wall-door", "A4/obj_check.py", "A4-review/farwall.sh", "A4-review/stl_vol.py",
             "A5/oracle", "A5/fuzz/Cargo.toml", "A5/fuzz/Cargo.lock", "A5/fuzz/src"):
    src, dst = probes / part, work / "probes" / part
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst) if src.is_dir() else shutil.copy(src, dst)
shutil.copytree(kit / "outside-grid", work / "probes/outside-grid")
for f in (work / "probes").rglob("*"):
    if f.suffix in (".sh", ".toml", ".py", ".rs"):
        text = f.read_text()
        if f.suffix == ".sh":  # they set the folder without quotes, which a space in its name would break
            text = re.sub(rf"^(\w+)=({re.escape(old)}\S*)$", r'\1="\2"', text, flags=re.M)
        f.write_text(text.replace(old, str(work)).replace("@WORK@", str(work)))
PY

P=$WORK/probes
export CARGO_TARGET_DIR=$WORK/target-probes
ln -s target-probes "$WORK/target"
BIN=$CARGO_TARGET_DIR/debug

step "building the checks and the command-line service"
for c in A2 A2-review/oblique A4/blank-doc A4/wall-door A5/oracle A5/fuzz outside-grid; do
  build --manifest-path "$P/$c/Cargo.toml"
done
build --release --manifest-path "$WORK/study-end/Cargo.toml" -p aurora-service --bin aurora-service

step "solids, sections, contours and bad input; twice, to compare the files"
mkdir -p "$P/A2/out" "$P/A2/out2" "$P/A2-review/oblique_out" "$P/A4/service-out"
run geometry "$BIN/a2-geometry-oracle-driver" "$P/A2/out"
run geometry-again "$BIN/a2-geometry-oracle-driver" "$P/A2/out2"
(cd "$P/A2/out2" && for f in *; do cmp -s "$f" "../out/$f" && echo "same $f" || echo "different $f"; done) > "$OUT/repeat.txt"

step "300 random walls, rotated after the cut and cut in place"
python3 -I "$P/A2/gen_sweep.py" 20260819 300 > "$P/A2/out/sweep_params.txt"
cp "$P/A2/out/sweep_params.txt" "$P/A2-review/oblique_out/"
run walls-rotated "$BIN/a2-geometry-oracle-driver" "$P/A2/out" "$P/A2/out/sweep_params.txt"
run walls-oblique "$BIN/a2-review-oblique-driver" "$P/A2-review/oblique_out" "$P/A2/out/sweep_params.txt"
run solids-report python3 -I "$P/A2/check_mesh.py" "$P/A2/out"
run rotated-report python3 -I "$P/A2/check_sweep.py" "$P/A2/out"
run oblique-report python3 -I "$P/A2/check_sweep.py" "$P/A2-review/oblique_out"

step "288,513 points inside or outside the walls, and the control"
run points python3 -I "$P/A2-review/membership.py" "$P/A2/out" 1000 300
run points-control python3 -I "$P/A2-review/membership.py" "$P/A2/out" 1000 300 0.005

step "exported files, openings, far coordinates"
run exports bash "$P/A3/make-exports.sh"
run exports-inspect python3 -I "$P/A3/inspect.py" "$P/A3/out"
"$BIN/a4-blank-doc" > "$P/A4/service-out/blank.aurora"
run openings "$BIN/a4-wall-door" "$P/A4/service-out"
run openings-obj python3 -I "$P/A4/obj_check.py" "$P/A4/service-out/wall-door.obj"
run far bash "$P/A4-review/farwall.sh"

step "the two crashes and the wall areas"
run oracle "$BIN/a5-oracle-probe"
run outside-grid "$BIN/outside-grid"

step "random input to two importers, $FUZZ s each"
for t in dxf dem; do
  run "fuzz-$t" "$BIN/a5-fuzz-probe" "$t" "$FUZZ" 0x5eed0f4c9abcdef1 "$WORK/study-end" "$P/A5/fuzz/out"
done

if [ "$TESTS" = yes ]; then
  step "the fleet's own test suite"
  run tests cargo test --locked --workspace --no-fail-fast --manifest-path "$WORK/study-end/Cargo.toml"
fi

step "comparison with the paper"
echo
python3 -I "$KIT/report.py" "$WORK"
